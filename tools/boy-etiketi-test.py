#!/usr/bin/env python3
"""BOY ETIKETI — varyant satir adi kabul + mutant testi (17 Ara 2026).

STANDART: `boy_etiketi` (isteğe bağlı str) = boy_secenekleri seciminin SATIR ADI ("Taraf").
Alan yoksa "Boy". Urun sayfasi secicisi, eksik-secim uyarisi, sepet/WhatsApp ozeti
(secenekler.js satirOzeti), Worker siparis satiri (D1 kolonundan, istemciden DEGIL),
e-posta, yonetim paneli, dekont ve siparisler.py AYNI metni basar.
Sema tek kaynak `arama.py` (boy_etiketi_sebebi / boy_etiketi_baglam_sebebi /
boy_etiketi_kanonik); Worker okuyucusu `shop/src/boy-secenek.js` boyEtiketiCoz.

VAKALAR
  S1 sema: 6 gecerli etiket None; 11 gecersiz deger SEBEP; tip kapisi ayni karar
  S2 baglam: secenek listesi bos urunde etiket = ihlal (katalog_tip_ihlalleri yakalar)
  S3 hash: alansiz kaydin hash'i SABIT (eski formulle ayni deger); etiket hash'i degistirir
  S4 duzelt.py: alan DEGISTIRILEBILIR, gecersiz deger ve baglamsiz kayit REDDEDILIR
  P1 etiketli sayfa: <label>Taraf</label>, data-etiket="Taraf", data-ad="taraf",
     sayfa urun verisinde "boy_etiketi":"Taraf", JS uyarisi data-ad'dan okur
  P2 etiketsiz sayfa: label "Boy", urun verisinde boy_etiketi YOK
  P3 gecersiz etiket: render FAIL-LOUD (istisna), sessiz atlama YOK
  K1 ozet karti: etiketli urunde alan VAR, etiketsizde YOK; OZET_KART_ALANLARI'nda
  D1 d1-sync: satir_sql boy_etiketi kolonunu yazar ('' / 'Taraf'), sqlite'ta fiilen kosar
  J1 node (Worker GERCEK kodu): satirOzeti "Taraf: Sol" / "Boy: Sol"; boyEtiketiCoz
     Python semasiyla AYNI karar (S1 vaka kumesi); /fiyat satiri boy_baslik="Taraf" (D1'den),
     istemci sahte boy_baslik gonderse de D1 kazanir; etiketsiz urunde boy_baslik YOK;
     onay e-postasi "Taraf: Sol", eski satir "Seçenek: Sol"
  Y1 yonetim paneli + dekont + uretim notu kaynakta satir adini okur
  C1 sepet yeniden okununca (sayfa yenileme) satir adi KORUNUR: "Taraf: Sol"; adsiz eski
     satir "Boy: Sol"; boysuz satira ad YAPISMAZ (23 Ara 2026, canli sepette olculdu)
  O1 siparisler.py format: "Taraf: Sol" / eski kayit "secenek: Sol"
MUTANTLAR (izole kopya; OLMELI = ilgili vaka KIRMIZI)
  M1 arama: 30 karakter siniri kalkar -> S1 KIRMIZI
  M2 arama: baglam kontrolu her zaman None -> S2 KIRMIZI
  M3 build: secici etiketi sabit "Boy" -> P1 KIRMIZI
  M4 build: ozet kartina alan yazilmaz -> K1 KIRMIZI
  M5 arama: kusurlu etiket sessizce "Boy" olur -> P3 KIRMIZI
  M6 secenekler.js: sepetYukle satir adini dusurur -> C1 KIRMIZI

KOSUM: python3 tools/boy-etiketi-test.py   (rc 0 yalniz tum vakalar + tum mutantlar)
CIKIS: 0 yesil · 1 kirmizi · 2 olculemedi (node yok).
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import types

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

GECERLI = ["Taraf", "Ölçü", "Sol / Sağ", "Çap Ø", "Model 2", "Ön-Arka"]
GECERSIZ = ["", " Taraf", "Taraf ", "a" * 31, "Taraf<", "Taraf_", "Taraf.", "-Taraf",
            "Ta\nraf", 5, None]
# S3: alansiz sentetik kaydin hash'i (`--eski-hash` kolu basar). Alansiz kayitta hash listesi
# bir oncekiyle BIREBIR ayni (ek yalniz alan varsa); deger kayarsa TUM katalogun D1 hash'i
# kaymistir (42.308 satir yeniden yazilir). Canli kanit: merge sonrasi `d1-sync --durum`.
SABIT_HASH_DEGERI = "d9266ec436a1626e"

HATALAR = []


def _yukle(ad, yol, degistir=None):
    with open(yol, encoding="utf-8") as f:
        kaynak = f.read()
    if degistir:
        eski, yeni = degistir
        if kaynak.count(eski) != 1:
            return None
        kaynak = kaynak.replace(eski, yeni)
    mod = types.ModuleType(ad)
    mod.__file__ = yol
    sys.modules[ad] = mod
    exec(compile(kaynak, yol, "exec"), mod.__dict__)
    return mod


def _urun(**ek):
    p = {"id": "sentetik-boy-etiketi", "kategori": "Otomobil",
         "baslik": "Sentetik Boy Etiketi Urunu", "aciklama": "Satir bir.",
         "fiyat": "350 TL", "gorseller": ["https://media.pruvo3d.com/urunler/sentetik-1.jpg"],
         "marka": [], "boy_secenekleri": [{"etiket": "Sol", "fark_tl": 0},
                                          {"etiket": "Sağ", "fark_tl": 0}]}
    p.update(ek)
    return {k: v for k, v in p.items() if v is not _SIL}


_SIL = object()


def eksenler(arama, build, duzelt):
    s = {}
    # S1
    h = []
    for d in GECERLI:
        if arama.boy_etiketi_sebebi(d) is not None:
            h.append("gecerli reddedildi %r" % d)
        if arama.katalog_alan_tip_sebebi("boy_etiketi", d) is not None:
            h.append("tip kapisi gecerliyi reddetti %r" % d)
    for d in GECERSIZ:
        if arama.boy_etiketi_sebebi(d) is None:
            h.append("gecersiz gecti %r" % (d,))
        if arama.katalog_alan_tip_sebebi("boy_etiketi", d) is None:
            h.append("tip kapisi gecersizi gecirdi %r" % (d,))
    s["S1"] = h
    # S2
    h = []
    yalniz = _urun(boy_secenekleri=_SIL, boy_etiketi="Taraf")
    if arama.boy_etiketi_baglam_sebebi(yalniz) is None:
        h.append("secenegi olmayan urunde etiket gecti")
    if not any(a == "boy_etiketi" for _, a, _, _ in arama.katalog_tip_ihlalleri([yalniz])):
        h.append("katalog_tip_ihlalleri baglamsiz etiketi YAKALAMADI")
    if arama.katalog_tip_ihlalleri([_urun(boy_etiketi="Taraf")]):
        h.append("gecerli etiketli urun ihlal sayildi")
    s["S2"] = h
    # S3
    h = []
    alansiz = arama.urun_hash(_urun())
    if alansiz != SABIT_HASH_DEGERI:
        h.append("alansiz kaydin hash'i KAYDI: %s != %s" % (alansiz, SABIT_HASH_DEGERI))
    t1 = arama.urun_hash(_urun(boy_etiketi="Taraf"))
    t2 = arama.urun_hash(_urun(boy_etiketi="Yön"))
    if t1 == alansiz or t1 == t2:
        h.append("etiket hash'e girmiyor (%s/%s/%s)" % (alansiz, t1, t2))
    s["S3"] = h
    # S4
    h = []
    if "boy_etiketi" not in duzelt.DEGISTIRILEBILIR:
        h.append("duzelt DEGISTIRILEBILIR'de boy_etiketi YOK")
    if duzelt._alan_tip_hatasi("boy_etiketi", "Taraf<") is None:
        h.append("duzelt gecersiz etiketi kabul etti")
    if duzelt._alan_tip_hatasi("boy_etiketi", "Taraf") is not None:
        h.append("duzelt gecerli etiketi reddetti")
    if not duzelt._boy_etiketi_ihlalleri([yalniz], {yalniz["id"]}):
        h.append("duzelt baglamsiz etiketi yazima birakti")
    s["S4"] = h
    # P1
    h = []
    try:
        # Sepet JS'i /varlik/urun.js'tedir; yayin_yuzey.govde onu sayfaya gomer (TAM sayfa).
        import yayin_yuzey  # noqa: E402
        sayfa = yayin_yuzey.govde(
            build.render_product(_urun(boy_etiketi="Taraf"), [_urun(boy_etiketi="Taraf")]),
            build.CIKTI_KOK)
    except BaseException as e:  # noqa: BLE001
        sayfa = ""
        h.append("render patladi %r" % (e,))
    if sayfa:
        if '<label for="boySec">Taraf</label>' not in sayfa:
            h.append("secici etiketi Taraf degil")
        if 'data-etiket="Taraf"' not in sayfa or 'data-ad="taraf"' not in sayfa:
            h.append("data-etiket/data-ad yok")
        if '"boy_etiketi": "Taraf"' not in sayfa and '"boy_etiketi":"Taraf"' not in sayfa:
            h.append("sayfa urun verisinde boy_etiketi yok")
        if 'boySec.getAttribute("data-ad")' not in sayfa or \
                's.boy_baslik = boySec.getAttribute("data-etiket")' not in sayfa:
            h.append("sayfa JS'i data-ad/data-etiket okumuyor")
    s["P1"] = h
    # P2
    h = []
    try:
        sayfa = build.render_product(_urun(), [_urun()])
        if '<label for="boySec">Boy</label>' not in sayfa:
            h.append("etiketsiz urunde secici Boy degil")
        if '"boy_etiketi"' in sayfa:
            h.append("etiketsiz urunde boy_etiketi basildi")
    except BaseException as e:  # noqa: BLE001
        h.append("render patladi %r" % (e,))
    s["P2"] = h
    # P3
    h = []
    try:
        build.render_product(_urun(boy_etiketi="Taraf<x>"), [_urun(boy_etiketi="Taraf<x>")])
        h.append("gecersiz etiket SESSIZCE gecti")
    except (SystemExit, ValueError):
        pass
    except BaseException as e:  # noqa: BLE001
        h.append("beklenmeyen hata %r" % (e,))
    s["P3"] = h
    # K1
    h = []
    if "boy_etiketi" not in build.OZET_KART_ALANLARI:
        h.append("OZET_KART_ALANLARI'nda yok")
    if build.OZET_KART_ALANLARI[:13] != ("id", "baslik", "kategori", "marka", "fiyat", "gorsel",
                                         "parametrik", "aciklama", "eski_fiyat", "tur",
                                         "tavsiyeFilament", "konfigur", "boy_secenekleri"):
        h.append("eski 13 konum KAYDI (bayat istemci indeksle okur)")
    k_var = build.kart_ozeti(_urun(boy_etiketi="Taraf"))
    k_yok = build.kart_ozeti(_urun())
    if k_var.get("boy_etiketi") != "Taraf":
        h.append("ozet kartinda etiket yok")
    if "boy_etiketi" in k_yok:
        h.append("etiketsiz kartta alan basildi")
    s["K1"] = h
    return s


def d1_ekseni(d1):
    h = []
    if d1.boy_etiketi_metin(_urun()) != "" or d1.boy_etiketi_metin(_urun(boy_etiketi="Taraf")) != "Taraf":
        h.append("boy_etiketi_metin yanlis")
    if "boy_etiketi" not in d1.KOLONLAR or "boy_etiketi" not in d1.ZORUNLU_KOLONLAR \
            or not any(a == "boy_etiketi" for a, _ in d1.GOC_KOLON):
        h.append("kolon KOLONLAR/ZORUNLU/GOC_KOLON'da eksik")
    with open(os.path.join(TOOLS, "d1-sema.sql"), encoding="utf-8") as f:
        if "boy_etiketi TEXT NOT NULL DEFAULT ''" not in f.read():
            h.append("d1-sema.sql'de kolon yok")
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(d1._KT_SEMA)
        for i, p in enumerate((_urun(boy_etiketi="Taraf"), _urun(id="sentetik-boy-2"))):
            conn.executescript(d1.satir_sql(p, i + 1, "hs", "h%d" % i))
        got = dict(conn.execute("SELECT id, boy_etiketi FROM urunler").fetchall())
        if got != {"sentetik-boy-etiketi": "Taraf", "sentetik-boy-2": ""}:
            h.append("sqlite geri okuma %r" % got)
    except Exception as e:  # noqa: BLE001
        h.append("satir_sql sqlite'ta kosmadi %r" % (e,))
    return h


NODE_BETIK = r'''
import worker from "./index.js";
import { boyEtiketiCoz } from "./boy-secenek.js";
import { onayEpostasiHtml } from "./eposta.js";
import fs from "node:fs";
console.log = () => {};
const g = JSON.parse(fs.readFileSync(process.env.PRUVO_BOY_ETIKETI_GIRDI, "utf8"));
const S = globalThis.PRUVO_SECENEK;
const out = {};
out.coz = g.vakalar.map((v) => boyEtiketiCoz(v));
const sat = {id: "x", malzeme: "PLA", renk: "Siyah", boy_etiket: "Sol", adet: 1};
out.ozetEtiketli = S.satirOzeti({kategori: "Otomobil", fiyat: "350 TL", boy_etiketi: "Taraf",
  boy_secenekleri: [{etiket: "Sol", fark_tl: 0}]}, sat).detay;
out.ozetEtiketsiz = S.satirOzeti({kategori: "Otomobil", fiyat: "350 TL",
  boy_secenekleri: [{etiket: "Sol", fark_tl: 0}]}, sat).detay;
const ix = new Map(g.urunler.map((u) => [u.id, u]));
const KATALOG = {prepare(sql) {
  const secilen = ((/SELECT ([^]*?) FROM /.exec(sql) || [])[1] || "")
    .split(",").map((x) => x.trim()).filter(Boolean);
  return {bind(...idler) { return {async all() {
    const results = [];
    for (const id of idler) { const u = ix.get(id); if (!u) continue;
      const o = {}; for (const c of secilen) { if (c in u) o[c] = u[c]; } results.push(o); }
    return {results};
  }, async first() { return null; }, async run() { return {}; }}; }};
}};
out.fiyat = [];
let ip = 1;
for (const id of g.idler) {
  const r = await worker.fetch(new Request("https://pruvo3d.com/api/shop/fiyat", {method: "POST",
    headers: {"Content-Type": "application/json", "CF-Connecting-IP": "10.8.0." + (ip++)},
    body: JSON.stringify({sepet: [{id, malzeme: "PLA", renk: "Siyah", renk_ozel: "",
      boy_etiket: "Sol", boy_baslik: "SAHTE", adet: 1}]})}),
    {SITE_URL: "https://pruvo3d.com", KATALOG, FIYAT_RATE_LIMIT: {async limit() { return {success: true}; }}},
    {waitUntil() {}});
  const govde = await r.json();
  const s = (govde.satirlar || [])[0] || {};
  out.fiyat.push({id, kod: r.status, boy_baslik: s.boy_baslik === undefined ? null : s.boy_baslik});
}
const sip = {siparis_no: "PRV-TEST", tarih: "2026-12-17", musteri_ad: "A", musteri_tel: "0",
  musteri_eposta: "a@b.c", adres: "x", tutar_kurus: 35000, kargo_kurus: 0};
const sx = (b) => ({id: "x", baslik: "X", kategori: "Otomobil", malzeme: "PLA", renk: "Siyah",
  adet: 1, birim_kurus: 35000, tutar_kurus: 35000, boy_etiket: "Sol", ...b});
try {
  out.epostaEtiketli = onayEpostasiHtml(sip, [sx({boy_baslik: "Taraf"})], {}, false);
  out.epostaEski = onayEpostasiHtml(sip, [sx({})], {}, false);
} catch (e) { out.epostaHata = String(e && e.stack || e); }
process.stdout.write(JSON.stringify(out));
'''


def node_ekseni(arama, d1):
    h = []
    BSK = _yukle("boy_secenekleri_kabul_etiket", os.path.join(TOOLS, "boy-secenekleri-kabul.py"))
    vakalar = [v for v in GECERLI + GECERSIZ if isinstance(v, str)]
    satir = lambda p: {  # noqa: E731
        "id": p["id"], "baslik": p["baslik"], "kategori": p["kategori"], "fiyat": p["fiyat"],
        "parametrik": 0, "gorsel": p["gorseller"][0], "konfigur": "", "tur": "",
        "boy_secenekleri": d1.boy_secenekleri_metin(p), "boy_etiketi": d1.boy_etiketi_metin(p)}
    urunler = [satir(_urun(id="etiketli", boy_etiketi="Taraf")), satir(_urun(id="etiketsiz"))]
    gecici = os.path.join(ROOT, ".boy-etiketi-test-girdi.json")
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump({"vakalar": vakalar, "urunler": urunler, "idler": ["etiketli", "etiketsiz"]},
                  f, ensure_ascii=False)
    os.environ["PRUVO_BOY_ETIKETI_GIRDI"] = gecici
    try:
        out = json.loads(BSK.worker_kos(NODE_BETIK, "boy etiketi kosucusu"))
    except Exception as e:  # noqa: BLE001
        return ["node kosmadi %r" % (e,)]
    finally:
        os.environ.pop("PRUVO_BOY_ETIKETI_GIRDI", None)
        os.remove(gecici)
    for v, js in zip(vakalar, out["coz"]):
        py = v if arama.boy_etiketi_sebebi(v) is None else ""
        if py != js:
            h.append("parite %r: python=%r js=%r" % (v, py, js))
    if "Taraf: Sol" not in (out.get("ozetEtiketli") or ""):
        h.append("satirOzeti etiketli %r" % out.get("ozetEtiketli"))
    if "Boy: Sol" not in (out.get("ozetEtiketsiz") or ""):
        h.append("satirOzeti etiketsiz %r" % out.get("ozetEtiketsiz"))
    fiyat = {x["id"]: x for x in out["fiyat"]}
    if fiyat["etiketli"]["kod"] != 200 or fiyat["etiketli"]["boy_baslik"] != "Taraf":
        h.append("Worker etiketli satir %r" % fiyat["etiketli"])
    if fiyat["etiketsiz"]["kod"] != 200 or fiyat["etiketsiz"]["boy_baslik"] is not None:
        h.append("Worker etiketsiz satir (istemci SAHTE etiketi sizdi mi) %r" % fiyat["etiketsiz"])
    if out.get("epostaHata"):
        h.append("e-posta patladi %s" % out["epostaHata"][:200])
    else:
        if "Taraf: Sol" not in out["epostaEtiketli"]:
            h.append("e-postada 'Taraf: Sol' yok")
        if "Seçenek: Sol" not in out["epostaEski"]:
            h.append("eski satir e-postada 'Seçenek: Sol' degil")
    return h


def kaynak_ekseni():
    h = []
    with open(os.path.join(ROOT, "shop", "src", "yonet.js"), encoding="utf-8") as f:
        yonet = f.read()
    if "esc(k.boy_baslik||'Seçenek')" not in yonet or "boy_baslik: k.boy_baslik" not in yonet:
        h.append("yonetim paneli satir adini okumuyor")
    with open(os.path.join(ROOT, "shop", "src", "index.js"), encoding="utf-8") as f:
        ix = f.read()
    if '" [" + boyBasligi(s) + ": "' not in ix or "s.boy_baslik + \": \"" not in ix:
        h.append("uretim notu / dekont satir adini okumuyor")
    with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
        if '(satir.boy_baslik || "Boy") + ": " + satir.boy_etiket' not in f.read():
            h.append("index.html kayip satir ozeti satir adini okumuyor")
    return h


SEPET_CAPASI = "          s.boy_baslik = x.boy_baslik.slice(0, 30);\n"


def sepet_ekseni(degistir=None):
    """sepetYukle GERCEK kodu: localStorage'a yazilan satir geri okununca satir adi durur."""
    with open(os.path.join(ROOT, "secenekler.js"), encoding="utf-8") as f:
        kaynak = f.read()
    if degistir:
        if kaynak.count(degistir[0]) != 1:
            return None
        kaynak = kaynak.replace(*degistir)
    satirlar = [{"id": "a", "boy_etiket": "Sol", "boy_baslik": "Taraf"},
                {"id": "b", "boy_etiket": "Sol"},
                {"id": "c", "boy_baslik": "Taraf"}]
    betik = ("globalThis.localStorage={getItem:()=>%s};\n%s\n"
             "const S=globalThis.PRUVO_SECENEK;console.log('SEPET='+JSON.stringify("
             "S.sepetYukle().map(s=>[s.boy_baslik||null,s.boy_etiket])));"
             % (json.dumps(json.dumps(satirlar)), kaynak))
    r = subprocess.run(["node", "-"], input=betik, capture_output=True, text=True, timeout=60)
    ham = [s for s in r.stdout.splitlines() if s.startswith("SEPET=")]
    if r.returncode != 0 or not ham:
        return ["node kosamadi: " + r.stderr.strip()[-200:]]
    olculen = json.loads(ham[-1][6:])
    beklenen = [["Taraf", "Sol"], [None, "Sol"], [None, None]]
    return [] if olculen == beklenen else ["sepet %s, beklenen %s" % (olculen, beklenen)]


