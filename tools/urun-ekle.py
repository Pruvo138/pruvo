#!/usr/bin/env python3
"""PRUVO toplu urun ekleme ORKESTRATORU (Thingiverse) — PARALEL + concurrency-safe.

Kullanim:  python3 tools/urun-ekle.py <thing_id> [<thing_id> ...]

Her id PARALEL islenir: thing-hazirla (gorsel+STL+olcu+meta) -> lisans NC kapisi -> thing-icerik
(gorsel secimi + Turkce icerik + fiyat_oneri) -> secili gorseller R2 -> STAGE. Yazma: dosya KILIDI
altinda urunler.json'u O AN yeniden okuyup ekler (stale snapshot degil) -> baska oturum ayni anda
yazsa bile EZMEZ. COMMIT ETMEZ; sonda gozden gecirme tablosu basar.
"""
import concurrent.futures, fcntl, importlib.util, json, os, re, subprocess, sys, tempfile

# KOD KOKU ile VERI KOKU AYRIDIR (bkz tools/veri_kok.py):
#   * moduller betigin KENDI dizininden yuklenir (TOOLS) -> worktree'de de import edilebilir
#     (eskiden ROOT sabit "/Users/okan/dev/pruvo" idi ve worktree'den import COKUYORDU;
#      kabul testi ise "modul yukleniyor" diye PASS basiyordu).
#   * urunler.json / .urun-kaynaklari.json / kilit / cache DAIMA ana kopyaya gider; worktree'den
#     kosulursa STDERR'e GURULTULU uyari basilir (fail-loud, akis olmez).
TOOLS = os.path.dirname(os.path.abspath(__file__))
_vkspec = importlib.util.spec_from_file_location("veri_kok", os.path.join(TOOLS, "veri_kok.py"))
_vk = importlib.util.module_from_spec(_vkspec); _vkspec.loader.exec_module(_vk)
_KOD_KOK, ROOT, _KOK_UYARI = _vk.cozumle(__file__)
if _KOK_UYARI:
    sys.stderr.write(_KOK_UYARI)
_fspec = importlib.util.spec_from_file_location("filament_ortak", os.path.join(TOOLS, "filament_ortak.py"))
fo = importlib.util.module_from_spec(_fspec); _fspec.loader.exec_module(fo)
_gspec = importlib.util.spec_from_file_location("gorsel_mukerrer_kapisi", os.path.join(TOOLS, "gorsel_mukerrer_kapisi.py"))
gmk = importlib.util.module_from_spec(_gspec); _gspec.loader.exec_module(gmk)
_gbspec = importlib.util.spec_from_file_location("gorsel_boyut_kapisi", os.path.join(TOOLS, "gorsel_boyut_kapisi.py"))
gbk = importlib.util.module_from_spec(_gbspec); _gbspec.loader.exec_module(gbk)
# GORSEL-KOKEN DOGRULAMASI (bkz tools/gorsel_koken.py) — figur/ozgun urunun (kategori
# "Skan Art") sayfa gorselleri gercek STL'den turemis olmali. Import KOSULSUZ: modul
# kaybolursa betik ACILISTA coker (sessiz fail-open yok; nobetci "yoksa gecer" olamaz).
_gkspec = importlib.util.spec_from_file_location("gorsel_koken", os.path.join(TOOLS, "gorsel_koken.py"))
gk = importlib.util.module_from_spec(_gkspec); _gkspec.loader.exec_module(gk)
# ALT KATEGORI TAKSONOMISI: izinli (kategori, altkategori) kumesi + tedarikci IMZA nobeti
# tools/arama.py'de TEK kaynak olarak yasar (ayni fonksiyon urun_hash'i ve D1 kolonunu da
# besler) — taksonomi BURADA COGALTILMAZ, cogaltilsaydi iki liste sessizce ayrisirdi.
# Import gk ile AYNI sebeple KOSULSUZ: modul kaybolursa betik ACILISTA coker (bir nobetci
# "dosyasi yoksa gecer" olamaz).
_arspec = importlib.util.spec_from_file_location("arama", os.path.join(TOOLS, "arama.py"))
arama = importlib.util.module_from_spec(_arspec); _arspec.loader.exec_module(arama)
# R2 anahtar turetme TEK KAYNAK (satir-ici kopya YASAK, bkz tools/r2_anahtar.py)
_r2spec = importlib.util.spec_from_file_location(
    "r2_anahtar", os.path.join(os.path.dirname(os.path.abspath(__file__)), "r2_anahtar.py"))
