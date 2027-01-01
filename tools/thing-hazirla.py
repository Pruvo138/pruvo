#!/usr/bin/env python3
"""Ürün ekleme HAZIRLIK aracı (Thingiverse).

Kullanim:  python3 tools/thing-hazirla.py <thing_id> [<thing_id> ...]

Her thing icin:
  - Metadata (baslik / tasarimci / LISANS) yazar  -> lisansi NC/ND ise SATMA.
  - TUM galeri gorsellerini indirir, jpeg'e cevirir, `.thing-cache/<id>/gN.jpg` olarak kaydeder,
    yerel yollari yazar  -> sen bunlari `Read` ile GOZLE INceleyip 3-4 iyi gorsel sec
    (gercek/montaj foto tercih; logo/filigran/CAD-UI/duplike ele; ASLA tek gorselle birakma).
  - TUM STL'leri indirir, `stl/` VE Drive STL klasorune kaydeder, sinir kutusu OLCUSUNU hesaplar
    -> en buyuk parcanin olcusunu urun aciklamasina "Yaklasik dis olculer: A x B x C mm" yaz.

Sir icermez: token `.thingiverse-token`'dan, Drive yolu `.stl-backup-dir`'den okunur.
Ayrinti: tools/URUN-EKLEME-REHBERI.md
"""
import importlib.util, json, os, re, struct, subprocess, sys, tempfile, time, urllib.parse, urllib.request

# KOD KOKU vs VERI KOKU (bkz. tools/veri_kok.py) — eskiden ikisi de sabit
# "<gelistirici-evi>/depo" idi. O sabit CI kosucusunda YOKTUR: ayni desen 7 Agu 2026'da
# tools/cgt-ekle.py'de FileNotFoundError verip serit-a3'u kirmizi yakti, deploy+yayin
# SKIPPED kaldi (yayin 4+ saat kapali). Yerelde HIC kirmizi yanmaz, cunku yol bu makinede
# COZULUR — o yuzden "testler yesil" bu sinif icin kor bir olcumdur.
# * TOOLS  = betigin KENDI dizini -> kardes moduller worktree'den de yuklenir.
# * ROOT   = ANA kopya (veri_kok git'e sorar) -> stl/ ve .thing-cache DAIMA tek yere gider;
#            naif __file__ turetimi bu VERI duzlemini worktree'ye tasirdi (S4 sinifi).
TOOLS = os.path.dirname(os.path.abspath(__file__))
_vkspec = importlib.util.spec_from_file_location("veri_kok", os.path.join(TOOLS, "veri_kok.py"))
_vk = importlib.util.module_from_spec(_vkspec); _vkspec.loader.exec_module(_vk)
_KOD_KOK, ROOT, _KOK_UYARI = _vk.cozumle(__file__)
if _KOK_UYARI:
    sys.stderr.write(_KOK_UYARI)
_bspec = importlib.util.spec_from_file_location("baski_ipucu", os.path.join(TOOLS, "baski_ipucu.py"))
bi = importlib.util.module_from_spec(_bspec)
_bspec.loader.exec_module(bi)
STLDIR = os.path.join(ROOT, "stl"); os.makedirs(STLDIR, exist_ok=True)
IMGROOT = os.path.join(ROOT, ".thing-cache"); os.makedirs(IMGROOT, exist_ok=True)
sys.path.insert(0, TOOLS)
import drive_yolu
import drive_birak
import olcu_saglik
import olcu_parca            # bbox saglik esikleri TEK KAYNAK (K287)


# 🔴 TOKEN ARTIK MODUL SEVIYESINDE OKUNMUYOR (tembel + onbellekli). Eskiden
# `TOKEN = open(...).read()` import aninda kosuyordu: `.thingiverse-token` gitignore'lu,
# yani CI'da YOKTUR -> bu dosyayi ICE ALAN her kabul testi import aninda patlardi.
# Sabit kokun duzeltilmesi o riski KENDILIGINDEN kapatmaz; erisim de tembel olmali.
_TOKEN_ONBELLEK = []


def token():
    """Thingiverse jetonu (tembel okunur; yoksa GURULTULU hata — sessiz gecme yok)."""
    if not _TOKEN_ONBELLEK:
        with open(os.path.join(ROOT, ".thingiverse-token"), encoding="utf-8") as f:
            _TOKEN_ONBELLEK.append(f.read().strip())
    return _TOKEN_ONBELLEK[0]
