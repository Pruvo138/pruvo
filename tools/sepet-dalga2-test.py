#!/usr/bin/env python3
"""SEPET DALGA 2 — mobil sepet onarimi (ArTisT 22 Ara denetimi, kusur 8 · 9 · 6 · 10) kabul testi.

    python3 tools/sepet-dalga2-test.py

MADDELER (ArTisT kusur numarasi):
  K8  DOKUNMA ALANI  sepet paneli ve odeme formundaki −/+ · x · kapat · "Sepeti temizle" ·
                     onay kutusu · yontem secimi en az 44 px.
  K9  FORM YAZISI    odeme formu alanlari 16 px (iOS odakta sayfayi yakinlastirmasin).
  K6  MALZEME BALONU acik balon kadar yer kapsayicinin altinda acilir (renk dugmeleri balonun
                     altina iner); balon kapaninca yer geri verilir; hover balonu yalniz farede.
  K10 SECIM UYARISI  acik uyari her secimde tazelenir: tamamlanan grubun adi duser, eksik kalan
                     (boy/taraf dahil) DURUR; hepsi tamamlaninca kapanir.
  D3  URUN SAYFASI   (dalga 3, 23 Ara) adet −/+ ve adet alani, renk dugmeleri, secim ve metin
                     alanlari en az 44 px; alan yazisi 16 px; dar ekran kurali bunlari KUCULTMEZ.

OLCUM YOLU: D3 build.PAGE_CSS'ten ayni cozucuyle; K8/K9 index.html'in <style> blogundan (secici eslesen kurallar, ozgulluk + sira ile
cozulur); K6/K10 GERCEK build.render_product ciktisinin KENDI JS'i node:vm'de kosar
(tools/sepet-secim-kapisi.py kosucusu; kod kopyasi YOK).
NE IDDIA EDILMEZ: gercek piksel yerlesimi (tarayici isi; canli 375 px kabulunde olculur).
MUTANT: bellekte/gecici kopyada uretilir (canli dosyaya ASLA), adli iddiayi dusurmek ZORUNDA;
kontrol mutanti YESIL kalmak ZORUNDA.

CIKIS: 0 yesil · 1 kirmizi · 2 olculemedi (node yok). Son satir:
  SEPET_DALGA2 VAKA=<n>/<n> MUTANT=<olen>/<toplam> rc=<0|1>
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

EN_AZ = 44

# ------------------------------------------------------------------ K8 / K9 — CSS cozumu
_YORUM = re.compile(r"/\*.*?\*/", re.S)


def kurallar(html):
    """index.html <style> -> [(secici, {ozellik: deger}, sira)] (yalniz taban, @media DISI)."""
    css = _YORUM.sub("", "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S)))
    css = re.sub(r"@[a-z-]+[^{}]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)
    cikti = []
    for sira, (seciciler, govde) in enumerate(re.findall(r"([^{}]+)\{([^{}]*)\}", css)):
        oz = {}
        for bildirim in govde.split(";"):
            if ":" in bildirim:
                ad, deger = bildirim.split(":", 1)
                oz[ad.strip()] = deger.strip()
        for s in seciciler.split(","):
            cikti.append((" ".join(s.split()), oz, sira))
    return cikti


def ozgulluk(secici):
    return (len(re.findall(r"[.:\[]", secici)),
            len(re.findall(r"(?:^|[\s>])[a-z][a-z0-9]*", secici)))


def coz(kural_listesi, seciciler, ozellik):
    """Verilen secici kumesinin (ayni ogeye degen kurallar) kazanan degeri ya da None."""
    aday = [(ozgulluk(s), sira, oz[ozellik]) for s, oz, sira in kural_listesi
            if s in seciciler and ozellik in oz]
    return max(aday)[2] if aday else None


def px(deger):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)px", deger or "")
    return float(m.group(1)) if m else None


FORM = (".odeme-form input", ".odeme-form textarea")
ONAY_INPUT = (".odeme-form input", ".odeme-form .onay-kutu input", ".onay-kutu input",
              ".odeme-form .onay-kutu > input")
YONTEM_INPUT = (".odeme-form input", ".odeme-form .odeme-yontem input")


def css_vakalari(html):
    k = kurallar(html)
    v = {}

    def kare(kod, ad, *sec):
        g, y = px(coz(k, sec, "width")), px(coz(k, sec, "height"))
        v[kod] = (g is not None and y is not None and g >= EN_AZ and y >= EN_AZ,
                  "%s en az %dx%d (olculen %s x %s)" % (ad, EN_AZ, EN_AZ, g, y))

    def boy(kod, ad, *sec):
        y = px(coz(k, sec, "min-height"))
        v[kod] = (y is not None and y >= EN_AZ, "%s en az %d px (olculen %s)" % (ad, EN_AZ, y))

    kare("V-K8a", "adet −/+ dugmesi", ".cart-adet button")
    kare("V-K8b", "satir silme (x)", ".cart-item-remove")
    kare("V-K8c", "panel kapatma (x)", ".cart-close")
    kare("V-K8d", "odeme hatasi kapatma (x)", ".odeme-donus-kapat")
    boy("V-K8e", '"Sepeti temizle"', ".cart-clear")
    boy("V-K8f", "odeme yontemi satiri", ".odeme-yontem label")
    boy("V-K8g", "sozlesme onayi satiri", ".onay-kutu")
    # Onay kutusu: kutu + yatay bosluk = dokunma sutunu (etiketin tamami kutuyu isaretler)
    en = px(coz(k, ONAY_INPUT, "width"))
    bosluk = re.fullmatch(r"0 (\d+)px", coz(k, ONAY_INPUT, "margin") or "")
    sutun = en + 2 * int(bosluk.group(1)) if en is not None and bosluk else None
    v["V-K8h"] = (sutun is not None and sutun >= EN_AZ and en >= 20,
                  "onay kutusu dokunma sutunu en az %d px, kutu en az 20 px (olculen %s / %s)"
                  % (EN_AZ, sutun, en))
    v["V-K8i"] = (all(coz(k, s, "min-height") == "0" for s in (ONAY_INPUT, YONTEM_INPUT)),
                  "44 px alan boyu radyo/onay kutusuna SIZMAZ (kutu bicimi bozulmaz)")
    yazi = [px(coz(k, (s,), "font-size")) for s in FORM]
    v["V-K9a"] = (all(y is not None and y >= 16 for y in yazi),
                  "form alanlari (input + textarea) en az 16 px (olculen %s)" % yazi)
    alan = [px(coz(k, (s,), "min-height")) for s in FORM]
    v["V-K9b"] = (all(y is not None and y >= EN_AZ for y in alan),
                  "form alanlari en az %d px yuksek (olculen %s)" % (EN_AZ, alan))
    return v


# ------------------------------------------------------------------ D3 — urun sayfasi stili
D3_ALAN = (("secim listesi", (".opsiyon-row select",)),
           ("ayarli urun secim listesi", (".opsiyon-row select", ".konf-row select")),
           ("ayarli urun metin alani", (".opsiyon-row input[type=text]", ".konf-row input[type=text]")),
           ("serbest renk", (".renk-ozel",)),
           ("serbest renk (satir ici)", (".renk-ozel", ".opsiyon-row input[type=text]")),
           ("ayarli urun sayi alani", (".konf-sayi",)))
D3_SECICI = {s for _, sec in D3_ALAN for s in sec} | {".adet-btn", ".adet-kutu input", ".renk-btn"}


def urun_css_vakalari(css):
    k = kurallar("<style>%s</style>" % css)
    v = {}
    for kod, ad, sec in (("V-D3a", "urun sayfasi adet −/+", ".adet-btn"),
                         ("V-D3b", "urun sayfasi adet alani", ".adet-kutu input")):
        g, y = px(coz(k, (sec,), "width")), px(coz(k, (sec,), "height"))
        v[kod] = (g is not None and y is not None and g >= EN_AZ and y >= EN_AZ,
                  "%s en az %dx%d (olculen %s x %s)" % (ad, EN_AZ, EN_AZ, g, y))
    y = px(coz(k, (".renk-btn",), "min-height"))
    v["V-D3c"] = (y is not None and y >= EN_AZ, "renk dugmesi en az %d px (olculen %s)" % (EN_AZ, y))
    boy = {ad: px(coz(k, sec, "min-height")) for ad, sec in D3_ALAN}
    v["V-D3d"] = (all(b is not None and b >= EN_AZ for b in boy.values()),
                  "secim ve metin alanlari en az %d px (olculen %s)" % (EN_AZ, boy))
    yazi = {ad: px(coz(k, sec, "font-size")) for ad, sec in D3_ALAN + (("adet", (".adet-kutu input",)),)}
    v["V-D3e"] = (all(b is not None and b >= 16 for b in yazi.values()),
                  "secim ve metin alanlari en az 16 px yazi (olculen %s)" % yazi)
    # Medya bloklari: taban olcuyu ezen boy/yazi kurali YOK (cozucu yalniz tabani okur)
    medya = "".join(re.findall(r"@media[^{}]*\{((?:[^{}]*\{[^{}]*\})*)[^{}]*\}", _YORUM.sub("", css)))
    ezen = sorted({s for s, oz, _ in kurallar("<style>%s</style>" % medya)
                   if s in D3_SECICI and {"width", "height", "min-height", "font-size"} & set(oz)})
    v["V-D3f"] = (not ezen, "dar ekran kurali olculeri ezmez (olculen %s)" % ezen)
    # Sabit px en + yuzdeli tavan sutunu acar: 375 px'te sayfa 428 px'e genisledi (23 Ara tarayici
    # olcumu). En yuzdeli, tavan px olmali.
    en, tavan = coz(k, (".renk-ozel",), "width") or "", px(coz(k, (".renk-ozel",), "max-width"))
    v["V-D3g"] = ("%" in en and tavan is not None and tavan <= 300,
                  "serbest renk kutusu dar ekranda sayfayi genisletmez (olculen en %s, tavan %s)" % (en, tavan))
    return v


# ------------------------------------------------------------------ K6 / K10 — urun sayfasi
KANCA = "/* c1 — HIC SECIM YAPMADAN tikla */"
BELGE_KANCA = "  addEventListener() {}, removeEventListener() {}, readyState: \"complete\""
ADIM = r'''
{
  const h = () => { const d = hataDurumu(); return d.gorunur ? d.metin : null; };
  const boy = kimlik.get("boySec");
  boy.setAttribute("data-ad", "taraf");
  const renkSec_ = (ad) => renkler.querySelectorAll(".renk-btn")
    .find((e) => ad ? e.getAttribute("data-renk") === ad : e.getAttribute("data-renk") !== "Diğer");
  const k10 = {};
  cart.click(); k10.ilk = h();
  renkSec_().click(); k10.renkSonrasi = h();
  boy.value = "Sol"; boy.tetikle("change"); k10.tamam = h();
  k10.sepetSecimle = sepet().length;
  boy.value = ""; boy.tetikle("change"); k10.sessiz = h();
  cart.click(); k10.yalnizBoy = h();
  renkSec_("Diğer").click(); if (ozel) { ozel.value = ""; }
  boy.value = "Sol"; boy.tetikle("change"); k10.serbestBos = h();
  ozel.value = "turuncu"; ozel.tetikle("input"); k10.serbestDolu = h();
  sonuc.k10 = k10;

  const cip = cipler.querySelectorAll(".fil-cip");
  cip.forEach((c, i) => { const b = new El("span"); b.className = "fil-balon";
                          b.offsetHeight = 100 + i * 50; c.appendChild(b); });
  const bas = (el) => { for (const f of (el._dinleyici.click || [])) {
    f.call(el, { type: "click", stopPropagation() {} }); } };
  const yer = () => cipler.style.marginBottom || "";
  const k6 = { bas: yer() };
  bas(cip[0]); k6.ilkAcik = yer();
  bas(cip[1]); k6.ikinciAcik = yer();
  bas(cip[1]); k6.kapandi = yer();
  bas(cip[0]);
  for (const f of belgeTik) { f.call(belge, { type: "click" }); }
  k6.disari = yer();
  sonuc.k6 = k6;
}
process.stdout.write(JSON.stringify(sonuc)); process.exit(0);
'''


def sayfa_olc(kosucu_kaynak, sayfa_metin, gecici, ad):
    kaynak = kosucu_kaynak.replace(KANCA, ADIM + KANCA, 1).replace(
        "const belge = {", "const belgeTik = [];\nconst belge = {", 1).replace(
        BELGE_KANCA, "  addEventListener(t, f) { if (t === \"click\") { belgeTik.push(f); } }, "
                     "removeEventListener() {}, readyState: \"complete\"", 1)
    if ADIM not in kaynak or kaynak.count("belgeTik.push") != 1:
        return None, "kosucu kancasi bulunamadi"
    runner = os.path.join(gecici, ad + ".js")
    sayfa = os.path.join(gecici, ad + ".html")
    with open(runner, "w", encoding="utf-8") as f:
        f.write(kaynak)
    with open(sayfa, "w", encoding="utf-8") as f:
        f.write(sayfa_metin)
    r = subprocess.run(["node", runner, ROOT, sayfa], capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not r.stdout.strip():
        return None, (r.stderr or "")[-500:]
    return json.loads(r.stdout), None


def sayfa_vakalari(veri):
    k, b = veri.get("k10") or {}, veri.get("k6") or {}
    v = {}

    def esit(kod, ad, olculen, beklenen):
        v[kod] = (olculen == beklenen, "%s (olculen %r)" % (ad, olculen))

    esit("V-K10a", "secimsiz dokunus iki eksigi de adiyla yazar", k.get("ilk"),
         "Sepete eklemek için renk ve taraf seçin.")
    esit("V-K10b", "renk secilince uyari yalniz kalan eksigi yazar, KAYBOLMAZ",
         k.get("renkSonrasi"), "Sepete eklemek için taraf seçin.")
    v["V-K10c"] = ("tamam" in k and k["tamam"] is None and k.get("sepetSecimle") == 0,
                   "son eksik secilince uyari kapanir, sepete kendiliginden ekleme YOK (olculen %r, sepet %r)"
                   % (k.get("tamam"), k.get("sepetSecimle")))
    v["V-K10d"] = ("sessiz" in k and k["sessiz"] is None,
                   "dokunus olmadan uyari kendiliginden CIKMAZ (olculen %r)" % k.get("sessiz"))
    esit("V-K10e", "yalniz taraf eksikken dokunus onu yazar", k.get("yalnizBoy"),
         "Sepete eklemek için taraf seçin.")
    esit("V-K10f", "Diğer renk secili, yazi bos: uyari serbest rengi ister", k.get("serbestBos"),
         "Sepete eklemek için istediğiniz rengi yazın.")
    v["V-K10g"] = ("serbestDolu" in k and k["serbestDolu"] is None,
                   "serbest renk yazilinca uyari kapanir (olculen %r)" % k.get("serbestDolu"))
    v["V-K6a"] = (b.get("bas") == "" and b.get("ilkAcik") == "117px",
                  "balon acilinca boyu + 17 px yer acilir (once %r, acik %r)"
                  % (b.get("bas"), b.get("ilkAcik")))
    esit("V-K6b", "baska cipe gecince yer YENI balonun boyuna gore", b.get("ikinciAcik"), "167px")
    v["V-K6c"] = (b.get("kapandi") == "" and b.get("disari") == "",
                  "ikinci dokunus ve disari dokunus yeri geri verir (olculen %r / %r)"
                  % (b.get("kapandi"), b.get("disari")))
    return v


def hover_vakasi(css):
    duz = _YORUM.sub("", css)
    medya = re.findall(r"@media\(hover:hover\) and \(pointer:fine\)\{([^{}]*\{[^{}]*\})\}", duz)
    disi = duz
    for m in medya:
        disi = disi.replace(m, "")
    return (any(".fil-cip:hover .fil-balon" in m for m in medya)
            and ".fil-cip:hover .fil-balon" not in disi and ".fil-cip.acik .fil-balon" in disi,
            "hover balonu yalniz farede acilir; dokunmada .acik yonetir")


# ------------------------------------------------------------------ mutantlar
CSS_MUTANT = (
    ("M1 adet dugmesi 28 px'e doner", "    width:44px;height:44px;border:1px solid var(--gray-line)",
     "    width:28px;height:28px;border:1px solid var(--gray-line)", "V-K8a"),
    ("M2 satir silme x'i kuculur", "font-size:22px;line-height:1;cursor:pointer;padding:0;width:44px;",
     "font-size:22px;line-height:1;cursor:pointer;padding:0;width:24px;", "V-K8b"),
    ("M3 panel kapat x'i kuculur", "padding:0;width:44px;height:44px;flex:none;margin:-10px",
     "padding:0;width:44px;height:26px;flex:none;margin:-10px", "V-K8c"),
    ("M4 odeme hatasi x'i kuculur", "top:0;right:0;width:44px;", "top:0;right:0;width:28px;", "V-K8d"),
    ("M5 Sepeti temizle boyu gider", "width:100%;min-height:44px;margin-top:4px;",
     "width:100%;margin-top:4px;", "V-K8e"),
    ("M6 yontem satiri boyu gider", "margin-bottom:6px;min-height:44px;\n    cursor:pointer;background",
     "margin-bottom:6px;\n    cursor:pointer;background", "V-K8f"),
    ("M7 onay satiri boyu gider", "cursor:pointer;min-height:44px;padding:8px 0;",
     "cursor:pointer;padding:8px 0;", "V-K8g"),
    ("M8 onay kutusu boslugu ezilir (ozgulluk duser)", ".odeme-form .onay-kutu > input{margin:0 11px}",
     ".onay-kutu input{margin:0 11px}", "V-K8h"),
    ("M9 44 px alan boyu kutuya sizar", "width:22px;height:22px;min-height:0;", "width:22px;height:22px;",
     "V-K8i"),
    ("M10 form yazisi 14 px'e doner", "border-radius:8px;font-size:16px;min-height:44px;",
     "border-radius:8px;font-size:14px;min-height:44px;", "V-K9a"),
    ("M11 form alani boyu gider", "font-size:16px;min-height:44px;", "font-size:16px;", "V-K9b"),
    ("KONTROL C1 yalniz yorum degisir", "odakta sayfayi yakinlastirir */", "odakta yakinlastirir */", None),
)
SAYFA_MUTANT = (
    ("M12 uyari eksik varken gizlenir (eski kosul)",
     "if(hataEl && !hataEl.hidden){ var _em = eksikMetni();",
     "if(hataEl && !hataEl.hidden){ var _em = (seciliMalzeme && seciliRenk) ? \"\" : eksikMetni();", "V-K10b"),
    ("M13 uyari hic kapanmaz", "if(!_em){ hataGizle(); }", "if(!_em){ }", "V-K10c"),
    ("M14 uyari tazelenmez", "{ hataEl.textContent = _em; }", "{ }", "V-K10b"),
    ("M15 uyari dokunus olmadan cikar", "if(hataEl && !hataEl.hidden){ var _em = eksikMetni();",
     "if(hataEl){ hataEl.hidden = false; var _em = eksikMetni();", "V-K10d"),
    ("M16 serbest renk eksigi atlanir", "&& renkOzel && !renkOzel.value.trim()) ? \"Sepete",
     "&& renkOzel && false) ? \"Sepete", "V-K10f"),
    ("M17 balona yer acilmaz (renk dugmeleri ortulur)", "(acikBalon.offsetHeight+17)+\"px\"", "\"\"", "V-K6a"),
    ("M18 yer yeni balona gore olculmez", "acikCip.querySelector(\".fil-balon\"):null;",
     "cips[0].querySelector(\".fil-balon\"):null;", "V-K6b"),
    ("M19 yer geri verilmez", "cips[y].parentNode.style.marginBottom=\"\";", "", "V-K6c"),
    ("KONTROL C2 degisken adi degisir", "var _ek = [];", "var _ek = [], _bos = 0;", None),
)

URUN_CSS_MUTANT = (
    ("M21 urun sayfasi −/+ 34x36'ya doner", ".adet-btn{width:44px;height:44px;",
     ".adet-btn{width:34px;height:36px;", "V-D3a"),
    ("M22 adet alani 36 px'e doner", ".adet-kutu input{width:52px;height:44px;",
     ".adet-kutu input{width:52px;height:36px;", "V-D3b"),
    ("M23 renk dugmesi boyu gider", "padding:7px 12px;min-height:44px;cursor:pointer;",
     "padding:7px 12px;cursor:pointer;", "V-D3c"),
    ("M24 serbest renk alani boyu gider", "font-size:16px;min-height:44px;background:#fff;color:var(--navy);margin:6px",
     "font-size:16px;background:#fff;color:var(--navy);margin:6px", "V-D3d"),
    ("M25 adet yazisi 14 px'e doner", "text-align:center;font-size:16px;font-weight:700;",
     "text-align:center;font-size:14px;font-weight:700;", "V-D3e"),
    ("M26 dar ekranda renk dugmesi kuculur", "    .serit-fiyat{font-size:15px}",
     "    .renk-btn{min-height:32px}\n    .serit-fiyat{font-size:15px}", "V-D3f"),
    ("M27 serbest renk kutusu sabit 300 px'e doner", "width:calc(100% - 74px);max-width:300px}",
     "width:300px;max-width:calc(100% - 74px)}", "V-D3g"),
    ("KONTROL C3 renk dugmesi rengi degisir", ".renk-btn:hover{border-color:var(--navy-2)}",
     ".renk-btn:hover{border-color:var(--navy)}", None),
)

HATALAR = []


def main():
    if not shutil.which("node"):
        print("SEPET_DALGA2=OLCULEMEDI sebep=node-yok")
        print("SEPET_DALGA2 VAKA=0/0 MUTANT=0/0 rc=2")
        return 2
    import build
    spec = importlib.util.spec_from_file_location("ssk_d2", os.path.join(TOOLS, "sepet-secim-kapisi.py"))
    ssk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ssk)
    with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
        index = f.read()

    gecici = tempfile.mkdtemp(prefix="sepet-d2-")
    try:
        # Fikstur katalogdan SECILIR (sabit id bayatlamasin): Sol/Sag secenekli, kart-secimli urun.
        aday = [p["id"] for p in ssk._urunler()
                if {b.get("etiket") for b in p.get("boy_secenekleri") or []} == {"Sol", "Sağ"}
                and p.get("kategori") in build.FONKSIYONEL_KATEGORILER]
        sayfalar, hata = ssk.sayfalari_uret(gecici, fiksturler=[{"id": aday[0]}]) if aday \
            else (None, "Sol/Sag secenekli fikstur urunu yok")
        vaka = css_vakalari(index)
        vaka.update(urun_css_vakalari(build.PAGE_CSS))
        vaka["V-K6d"] = hover_vakasi(build.PAGE_CSS)
        sayfa_metin = None
        if sayfalar is None:
            vaka["V-SAYFA"] = (False, "urun sayfasi uretilemedi: %s" % hata)
        else:
            with open(sayfalar[aday[0]], encoding="utf-8") as f:
                sayfa_metin = f.read()
            veri, h = sayfa_olc(ssk.NODE_RUNNER, sayfa_metin, gecici, "canli")
            if veri is None or veri.get("scriptHatalari"):
                vaka["V-SAYFA"] = (False, "sayfa kosucusu dustu: %s" % (h or veri["scriptHatalari"]))
            else:
                vaka.update(sayfa_vakalari(veri))
        for kod in sorted(vaka):
            ok, ad = vaka[kod]
            print("  %s %s %s" % ("✅" if ok else "❌", kod, ad))
            if not ok:
                HATALAR.append("%s %s" % (kod, ad))

        print("\nMUTANTLAR (gecici kopya; canli dosyaya yazilmaz)")
        olen = toplam = 0

        def hukum(ad, beklenen, sonuc):
            nonlocal olen
            dusen = sorted(k for k, (ok, _) in sonuc.items() if not ok)
            tamam = (not dusen) if beklenen is None else beklenen in dusen
            olen += tamam
            print("  %s %s -> dusen %s" % ("ok" if tamam else "❌", ad, dusen))
            if not tamam:
                HATALAR.append("mutant: %s (beklenen %s, dusen %s)" % (ad, beklenen, dusen))

        for ad, eski, yeni, beklenen in CSS_MUTANT:
            toplam += 1
            if index.count(eski) != 1:
                HATALAR.append("mutant capa: %s (%d)" % (ad, index.count(eski)))
                continue
            hukum(ad, beklenen, css_vakalari(index.replace(eski, yeni, 1)))
        for ad, eski, yeni, beklenen in URUN_CSS_MUTANT:
            toplam += 1
            if build.PAGE_CSS.count(eski) != 1:
                HATALAR.append("mutant capa: %s (%d)" % (ad, build.PAGE_CSS.count(eski)))
                continue
            hukum(ad, beklenen, urun_css_vakalari(build.PAGE_CSS.replace(eski, yeni, 1)))
        for i, (ad, eski, yeni, beklenen) in enumerate(SAYFA_MUTANT):
            toplam += 1
            if sayfa_metin is None or sayfa_metin.count(eski) != 1:
                HATALAR.append("mutant capa: %s (%d)" % (ad, (sayfa_metin or "").count(eski)))
                continue
            veri, h = sayfa_olc(ssk.NODE_RUNNER, sayfa_metin.replace(eski, yeni, 1), gecici, "mut%d" % i)
            hukum(ad, beklenen, sayfa_vakalari(veri) if veri and not veri.get("scriptHatalari")
                  else {"KOSUCU": (False, str(h))})
        toplam += 1
        hukum("M20 hover balonu dokunmatikte de acilir", "V-K6d", {"V-K6d": hover_vakasi(
            build.PAGE_CSS.replace("@media(hover:hover) and (pointer:fine){.fil-cip:hover .fil-balon{display:block}}",
                                   ".fil-cip:hover .fil-balon{display:block}"))})
    finally:
        shutil.rmtree(gecici, ignore_errors=True)

    gecen = sum(1 for ok, _ in vaka.values() if ok)
    rc = 0 if not HATALAR and gecen == len(vaka) == 29 and olen == toplam else 1
    for h in HATALAR:
        print("  KIRMIZI: " + h[:300])
    print("SEPET_DALGA2 VAKA=%d/%d MUTANT=%d/%d rc=%d" % (gecen, len(vaka), olen, toplam, rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