r2k = importlib.util.module_from_spec(_r2spec); _r2spec.loader.exec_module(r2k)
# DETERMINISTIK ICERIK YEDEGI (bkz tools/urun_icerik_det.py). Import KOSULSUZ: modul
# kaybolursa betik ACILISTA coker. "Dosyasi yoksa AI'ya duser" bir fail-open olurdu ve
# tam olarak kapatmaya calistigimiz tek-bacakliligi geri getirirdi.
_uicdspec = importlib.util.spec_from_file_location("urun_icerik_det",
                                                   os.path.join(TOOLS, "urun_icerik_det.py"))
uicd = importlib.util.module_from_spec(_uicdspec); _uicdspec.loader.exec_module(uicd)
IMGROOT = os.path.join(ROOT, ".thing-cache")
URUNLER = os.path.join(ROOT, "urunler.json")
KAYNAK = os.path.join(ROOT, ".urun-kaynaklari.json")
LOCK = os.path.join(ROOT, ".urunler.lock")
PY = sys.executable or "python3"
WORKERS = int(os.environ.get("PRUVO_WORKERS", "6"))


def _ai_bacagi(anahtar):
    """AI bacagi: `thing-icerik.py` alt sureci. rc==0 -> True. YALNIZ izin acikken
    cagirilir (kapiyi `urun_icerik_det.icerik_sagla` tutar). Basarisizligi HATA DEGIL
    bir BACAK SONUCUDUR — cagiran deterministik yola duser."""
    ai = subprocess.run([PY, os.path.join(TOOLS, "thing-icerik.py"), anahtar],
                        capture_output=True, text=True)
    return ai.returncode == 0


def kaynak_tur_etiketi(lic, cc_tur):
    """Gizli kaynak kaydinin `tur` etiketi. GPL/LGPL/BSD artik `lisans` yazdigi icin
    (bkz. lisans_map) bu etiket `cc_tur` dolulugundan TURETILEMEZ — yoksa GPL sessizce
    'ucretsiz-cc' kovasina duserdi. Etiketler kaynak kayittaki BASKIN yazimlardir
    (olculdu: ucretsiz-cc 32932 · ucretsiz-gpl-lgpl-bsd 19 · ucretsiz-cc0 12 · diger 1605)."""
    l = (lic or "").lower()
    if not cc_tur:
        if "public domain" in l or "cc0" in l:
            return "ucretsiz-cc0"
        return "diger"
    if "lgpl" in l or "gpl" in l or "gnu" in l or "bsd" in l:
        return "ucretsiz-gpl-lgpl-bsd"
    return "ucretsiz-cc"