# makedirs YOK: Drive yolu olu ise klasoru YARATMA — Drive'a senkronlanmayan sahte bir yerel
# klasor olur ve yedek aliniyor sanirsin. drive_yolu bayat yolu duzeltir, bulamazsa uyarir.
DRIVE = drive_yolu.stl_dizini()


def api(url):
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + token(),
                                             "User-Agent": "pruvo/1.0"})
    return urllib.request.urlopen(r).read()


def curl(url, out, bearer=False):
    """Indirir, HTTP kodunu METIN doner ("000" = baglanti kurulamadi). Kod ATILMAZ:
    403 govdesi de diske yazilir, cagiran onu engel_sebebi() ile tanir."""
    cmd = ["curl", "-sSL", "-A", "Mozilla/5.0", "-w", "%{http_code}"]
    if bearer:
        cmd += ["-H", "Authorization: Bearer " + token()]
    cmd += [url, "-o", out]
    r = subprocess.run(cmd, check=False, stdout=subprocess.PIPE)
    return (r.stdout or b"").decode("ascii", "ignore").strip()[-3:] or "000"


# 🔴 ENGEL ≠ "DOSYA YOK" (1 Oca 2027, 4207148 + 789015). Indirme ucu bot dogrulamasi
# donunce arac "0 STL + 0 gorsel" deyip rc=0 ile bitiyordu: cagiran bunu "urunun dosyasi
# yok" saniyordu. Arac dogrulamayi ASMAZ, yalniz ADIYLA bildirir.
ENGEL_KODLARI = ("403", "429", "503")
ENGEL_IZLERI = (b"just a moment", b"please wait", b"cf-browser-verification",
                b"attention required", b"accessdenied")
_ENGEL = {}     # thing id -> [sebep, ...] (main tuketir)
_ENGELLI = []   # rc=2 verdiren id listesi


def engel_sebebi(kod, yol):
    """Indirme engellendiyse kisa sebep, degilse None."""
    bas = b""
    if os.path.exists(yol):
        with open(yol, "rb") as f:
            bas = f.read(4096).lower()
    iz = next((i.decode() for i in ENGEL_IZLERI if i in bas), None)
    if kod in ENGEL_KODLARI or iz:
        return "HTTP %s%s" % (kod, " (%s)" % iz if iz else "")
    return None


def bbox(data):
    xs = []; ys = []; zs = []
    if b"vertex" in data[:2000] or data[:5].lower() == b"solid":
        for line in data.decode("utf-8", "ignore").splitlines():
            p = line.strip().split()
            if len(p) == 4 and p[0] == "vertex":
                try: xs.append(float(p[1])); ys.append(float(p[2])); zs.append(float(p[3]))
                except ValueError: pass
    if not xs and len(data) >= 84:
        n = struct.unpack("<I", data[80:84])[0]
        # Gecerli binary STL: dosya boyutu TAM 84 + n*50 olmali. Tutmuyorsa
        # (HTML "please wait" sayfasi, bozuk/yarim indirme) -> olcme, None don.
        if 84 + n * 50 != len(data):
            return None
        off = 84
        for _ in range(n):
            if off + 48 > len(data): break
            v = struct.unpack("<12f", data[off:off + 48]); off += 50
            for j in range(3, 12, 3): xs.append(v[j]); ys.append(v[j + 1]); zs.append(v[j + 2])
    if not xs: return None
    # OLCU EN BUYUK PARCA UZERINDEN — TEK KAYNAK tools/olcu_parca.py
    # (dosya bbox'i tabla dizilmis coklu govdede urunun olcusu DEGILDIR;
    #  canli onbellekte %20,2 dosya cok-parcali, sapma ort. %21,8 / en kotu %70,6).
    d = olcu_parca.sirali_parca_boyu(xs, ys, zs, kaynak="thing-hazirla")
    # SAGLIK HUKMU tools/olcu_saglik.py'de (K287). "printables-api ile AYNI karar" artik
    # bir IDDIA degil TEK KAYNAK — kopyalar sessizce ayrisiyordu, olculdu. Binary STL
    # birim beyani TASIMAZ -> belirsiz-birim kolu uygulanir; buyuk uc = orta boyut tavani
    # (pid 4675433, 1659 x 1659 x 100 mm bu koldan REDDEDILIR).
    return olcu_saglik.suz(d)


def safe(name):
    return name.replace(" ", "_").replace("/", "_")