def siparis_ekseni():
    h = []
    sp = _yukle("siparisler_boy_etiketi", os.path.join(TOOLS, "siparisler.py"))
    satir = {"id": "x", "baslik": "X", "malzeme": "PLA", "renk": "Siyah", "adet": 1,
             "tutar_kurus": 35000, "boy_etiket": "Sol"}
    for kalem, beklenen in ((dict(satir, boy_baslik="Taraf"), "Taraf: Sol"),
                            (satir, "secenek: Sol")):
        row = {"siparis_no": "PRV-1", "tarih": "2026-12-17", "durum": "odendi",
               "odeme_yontemi": "kart", "tutar_kurus": 35000, "kargo_kurus": 0, "kdv_kurus": 0,
               "musteri_ad": "A B", "musteri_tel": "05000000000",
               "urunler": json.dumps([kalem], ensure_ascii=False)}
        metin = sp.format_siparis(row)
        if beklenen not in metin:
            h.append("siparisler.py %r yok" % beklenen)
    return h


def main():
    arama_yol = os.path.join(TOOLS, "arama.py")
    build_yol = os.path.join(TOOLS, "build.py")
    import arama  # noqa: E402
    import build  # noqa: E402
    duzelt = _yukle("duzelt_boy_etiketi", os.path.join(TOOLS, "duzelt.py"))
    d1 = _yukle("d1_sync_boy_etiketi", os.path.join(TOOLS, "d1-sync.py"))

    if len(sys.argv) == 2 and sys.argv[1] == "--eski-hash":
        print("ESKI_HASH=%s" % arama.urun_hash(_urun()))
        return 0
    if not shutil.which("node"):
        print("BOY_ETIKETI=OLCULEMEDI sebep=node-yok")
        return 2

    temel = eksenler(arama, build, duzelt)
    temel["D1"] = d1_ekseni(d1)
    temel["J1"] = node_ekseni(arama, d1)
    temel["Y1"] = kaynak_ekseni()
    temel["C1"] = sepet_ekseni()
    temel["O1"] = siparis_ekseni()
    gecen = 0
    for ad, hata in temel.items():
        print("VAKA=%s OLCULEN=%s SONUC=%s" % (ad, "; ".join(map(str, hata)) or "beklenen",
                                              "KALDI" if hata else "GECTI"))
        gecen += not hata

    mutantlar = (
        ("M1", "arama", ("BOY_ETIKETI_EN_COK = 30", "BOY_ETIKETI_EN_COK = 300"), "S1"),
        ("M2", "arama", ('    if BOY_ETIKETI_ALAN in u and not u.get("boy_secenekleri"):',
                         '    if False:'), "S2"),
        ("M3", "build", ("    return ('<div class=\"opsiyon-row\"><label for=\"boySec\">%s</label>'",
                         "    return ('<div class=\"opsiyon-row\"><label for=\"boySec\">Boy</label><!--%s-->'"),
         "P1"),
        ("M4", "build", ('        kart["boy_etiketi"] = p.get("boy_etiketi")',
                         '        pass'), "K1"),
        ("M5", "arama", ("    if sebep:\n        raise ValueError(sebep)\n    return u[BOY_ETIKETI_ALAN]",
                         "    if sebep:\n        return BOY_ETIKETI_VARSAYILAN\n    return u[BOY_ETIKETI_ALAN]"),
         "P3"),
    )
    olen = 0
    for ad, hangi, degistir, vaka in mutantlar:
        if hangi == "arama":
            m_arama = _yukle("arama", arama_yol, degistir)
            m_build = _yukle("build", build_yol) if m_arama is not None else None
        else:
            m_arama = _yukle("arama", arama_yol)
            m_build = _yukle("build", build_yol, degistir)
        if m_arama is None or m_build is None:
            print("MUTANT=%s OLCULEN=CAPA_TUTMADI SONUC=YASADI" % ad)
            continue
        sonuc = eksenler(m_arama, m_build, duzelt)
        oldu = bool(sonuc[vaka])
        print("MUTANT=%s VAKA=%s OLCULEN=%s SONUC=%s" % (
            ad, vaka, "; ".join(map(str, sonuc[vaka]))[:160] or "vaka-yesil",
            "OLDU" if oldu else "YASADI"))
        olen += oldu
    _yukle("arama", arama_yol)

    m6 = sepet_ekseni((SEPET_CAPASI, ""))
    print("MUTANT=M6 VAKA=C1 OLCULEN=%s SONUC=%s" % (
        "CAPA_TUTMADI" if m6 is None else "; ".join(m6)[:160] or "vaka-yesil",
        "OLDU" if m6 else "YASADI"))
    olen += bool(m6)
    mutant_adet = len(mutantlar) + 1
    print("BOY_ETIKETI VAKA=%d/%d MUTANT=%d/%d" % (gecen, len(temel), olen, mutant_adet))
    return 0 if gecen == len(temel) and olen == mutant_adet else 1


if __name__ == "__main__":
    sys.exit(main())