def lisans_map(lic):
    l = (lic or "").lower()
    if "noncommercial" in l or "non-commercial" in l or "non commercial" in l:
        return False, None
    if "public domain" in l or "cc0" in l:
        return True, None
    if "creative commons" in l or l.startswith("cc "):
        if "share alike" in l or "sharealike" in l:
            return True, "CC BY-SA 4.0"
        if "no deriv" in l:
            return True, "CC BY-ND 4.0"
        return True, "CC BY 4.0"
    # 🔴 16 Eyl 2026 — GPL/BSD ATIF KUSURU KAPATILDI (MaCiT, dilim-44: 5105446+4188438).
    # Eskiden bu dal `(True, None)` donuyordu; cagiran `if cc_tur:` ile `lisans` alanini
    # YAZMIYOR, kayit ATIFSIZ doguyordu. GPL/LGPL/BSD atif GEREKTIREN lisanslardir —
    # atifsiz kayit CLAUDE.md'nin "ucretsiz lisans -> ATIF+LINK VERILIR ve KALIR"
    # hukmunu ihlal eder. CC0/public-domain atif GEREKTIRMEZ: o dal (yukarida) `None`
    # donmeye DEVAM EDER — bu duzeltme onu KAPSAMAZ.
    # Tur yazimi katalogdaki baskin yazimlardan secildi (olculdu: GNU GPL 85 · BSD 82 ·
    # LGPL 17), uydurulmadi.
    if "lgpl" in l:
        return True, "LGPL"
    if "gnu" in l or "gpl" in l:
        return True, "GNU GPL"
    if "bsd" in l:
        return True, "BSD"
    return True, None