def images(tid):
    outdir = os.path.join(IMGROOT, tid); os.makedirs(outdir, exist_ok=True)
    try: imgs = json.loads(api("https://api.thingiverse.com/things/%s/images" % tid))
    except Exception as e:
        print("   gorsel HATA:", e); return []
    saved = []
    for im in imgs:
        if len(saved) >= 8: break
        url = None
        for s in im.get("sizes", []):
            if s.get("type") == "display" and s.get("size") in ("large", "featured"):
                url = s.get("url")
        if not url and im.get("sizes"):
            url = im["sizes"][-1].get("url")
        if not url: continue
        raw = os.path.join(tempfile.gettempdir(), "th_%s_%d.raw" % (tid, len(saved) + 1))
        kod = curl(urllib.parse.quote(url, safe=":/?=&%"), raw)
        engel = engel_sebebi(kod, raw)
        if engel:
            _ENGEL.setdefault(tid, []).append("gorsel " + engel)
            continue
        if not os.path.exists(raw) or os.path.getsize(raw) < 5000:
            continue
        jpg = os.path.join(outdir, "g%d.jpg" % (len(saved) + 1))
        subprocess.run(["sips", "-s", "format", "jpeg", "-Z", "1400", "-s", "formatOptions", "85",
                        raw, "--out", jpg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(jpg):
            saved.append(jpg)
    return saved


def _stls_once(tid, uidhint):
    try: files = json.loads(api("https://api.thingiverse.com/things/%s/files" % tid))
    except Exception as e:
        print("   STL HATA:", e); return None, 0
    biggest = None; bigdim = None; cnt = 0
    for f in files:
        n = f["name"]
        if not n.lower().endswith(".stl"): continue
        nm = "%s--%s" % (uidhint, safe(n))
        tmp = os.path.join(tempfile.gettempdir(), nm)
        kod = curl(f["download_url"], tmp, bearer=True)
        engel = engel_sebebi(kod, tmp)
        if engel:
            _ENGEL.setdefault(tid, []).append("STL " + engel)
            print("   STL ENGEL:", n, "->", engel)
            continue
        if not os.path.exists(tmp): continue
        data = open(tmp, "rb").read()
        # Indirilen dosya gercekten STL mi? HTML / Cloudflare "please wait" /
        # erisim-engeli sayfalarini STL diye kaydetme (yoksa bozuk olcu uretir).
        head = data[:512].lstrip().lower()
        if (head.startswith(b"<?xml") or head.startswith(b"<!doctype")
                or head.startswith(b"<html") or b"<html" in head
                or b"accessdenied" in data[:400].lower() or b"just a moment" in head
                or b"please wait" in head or b"cf-browser-verification" in head
                or b"attention required" in head):
            print("   STL ATLA (STL degil / erisim engeli):", n)
            continue
        open(os.path.join(STLDIR, nm), "wb").write(data)
        if DRIVE:
            # yaz -> sha256 dogrula -> Drive'in yerel kopyasini geri at (ana dosya Drive'da
            # kalir). Yerel stl/ kopyasina DOKUNMAZ — onu stl-r2-yukle.py R2 dogrulamasiyla siler.
            try:
                dd = drive_birak.yaz_dogrula_birak(os.path.join(DRIVE, nm), data)
                if dd != "BIRAKILDI": print("   DRIVE %s: %s" % (dd, nm))
            except Exception: pass
        d = bbox(data); cnt += 1
        ds = ("%.0f x %.0f x %.0f mm" % (d[0], d[1], d[2])) if d else "olcusuz"
        print("   STL:", n, "->", ds)
        if d and (biggest is None or d[0] > biggest):   # en buyuk BOYUTLU parca
            biggest = d[0]; bigdim = d
    return bigdim, cnt


def stls(tid, uidhint):
    # stl_adet==0 cogunlukla gecici rate-limit/bos API cevabi -> 1 kez kisa bekleyip tekrar dene
    # (kalicı 0'i yanlislikla "basarili" olarak stage etmemek icin bkz urun-ekle.py).
    bigdim, cnt = _stls_once(tid, uidhint)
    if cnt == 0:
        print("   STL: 0 dosya (rate-limit olabilir) -> 5sn sonra 1 kez tekrar deneniyor")
        time.sleep(5)
        _ENGEL[tid] = [s for s in _ENGEL.get(tid, []) if not s.startswith("STL ")]  # hukum SON denemenin
        bigdim, cnt = _stls_once(tid, uidhint)
    return bigdim, cnt


def main(ids):
    # rc SOZLESMESI (K400): rc=0 <=> istenen HER id icin meta.json diskte VE indirme engeli yok.
    # rc=1 meta.json yazilamadi · rc=2 meta.json var ama gorsel ya da STL engel yuzunden SIFIR.
    # Bu listeye giren id, cagirana (urun-ekle.py) rc!=0 olarak bildirilir.
    basarisiz = []
    for tid in ids:
        try: t = json.loads(api("https://api.thingiverse.com/things/%s" % tid))
        except Exception as e:
            # stderr'e DE bas: cagiran capture_output ile stdout'u ayirir; ariza adi
            # stderr bacaginda kalmali (yoksa "meta uretmedi" der, NEDENI kaybolur).
            sys.stderr.write("=== %s === HATA: API: %s: %s\n" % (tid, type(e).__name__, e))
            print("=== %s === HATA: %s" % (tid, e))
            basarisiz.append(tid); continue
        name = t.get("name", "").replace("\n", " ")
        des = (t.get("creator") or {}).get("name", "?")
        lic = t.get("license", "?")
        print("=== thing:%s ===" % tid)
        print("   BASLIK  :", name)
        print("   TASARIMCI:", des)
        print("   LISANS  :", lic, "  <- NC / Non-Commercial ise SATMA, ATLA+bildir")
        imgs = images(tid)
        print("   GORSEL  :", len(imgs), "adet ->", os.path.join(IMGROOT, tid))
        for p in imgs:
            print("      Read:", p)
        dim, cnt = stls(tid, tid)
        if dim:
            print("   OLCU    : %.0f x %.0f x %.0f mm  (en buyuk parca; toplam %d STL)" % (dim[0], dim[1], dim[2], cnt))
        else:
            print("   OLCU    : STL yok / olculemedi -> aciklamada olcu satirini yazma")
        # Gemini yardimcisi (thing-gemini.py) icin metadata yan dosyasi
        meta = {"id": tid, "baslik": name, "tasarimci": des, "lisans": lic,
                "olcu_mm": [round(x) for x in dim] if dim else None, "stl_adet": cnt,
                "gorseller": [os.path.basename(p) for p in imgs],
                "baski": bi.baski_ipucu(t.get("description"))}
        # Kismi engel (bir kare dustu, gerisi indi) ariza DEGIL; gorsel ya da STL SIFIRSA ariza.
        engel = ", ".join(sorted(set(_ENGEL.pop(tid, [])))) if (not imgs or not cnt) else ""
        if engel: _ENGELLI.append(tid)
        if engel: meta["engel"] = engel
        # 🔴 FAIL-OPEN KAPATILDI (10 Eyl 2026, K400). Eski hal:
        #     try: json.dump(...)
        #     except Exception: pass
        # Yazim DUSERSE sessizce yutuluyordu. TEK tuketici `urun-ekle.py:process_one`
        # dosyanin VARLIGINA bakip "HATA: hazirla meta.json uretmedi" diyordu -> arizanin
        # ADI (izin mi, disk mi, kodlama mi) HICBIR YERE yazilmiyordu. Artik istisna
        # SINIFI + mesaj + YOL stderr'e basilir ve id BASARISIZ sayilir (rc!=0).
        # Yazim ATOMIK: once .tmp, sonra os.replace -> yarim/bozuk meta.json kalmaz
        # (tuketici json.load ile patlardi).
        mp = os.path.join(IMGROOT, tid, "meta.json")
        try:
            tmp = mp + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False)
            os.replace(tmp, mp)
        except Exception as e:
            sys.stderr.write("=== %s === HATA: meta.json YAZILAMADI (%s: %s) -> %s\n"
                             % (tid, type(e).__name__, e, mp))
            basarisiz.append(tid)
        if engel:
            # meta.json yine yazilir (lisans/baslik elde), ama surec BASARILI sayilmaz: rc=2.
            sys.stderr.write("=== %s === HATA: INDIRME ENGELI: %s — gorsel %d, STL %d indi; "
                             "dosyanin yoklugu DEGIL, uc bot dogrulamasi istiyor\n"
                             % (tid, engel, len(imgs), cnt))
        print()
    return basarisiz


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanim: python3 tools/thing-hazirla.py <thing_id> [<thing_id> ...]"); sys.exit(1)
    _basarisiz = main(sys.argv[1:])
    if _basarisiz:
        sys.stderr.write("HAL=META-YAZILAMADI id=%s\n" % ",".join(_basarisiz))
        sys.exit(1)
    if _ENGELLI:
        sys.stderr.write("HAL=INDIRME-ENGELI id=%s\n" % ",".join(_ENGELLI))
        sys.exit(2)
