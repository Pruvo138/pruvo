#!/usr/bin/env python3
"""K59 kabul kapisi: boy secenegi D1 -> edge kart -> odeme fiyat paritesi."""

import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
SHOP = os.path.join(ROOT, "shop")
SRC = os.path.join(SHOP, "src")
EDGE_WORKER = "/Users/okan/dev/pruvo-bot/worker/src/index.js"
sys.path.insert(0, TOOLS)

import arama
import build
import yayin_yuzey


def modul_yukle(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def python_ekseni():
    d1 = modul_yukle("d1_sync_boy_kabul", os.path.join(TOOLS, "d1-sync.py"))
    urun = {
        "id": "boy-kabul-urunu", "baslik": "Boy Kabul Urunu", "kategori": "Otomobil",
        "marka": [], "fiyat": "100 TL", "gorseller": ["https://media.example/x.jpg"],
        "aciklama": "Kabul fiksturu",
        "boy_secenekleri": [{"etiket": "S", "fark_tl": 0},
                             {"etiket": "L", "fark_tl": 50}],
    }
    if arama.katalog_alan_tip_sebebi("boy_secenekleri", urun["boy_secenekleri"]):
        raise AssertionError("gecerli boy semasi reddedildi")
    if not arama.katalog_alan_tip_sebebi(
            "boy_secenekleri", [{"etiket": "L", "fark_tl": -1}]):
        raise AssertionError("negatif boy farki kabul edildi")
    kart = build.kart_ozeti(urun)
    if kart.get("boy_secenekleri") != urun["boy_secenekleri"]:
        raise AssertionError("edge karti boy_secenekleri alanini tasimadi")
    conn = sqlite3.connect(":memory:")
    conn.executescript(d1._KT_SEMA)
    h1 = arama.urun_hash(urun)
    conn.executescript(d1.satir_sql(urun, 1, "hs", h1))
    yazilan = conn.execute(
        "SELECT boy_secenekleri FROM urunler WHERE id='boy-kabul-urunu'").fetchone()[0]
    if json.loads(yazilan) != urun["boy_secenekleri"]:
        raise AssertionError("D1 boy secenekleri geri-okumasi ayristi")
    degisen = dict(urun)
    degisen["boy_secenekleri"] = [{"etiket": "S", "fark_tl": 0},
                                   {"etiket": "L", "fark_tl": 60}]
    if arama.urun_hash(degisen) == h1:
        raise AssertionError("boy farki degisimi urun hash'ini degistirmedi")


def dinamik_edge_ekseni():
    """Canli /ara kartinin sahibi kardes Worker da alani tasiyor mu?"""
    if not os.path.exists(EDGE_WORKER):
        print("EDGE_EKSENI=OLCULEMEDI (kardes depo yok: %s)" % EDGE_WORKER)
        return False
    kaynak = open(EDGE_WORKER, encoding="utf-8").read()
    sabit = re.search(r'const KART_ALANLARI\s*=\s*"([^"]*)"', kaynak)
    if not sabit or "boy_secenekleri" not in sabit.group(1):
        raise AssertionError("dinamik edge Worker KART_ALANLARI boy_secenekleri kolonunu tasimiyor")
    govde = re.search(r"function kartaCevir\(r\) \{([\s\S]*?)\n\}", kaynak)
    if not govde or "boy_secenekleri" not in govde.group(1):
        raise AssertionError("dinamik edge Worker kartaCevir boy_secenekleri alanini acmiyor")
    return True


NODE_KABUL = r'''
import worker from "./index.js";

const urun = {id:"boy-kabul-urunu", baslik:"Boy Kabul Urunu", kategori:"Otomobil",
  fiyat:"100 TL", parametrik:0, gorsel:"", konfigur:"", tur:"",
  boy_secenekleri:JSON.stringify([{etiket:"S",fark_tl:0},{etiket:"L",fark_tl:50}])};

function katalog(kolonsuz) {
  return {prepare(sql) {
    const secilen = ((/SELECT ([^]*?) FROM /.exec(sql) || [])[1] || "")
      .split(",").map((x) => x.trim()).filter(Boolean);
    if (kolonsuz && secilen.includes("boy_secenekleri")) {
      return {bind() { return {async all() { throw new Error("no such column: boy_secenekleri"); }}; }};
    }
    return {bind(...idler) { return {async all() {
      const out = {};
      for (const c of secilen) { if (c in urun) out[c] = urun[c]; }
      return {results: idler.includes(urun.id) ? [out] : []};
    },
    // /baslat yolu: siparis no carpisma sorgusu (yok) + INSERT (D1 kaydi yakalanir).
    async first() { return null; },
    async run() { if (/^\s*INSERT INTO siparisler/.test(sql)) yazilan.push(idler); return {}; },
    }; }};
  }};
}
const yazilan = [];

let ip = 1;
async function prova(boy, kolonsuz=false) {
  const kalem = {id:urun.id, malzeme:"PLA", renk:"Siyah", adet:1};
  if (boy !== undefined) kalem.boy_etiket = boy;
  const request = new Request("https://pruvo3d.com/api/shop/fiyat", {method:"POST",
    headers:{"Content-Type":"application/json", "CF-Connecting-IP":"10.0.0." + ip++},
    body:JSON.stringify({sepet:[kalem]})});
  const env = {SITE_URL:"https://pruvo3d.com", KATALOG:katalog(kolonsuz),
    FIYAT_RATE_LIMIT:{async limit(){return {success:true};}}};
  const cevap = await worker.fetch(request, env, {waitUntil(){}});
  return {kod:cevap.status, govde:await cevap.json()};
}

const gecerli = await prova("L");
if (gecerli.kod !== 200 || gecerli.govde.satirlar[0].birim_kurus !== 15000) {
  throw new Error("gecerli L boyu 15000 kurus olmadi: " + JSON.stringify(gecerli));
}
const gecersiz = await prova("XL");
if (gecersiz.kod !== 400 || gecersiz.govde.hata !== "gecersiz-boy") {
  throw new Error("bilinmeyen boy fail-closed reddedilmedi: " + JSON.stringify(gecersiz));
}
const eksik = await prova(undefined);
if (eksik.kod !== 400 || eksik.govde.hata !== "boy-secimi-zorunlu") {
  throw new Error("boy secimi atlanabildi: " + JSON.stringify(eksik));
}
const gocYok = await prova("L", true);
if (gocYok.kod !== 400 || gocYok.govde.hata !== "boy-desteklenmiyor") {
  throw new Error("D1 kolonu yokken fail-closed davranmadi: " + JSON.stringify(gocYok));
}
// URETIME GIDEN BILGI (17 Ara 2026): dogrulanan boy_etiket siparis satirina YAZILMALI —
// yoksa D1 kaydi / Telegram / e-posta / panel Sol mu Sag mi bilmez (yanlis parca basilir).
if (gecerli.govde.satirlar[0].boy_etiket !== "L") {
  throw new Error("/fiyat satiri boy_etiket tasimiyor (sepetiFiyatla dusuruyor): " +
    JSON.stringify(gecerli.govde.satirlar[0]));
}
// /baslat havale yolu (iyzico'suz; Turnstile/hiz siniri binding'i yok -> fail-open kollari):
// D1 INSERT'in urunler JSON'u + Telegram mesaji boy_etiket'i tasir.
const telegramlar = [];
globalThis.fetch = async (u, o) => {
  if (String(u).indexOf("/sendMessage") !== -1) telegramlar.push(JSON.parse(o.body).text);
  return new Response("{}", {status: 200});
};
const bekleyen = [];
const hv = await worker.fetch(new Request("https://pruvo3d.com/api/shop/baslat", {method:"POST",
  headers:{"Content-Type":"application/json", "CF-Connecting-IP":"10.0.1.1"},
  body:JSON.stringify({odeme:"havale", sozlesme_onay:true,
    sepet:[{id:urun.id, malzeme:"PLA", renk:"Siyah", renk_ozel:"", boy_etiket:"L", adet:1}],
    musteri:{ad:"Test Musteri", tel:"5425551122", eposta:"test@example.com", sehir:"Mugla",
             adres:"Test mahallesi no 1"}})}),
  {SITE_URL:"https://pruvo3d.com", KATALOG:katalog(false), HAVALE_IBAN:"TR00TEST",
   HAVALE_UNVAN:"TEST", TELEGRAM_TOKEN:"t", TELEGRAM_CHAT:"c"},
  {waitUntil(p){ bekleyen.push(p); }});
await Promise.all(bekleyen);
const hvGovde = await hv.json();
if (hv.status !== 200 || !hvGovde.havale) {
  throw new Error("/baslat havale 200 donmedi: " + hv.status + " " + JSON.stringify(hvGovde));
}
const d1Urunler = (yazilan[0] || []).find((x) => typeof x === "string" && x.startsWith("[{"));
const d1Satir = d1Urunler ? JSON.parse(d1Urunler)[0] : null;
if (!d1Satir || d1Satir.boy_etiket !== "L") {
  throw new Error("D1 siparis kaydi boy_etiket tasimiyor: " + d1Urunler);
}
if (!telegramlar.length || telegramlar[0].indexOf("[Seçenek: L]") === -1) {
  throw new Error("Okan Telegram bildirimi secenegi soylemiyor: " + JSON.stringify(telegramlar));
}
console.log("URETIM_BILGISI D1=L TELEGRAM=L");
'''


def js_ekseni():
    worker_kos(NODE_KABUL, etiket="Worker boy kabul ekseni")


def worker_kos(betik, etiket="Worker kosucusu"):
    """shop/src'nin JSON-gomulu gecici kopyasinda `betik`i (ESM, ./index.js import eder)
    kosar; stdout doner. tools/boy-sepet-odeme-test.py H3 de bu kosucuyu kullanir."""
    gecici = tempfile.mkdtemp(prefix="src-boy-kabul-", dir=SHOP)
    try:
        for ad in os.listdir(SRC):
            # .mjs de kopyalanir: yonet.js `./kanal-sinif.mjs` import eder (K357);
            # yalniz-.js filtresi kopyada modulu birakmayip ERR_MODULE_NOT_FOUND uretti.
            if not ad.endswith((".js", ".mjs")):
                continue
            kaynak = open(os.path.join(SRC, ad), encoding="utf-8").read()
            def json_gom(eslesme):
                degisken, goreli = eslesme.group(1), eslesme.group(2)
                json_yolu = os.path.normpath(os.path.join(SRC, goreli))
                ham = open(json_yolu, encoding="utf-8").read().strip()
                json.loads(ham)
                return "const %s = %s;" % (degisken, ham)
            kaynak = re.sub(
                r'^import\s+([A-Za-z_$][\w$]*)\s+from\s+"([^"]+\.json)";[ \t]*$',
                json_gom, kaynak, flags=re.M)
            with open(os.path.join(gecici, ad), "w", encoding="utf-8") as f:
                f.write(kaynak)
        with open(os.path.join(gecici, "package.json"), "w", encoding="utf-8") as f:
            json.dump({"type": "module"}, f)
        kabul = os.path.join(gecici, "kabul.mjs")
        with open(kabul, "w", encoding="utf-8") as f:
            f.write(betik)
        sonuc = subprocess.run(
            ["node", kabul], cwd=ROOT,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        if sonuc.returncode != 0:
            raise AssertionError("%s KIRMIZI:\n%s%s" % (etiket, sonuc.stdout, sonuc.stderr))
        return sonuc.stdout
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


# =============================================================================
# 🔴 BOY ÖN SEÇİM YOK — ZORUNLU SEÇİM (Okan, 3 Ara) · B1/B2/B3 + BM1/BM2
# Okan aynen: "bu tür varyasyonlarda ön seçim olmamalı müşteri yanlışlıkla sipariş
# verebilir. varyasyon seçimi yapılmadan sepete eklemede bu bölge titreyerek kırmızı
# çerçeveyle uyarılsın."
# =============================================================================

# Sayfa JS'i kalıbı: boySec boşsa eksik sayılır → satır titrer + "boy" metinli uyarı.
BOY_JS_KALIBI = (
    "var eksikB = !!boySec && !boySec.value;",
    'titret(boySec.closest(".opsiyon-row") || boySec)',
    'eksikAd.push(boySec.getAttribute("data-ad") || "boy")',
    'hataGoster("Sepete eklemek için " + (boySec.getAttribute("data-ad") || "boy") + " seçin.");',
)
# Bu metin YALNIZCA KART_SECIM bloğunun DIŞındaki boy kapısında bulunur →
# "KART_SECIM dışında da çalışır" iddiasının SAYFA üzerindeki kanıtı.
BOY_JS_DIS_KAPI = 'hataGoster("Sepete eklemek için " + (boySec.getAttribute("data-ad") || "boy") + " seçin.");'


def _sayfa(mod, p, havuz):
    """Sayfanın TAM hali: CSS/JS yerine konmuş. Sepet kapısının JS'i sayfa gövdesinde
    değil /varlik/urun.js içindedir; govde() onu sayfaya gömer (sepet-secim-kapisi.py
    ile aynı desen)."""
    ham = mod.render_product(p, havuz, None)
    return yayin_yuzey.govde(ham, mod.CIKTI_KOK)


def boy_kontrol(mod):
    """(b1, b2, b3, hatalar) — verilen build modulune göre ölçüm (yan etkisiz)."""
    hatalar = []
    tum = mod.load_products(mod.JSON_PATH)
    boylu = [p for p in tum if p.get("boy_secenekleri")]

    # --- B1: boylu ürün sayfasında boySec İLK option "Seçiniz" (value="" + selected
    #         + disabled); diğer option'larda `selected` YOK (ön seçim YOK).
    b1 = bool(boylu)
    if not boylu:
        hatalar.append("B1: katalogda boy_secenekli ürün YOK")
    for p in boylu:
        havuz = [x for x in tum if x.get("kategori") == p.get("kategori")][:12]
        html = _sayfa(mod, p, havuz)
        m = re.search(r'<select id="boySec"[^>]*>(.*?)</select>', html, re.S)
        if not m:
            b1 = False
            hatalar.append("B1: %s sayfasında boySec YOK" % p.get("id"))
            continue
        opts = re.findall(r"<option\b[^>]*>.*?</option>", m.group(1), re.S)
        if not opts:
            b1 = False
            hatalar.append("B1: %s sayfasında boySec option YOK" % p.get("id"))
            continue
        ilk = opts[0]
        if not ('value=""' in ilk and "selected" in ilk and "disabled" in ilk
                and ">Seçiniz<" in ilk):
            b1 = False
            hatalar.append("B1: %s ilk option 'Seçiniz' değil: %r"
                          % (p.get("id"), ilk[:90]))
        fazla = [o for o in opts[1:] if "selected" in o]
        if fazla:
            b1 = False
            hatalar.append("B1: %s başka option'da selected VAR: %r"
                          % (p.get("id"), fazla[:2]))

    # --- B2: sayfa JS'i — boySec boş → titret + "boy" metinli uyarı; KART_SECIM dışı da.
    b2 = False
    if not boylu:
        hatalar.append("B2: boylu ürün yok — ölçülemedi")
    else:
        p = boylu[0]
        havuz = [x for x in tum if x.get("kategori") == p.get("kategori")][:12]
        html = _sayfa(mod, p, havuz)
        eksik = [k for k in BOY_JS_KALIBI if k not in html]
        if eksik:
            b2 = False
            hatalar.append("B2: sayfa JS'inde boy kapısı eksik: %r" % (eksik[:2],))
        elif BOY_JS_DIS_KAPI not in html:
            b2 = False
            hatalar.append("B2: KART_SECIM dışı boy kapısı sayfada YOK")
        else:
            b2 = True

    # --- B3: boysuz ürün sayfasında boySec YOK + malzeme/renk sepet kapısı DEĞİŞMEDİ.
    b3 = False
    boysuz = None
    for p in tum:
        if not p.get("boy_secenekleri") and p.get("kategori") in mod.FONKSIYONEL_KATEGORILER:
            boysuz = p
            break
    if boysuz is None:
        hatalar.append("B3: boysuz fonksiyonel ürün bulunamadı")
    else:
        havuz = [x for x in tum if x.get("kategori") == boysuz.get("kategori")][:12]
        html = _sayfa(mod, boysuz, havuz)
        sorun = []
        if 'id="boySec"' in html:
            sorun.append("boysuz üründe boySec BASILI")
        if "var eksikM = !seciliMalzeme;" not in html:
            sorun.append("malzeme/renk sepet kapısı bozuldu")
        if "hataGoster(eksikAd.length" not in html:
            sorun.append("metinli uyarı kapısı bozuldu")
        if sorun:
            b3 = False
            hatalar.append("B3: %s — %s" % (boysuz.get("id"), "; ".join(sorun)))
        else:
            b3 = True
    return b1, b2, b3, hatalar


# --- MUTANTLAR (izole kopya): BM1 placeholder kaldırıldı -> B1 KIRMIZI ·
#     BM2 boy kontrolü kaldırıldı -> B2 KIRMIZI.
MUTANT_BM1 = (
    ('    opts = [\'<option value="" selected disabled>Seçiniz</option>\']',
     "    opts = []"),
)

MUTANT_BM2 = (
    ("    var eksikB = !!boySec && !boySec.value;",
     "    var eksikB = false;"),
    ('        if(eksikB){{ titret(boySec.closest(".opsiyon-row") || boySec); '
     'eksikAd.push(boySec.getAttribute("data-ad") || "boy"); }}\n', ""),
    ('    if(eksikB){{ titret(boySec.closest(".opsiyon-row") || boySec); '
     'hataGoster("Sepete eklemek için " + (boySec.getAttribute("data-ad") || "boy") + " seçin."); '
     'try {{ boySec.scrollIntoView({{ behavior:"smooth", block:"center" }}); }} catch(e) {{}} '
     'try {{ boySec.focus(); }} catch(e) {{}} return; }}\n', ""),
)


def _izole_kopya():
    """Mutant için izole kopya: tools/ GERÇEK kopyalanır, kökün geri kalanı symlink
    (sepet-secim-kapisi.py ile aynı desen). Üreten temizler — temp dizin SİLİNİR."""
    tmp = tempfile.mkdtemp(prefix="boy-mutant-")
    shutil.copytree(TOOLS, os.path.join(tmp, "tools"), symlinks=True)
    for ad in os.listdir(ROOT):
        if ad in ("tools", ".git", "varlik", "urun", "_yayin"):
            continue
        os.symlink(os.path.join(ROOT, ad), os.path.join(tmp, ad))
    return tmp


def _build_modul(kok, mutasyon=()):
    """(mod, hata) — izole kopyadaki build.py'yi mutasyona uğratıp modülü yükler."""
    yol = os.path.join(kok, "tools", "build.py")
    with open(yol, encoding="utf-8") as f:
        kaynak = f.read()
    for eski, yeni in mutasyon:
        if eski not in kaynak:
            return None, "mutasyon uygulanamadı: %r" % eski[:70]
        kaynak = kaynak.replace(eski, yeni, 1)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(kaynak)
    spec = importlib.util.spec_from_file_location("build_mutant", yol)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.join(kok, "tools"))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(os.path.join(kok, "tools"))
    return mod, None


def mutant_ekseni():
    """(bm1, bm2, hatalar) — mutant beklenen KIRMIZI'yı veriyorsa YESIL sayılır."""
    hatalar = []
    bm1 = bm2 = False
    for kod, mutasyon, hangi in (("BM1", MUTANT_BM1, 1), ("BM2", MUTANT_BM2, 2)):
        tmp = _izole_kopya()
        try:
            mod, hata = _build_modul(tmp, mutasyon)
            if hata:
                hatalar.append("%s: %s" % (kod, hata))
                continue
            b1, b2, b3, _ = boy_kontrol(mod)
            kirmizi = (not b1) if hangi == 1 else (not b2)
            if kirmizi:
                if hangi == 1:
                    bm1 = True
                else:
                    bm2 = True
            else:
                hatalar.append("%s: mutant beklenen KIRMIZI'yı vermedi (ölçüm ölçmedi)"
                               % kod)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return bm1, bm2, hatalar


def once_kirmizi_olc():
    """Yeni vakaların ESKİ kodda KIRMIZI olduğunu ölçer. BİLGİ amaçlı — rc'ye ETKİ
    ETMEZ: merge sonrası origin/main değişeceği için ASLA kapı değildir."""
    try:
        kaynak = subprocess.run(["git", "-C", ROOT, "show", "origin/main:tools/build.py"],
                                capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return "OLCULEMEDI: %s" % e
    if kaynak.returncode != 0:
        return "OLCULEMEDI: origin/main:tools/build.py alinamadi"
    tmp = _izole_kopya()
    try:
        with open(os.path.join(tmp, "tools", "build.py"), "w", encoding="utf-8") as f:
            f.write(kaynak.stdout)
        mod, hata = _build_modul(tmp)
        if hata:
            return "OLCULEMEDI: %s" % hata
        b1, b2, _b3, _ = boy_kontrol(mod)
        return "B1=%s B2=%s" % ("KIRMIZI" if not b1 else "YESIL",
                                "KIRMIZI" if not b2 else "YESIL")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    python_ekseni()
    edge_olculdu = dinamik_edge_ekseni()
    js_ekseni()
    # --- YENİ: boy ÖN SEÇİM YOK / zorunlu seçim (Okan, 3 Ara) — B1/B2/B3 + BM1/BM2
    b1, b2, b3, hh = boy_kontrol(build)
    for m in hh:
        print("  x %s" % m)
    print("B1 render (boylu urunde boySec ilk option 'Seciniz' + value=\"\" + selected + "
          "disabled; baska option'da selected 0): %s" % ("YESIL" if b1 else "KIRMIZI"))
    print("B2 JS (boySec bos -> titret + 'boy' metinli uyari; KART_SECIM disinda da): %s"
          % ("YESIL" if b2 else "KIRMIZI"))
    print("B3 boysuz urunde boySec YOK + malzeme/renk sepet kapisi degismedi: %s"
          % ("YESIL" if b3 else "KIRMIZI"))
    print("ONCE-KIRMIZI (eski kodda yeni vakalar): %s" % once_kirmizi_olc())
    bm1, bm2, mh = mutant_ekseni()
    for m in mh:
        print("  x %s" % m)
    print("BM1 mutant (placeholder kaldirildi -> B1 KIRMIZI): %s"
          % ("YESIL" if bm1 else "KIRMIZI"))
    print("BM2 mutant (boy kontrolu kaldirildi -> B2 KIRMIZI): %s"
          % ("YESIL" if bm2 else "KIRMIZI"))
    bayrak = "EDGE=2" if edge_olculdu else "EDGE=KAPSAM_DISI"
    if b1 and b2 and b3 and bm1 and bm2:
        print("K59 BOY_SECENEKLERI KABUL: D1=1 %s ODEME=4 BOY_B1=YESIL BOY_B2=YESIL "
              "BOY_B3=YESIL BOY_BM1=YESIL BOY_BM2=YESIL TEST_RC=0" % bayrak)
        return 0
    print("K59 BOY_SECENEKLERI KABUL: D1=1 %s ODEME=4 BOY_B1=%s BOY_B2=%s BOY_B3=%s "
          "BOY_BM1=%s BOY_BM2=%s TEST_RC=1"
          % (bayrak, "YESIL" if b1 else "KIRMIZI", "YESIL" if b2 else "KIRMIZI",
             "YESIL" if b3 else "KIRMIZI", "YESIL" if bm1 else "KIRMIZI",
             "YESIL" if bm2 else "KIRMIZI"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