def sips_upload(local_jpg, key):
    small = os.path.join(tempfile.gettempdir(), "up_" + os.path.basename(key))
    subprocess.run(["sips", "-Z", "1000", "-s", "formatOptions", "80", local_jpg, "--out", small],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    r = subprocess.run([PY, os.path.join(TOOLS, "r2-upload.py"), small, key],
                       capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.strip().startswith("https://"):
            return line.strip()
    return None


def process_one(tid):
    """PARALEL calisir; urunler.json'a DOKUNMAZ."""
    try:
        # 🔴 IKINCI FAIL-OPEN KAPATILDI (K400). Eskiden donen `CompletedProcess` bir
        # degiskene BILE baglanmiyordu: rc de stderr de COPE gidiyordu. thing-hazirla
        # tarafindaki yutmayi kapatmak TEK BASINA yetmez -> ariza adi burada ikinci kez
        # yutulurdu ("TUM okuyucular sayilir": ureticiyi degistirirken tuketici de sayilir).
        _hz = subprocess.run([PY, os.path.join(TOOLS, "thing-hazirla.py"), tid],
                             capture_output=True, text=True)
        metap = os.path.join(IMGROOT, tid, "meta.json")
        if not os.path.exists(metap):
            _ayrinti = (_hz.stderr or _hz.stdout or "").strip().splitlines()
            _son = " | ".join(_ayrinti[-3:]) if _ayrinti else "cikti yok"
            return {"id": tid,
                    "durum": "HATA: hazirla meta.json uretmedi (rc=%s) %s" % (_hz.returncode, _son)}
        meta = json.load(open(metap))
        satilir, cc_tur = lisans_map(meta.get("lisans"))
        if not satilir:
            return {"id": tid, "durum": "ATLA: NC/Non-Commercial (satilamaz)", "lisans": meta.get("lisans")}
        if meta.get("engel"):
            return {"id": tid, "durum": "HATA: INDIRME ENGELI — %s (dosya yok DEGIL)" % meta["engel"]}
        if not meta.get("stl_adet"):
            return {"id": tid, "durum": "ATLA: STL indirilemedi (0 dosya)"}
        # ICERIK ADIMI — IKI BACAKLI (bkz tools/urun_icerik_det.py).
        # ESKI HAL (9 Eyl 2026'ya kadar): tek bacak. `thing-icerik.py` rc!=0 ya da
        # oneri.json yok -> URUN DUSER. Emekli motor 400 dondugu gun uc platformun
        # hatti da 0/N STAGE verdi. Deterministik yedek YOKTU.
        # YENI HAL: AI bacagi YALNIZCA PRUVO_URUN_AI_IZNI=EVET iken denenir; izin
        # yoksa VEYA AI basarisizsa urun DUSMEZ, deterministik ureteç calisir.
        d = os.path.join(IMGROOT, tid)
        galeri = [f for f in os.listdir(d) if f.startswith("g") and f.endswith(".jpg")]
        o, icerik_kaynak, icerik_not = uicd.icerik_sagla(
            tid, d, meta, galeri, ai_cagir=_ai_bacagi)
        if o is None:
            return {"id": tid, "durum": "HATA: icerik uretilemedi — " + icerik_not}
        uid = r2k.urun_slug(o.get("baslik") or tid, yedek=tid)
        # R2 gorsel anahtari KAYNAK-ID'den (th<tid>) turer, baslik-slug'indan (uid) DEGIL: iki farkli
        # urun ayni basligi uretse bile anahtarlari cakismaz (bkz tools/r2_anahtar.py +
        # tools/r2-anahtar-test.py). uid, JSON id'si + SEO URL'si icin kalir.
        gkey = r2k.gkey("Thingiverse", tid)
        secili = o.get("sec_gorseller") or sorted(f for f in os.listdir(d) if f.startswith("g") and f.endswith(".jpg"))
        # ALGISAL MUKERRER KAPISI (bkz gorsel_mukerrer_kapisi.py): ayni fotografin ikizini R2'ye
        # yuklemeden ELE. Yeni urunde yayin gorseli yok -> aday-ici dedup (birebir/yakin ikiz
        # secildiyse birini birak). PIL yoksa FAIL-OPEN (hicbir seyi elemez, akis bozulmaz).
        secili, _mkres = gmk.secili_temizle(d, secili)
        # ASGARI BOYUT KAPISI (bkz gorsel_boyut_kapisi.py): 100x100 altindaki gorsel Google
        # Merchant tarafindan "resim cok kucuk" diye REDDEDILIYOR (olculen vaka 1000x88) ->
        # R2'ye yuklemeden ELE. Boyut okunamazsa FAIL-LOUD: gorsel gecer + stderr'e uyari.
        secili, _bres = gbk.secili_ele(d, secili)
        urls = []
        for i, fn in enumerate(secili, 1):
            fp = os.path.join(d, fn)
            if os.path.exists(fp):
                uu = sips_upload(fp, r2k.gorsel_yolu(gkey, i))
                if uu:
                    urls.append(uu)
        if not urls:
            return {"id": tid, "durum": "HATA: gorsel yuklenemedi"}
        urun = {"id": uid, "kategori": o.get("kategori", "Tamirat"), "marka": o.get("marka", []),
                "baslik": o.get("baslik", tid), "aciklama": o.get("aciklama", ""),
                "fiyat": o.get("fiyat_oneri", ""), "gorseller": urls}
        # Kaynaktaki baski ipucunda malzeme onerisi varsa SANITIZE override yaz:
        # sadece kanonik malzeme adi gecer, tasarimci adi/kaynak izi TASINMAZ (gizlilik).
        tavsiye = fo.tavsiye_filament(meta.get("baski", ""))
        if tavsiye:
            urun["tavsiyeFilament"] = tavsiye
        if cc_tur:
            urun["lisans"] = {"tasarimci": meta.get("tasarimci", "?"), "tur": cc_tur}
        src = {"kaynak": "Thingiverse", "link": "https://www.thingiverse.com/thing:" + tid,
               "lisans": meta.get("lisans", ""), "tasarimci": meta.get("tasarimci", "?"),
               "tur": kaynak_tur_etiketi(meta.get("lisans"), cc_tur),
               "baski": meta.get("baski", ""),
               "not": "en buyuk parca %s mm; %d STL" % (meta.get("olcu_mm"), meta.get("stl_adet", 0))}
        return {"id": tid, "durum": "STAGED", "urun": urun, "src": src,
                "kategori": urun["kategori"], "marka": urun["marka"], "gorsel": len(urls),
                "fiyat": urun["fiyat"], "baslik": urun["baslik"],
                # HANGI BACAK URETTI: gozden gecirme tablosunda GORUNUR olsun; deterministik
                # kayitlar insan suzgecinde once bakilacak olanlardir.
                "icerik_kaynak": icerik_kaynak,
                "elle_gozden_gecir": bool(o.get("elle_gozden_gecir"))}
    except Exception as e:
        return {"id": tid, "durum": "HATA: %s" % str(e)[:120]}


def _atomic_write(path, obj, **kw):
    """json.dump'i once gecici dosyaya yazip os.replace ile devreye alir; yaziyi yarida
    kesen bir crash/kill orijinal dosyayi asla yarim/bozuk birakmaz."""
    tmp = path + ".tmp-" + str(os.getpid())
    with open(tmp, "w") as f:
        if os.path.exists(path):   # hedefin izni korunur (gizli defter 0600 kalir)
            os.chmod(tmp, os.stat(path).st_mode & 0o777)
        json.dump(obj, f, **kw)
    os.replace(tmp, path)


class AltkategoriIhlali(Exception):
    """Parti icinde gecersiz `altkategori` var -> HICBIR SEY yazilmaz.

    gk.KokenIhlali deseni: kilit altinda, yazimdan HEMEN ONCE firlatilir; cagiran
    urunler.json'a da .urun-kaynaklari.json'a da dokunmadan cikar.
    """


def _altkategori_ihlalleri(yeni):
    """Yalniz BU CAGRININ ekledigi kayitlari denetler; (id, kategori, deger, sebep) listesi.

    NEDEN yalniz `yeni`: katalogtaki ILGISIZ eski bir ihlal mesru bir partiyi kilitlemesin
    (kapi kapsam ekseni — duzelt.py'deki _altkategori_ihlalleri ile ayni gerekce). Tum
    katalog ekseni AYRI ve kalicidir: tools/altkategori-kapisi.py.
    Bos/eksik deger GECERLIDIR: alan opsiyonel (karari arama.altkategori_sebebi verir).
    """
    ihlaller = []
    for u in yeni:
        if not isinstance(u, dict):
            continue
        sebep = arama.altkategori_sebebi(u.get("kategori"), u.get("altkategori"))
        if sebep:
            ihlaller.append((u.get("id"), u.get("kategori"), u.get("altkategori"), sebep))
    return ihlaller


def _altkategori_rapor(ihlaller):
    satirlar = ["HATA: ALT KATEGORI KAPISI — urun-ekle.py merge_safe REDDEDILDI "
                "(hicbir sey yazilmadi: ne urunler.json ne .urun-kaynaklari.json)."]
    for uid, kat, alt, sebep in ihlaller:
        satirlar.append("  - id=%s: kategori=%r altkategori=%r -> %s" % (uid, kat, alt, sebep))
    satirlar.append("  Izinli kume (tools/arama.py ALTKATEGORI_IZINLI — katalogta FIILEN "
                    "kullanilan esleslerden dondurulmus):")
    for k in sorted(arama.ALTKATEGORI_IZINLI):
        satirlar.append("    %s -> %s" % (k, ", ".join(arama.ALTKATEGORI_IZINLI[k])))
    satirlar.append("  Alan OPSIYONEL: altkategori HIC olmayabilir ya da bos ('') olabilir.")
    satirlar.append("  Kumeyi genisletmek MIMAR karari: arama.py ALTKATEGORI_IZINLI elle "
                    "guncellenir (yeni deger tedarikci IMZA nobetinden de gecmelidir).")
    return "\n".join(satirlar)


def merge_safe(staged):
    lockf = open(LOCK, "w"); fcntl.flock(lockf, fcntl.LOCK_EX)
    try:
        urunler = json.load(open(URUNLER)); kaynak = json.load(open(KAYNAK))
        eski_harita = gk.harita(urunler)   # koken kapisi icin YAZIM ONCESI durum
        mevcut = {p["id"] for p in urunler}; yeni = []
        for s in staged:
            urun = s["urun"]; uid = urun["id"]
            if uid in mevcut:
                uid = uid + "-" + s["id"]; urun["id"] = uid
            mevcut.add(uid); yeni.append(urun); kaynak[uid] = s["src"]
        for u in reversed(yeni):
            urunler.insert(0, u)
        # GORSEL-KOKEN KAPISI — GERCEK YAYIM NOKTASI: kilit altinda, _atomic_write'tan
        # HEMEN ONCE. Ihlal -> istisna -> hicbir dosya yazilmaz (urunler.json da,
        # .urun-kaynaklari.json da). Tetik yalniz kategori "Skan Art" + gorselli urunde;
        # platform partileri (Otomobil/Marin/...) HIC degerlendirilmez.
        gk.zorla(eski_harita, gk.harita(urunler), ROOT, kaynak="urun-ekle.py merge_safe")
        # ALT KATEGORI KAPISI — AYNI YAYIM NOKTASI (kilit altinda, _atomic_write'tan HEMEN
        # ONCE). NEDEN BURADA: bu yol duzelt.py'den GECMEZ, yani partiyle gelen yeni bir
        # `altkategori` degeri kataloga DOGRULANMADAN girerdi ve ancak CI'da yakalanirdi;
        # .git/hooks/pre-push d1-sync'i CI'DAN ONCE kostugu icin deger o arada D1'e yazilirdi
        # (olculdu: "Pervaneler", 34 kayit). Ihlal -> istisna -> hicbir dosya yazilmaz.
        alt_ihlal = _altkategori_ihlalleri(yeni)
        if alt_ihlal:
            raise AltkategoriIhlali(_altkategori_rapor(alt_ihlal))
        _atomic_write(URUNLER, urunler, ensure_ascii=False, indent=2)
        _atomic_write(KAYNAK, kaynak, ensure_ascii=False, indent=1)
        return len(yeni), len(urunler)
    finally:
        fcntl.flock(lockf, fcntl.LOCK_UN); lockf.close()


def main(ids):
    print("Islenecek:", len(ids), "urun | paralel worker:", WORKERS, flush=True)
    sonuc = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(process_one, t): t for t in ids}
        done = 0
        for f in concurrent.futures.as_completed(futs):
            r = f.result(); sonuc.append(r); done += 1
            print("  (%d/%d) %s %s" % (done, len(ids), r.get("durum"),
                  r["urun"]["id"] if r.get("durum") == "STAGED" else r.get("id", "")), flush=True)
    staged = [s for s in sonuc if s.get("durum") == "STAGED"]
    try:
        n, toplam = merge_safe(staged) if staged else (0, "?")
    except gk.KokenIhlali as e:
        # Koken kaniti eksik -> HICBIR SEY yazilmadi. Traceback yerine actionable rapor.
        print("\n" + str(e), file=sys.stderr)
        sys.exit(3)
    except AltkategoriIhlali as e:
        # Gecersiz altkategori -> HICBIR SEY yazilmadi. Traceback yerine actionable rapor.
        # CIKIS KODU 6 (cakismasin diye): 3 bu dosyada gorsel-koken ihlalinin kodu; 4 ve 5
        # duzelt.py'nin koken/altkategori kodlari — birini yeniden kullanmak log ve CI
        # eslemesini belirsizlestirirdi. 6 tools/ agacinda serbest.
        print("\n" + str(e), file=sys.stderr)
        sys.exit(6)
    print("\n" + "=" * 70)
    print("STAGED (commit ETMEDIM — gozden gecir, fiyatlari kesinlestir):")
    for s in sorted(sonuc, key=lambda x: x.get("durum") != "STAGED"):
        if s.get("durum") == "STAGED":
            print("  ✔ %-42s | %-11s | g:%d | %s | marka:%s"
                  % (s["urun"]["id"], s["kategori"], s["gorsel"], s["fiyat"], s["marka"]))
        else:
            print("  ✘ %s -> %s %s" % (s.get("id"), s["durum"], s.get("lisans", "")))
    print("-" * 70)
    print("%s urun STAGE edildi, urunler.json toplam %s." % (n, toplam))
    print("SONRAKI: oneri.json'lari suz -> fiyat/kategori/gorsel duzelt -> yedekle + commit + push.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Kullanim: python3 tools/urun-ekle.py <thing_id> [<thing_id> ...]")
    main(sys.argv[1:])
