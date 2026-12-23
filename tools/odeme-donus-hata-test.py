#!/usr/bin/env python3
"""ODEME DONUSU HATA KUTUSU — `?siparis=hata` donusunde sepet paneli + "yeniden dene" + WhatsApp.

    python3 tools/odeme-donus-hata-test.py

NEDEN: index.html::odemeDonusuIsle() hata donusunde yalniz alert basiyordu: dugme yok,
baglanti yok, sepet paneli acilmiyor. Musteri uyariyi kapatinca ana sayfada kaliyordu.
Simdi hata kolu sepet panelini acar ve #cartItems'in USTUNE #odemeDonusHata kutusunu koyar.

OLCUM YOLU (emsal: shop/test/olcum-donus-tarayici.mjs sahte-DOM deseni): index.html'in KENDI
fonksiyon govdeleri (odemeDonusuIsle · odemeDonusHata blogu · odemeFormuGoster · closeCart)
capalarla CIKARILIR ve node'da sahte DOM'da kosar. Kopya/yeniden yazim DEGIL. Capa bulunamazsa
KIRMIZI ("atlandi" YOK).

IDDIALAR
  V1 hata kolunda `alert(` YOK (ve history.replaceState satiri AYNEN duruyor)
  V2 kutu basligi + iki eylem metni (+ alt satir) kaynakta BIREBIR var
  V3 WhatsApp href'i WHATSAPP sabitinden kurulur; blokta elle yazilmis numara YOK
  V4 `siparis=ok` kolunun alert metni DEGISMEDI
  V5 `no` innerHTML ile yazilmiyor (statik + calisirken innerHTML hic atanmadi)
  V6 (node) hata donusu simule edilince kutu #cartItems'tan ONCE DOM'da; "yeniden dene" form'u
     acar ve kutuyu kaldirir; sepet bos/odeme kilitliyse dugme gizli; x ve panel kapanisi kutuyu
     kaldirir; WhatsApp satirlari yalniz veri; sepet silinmez
  V7 odemeFormuGoster(true) / closeCart kutuyu kaldirir; renderCartPanel kutuyu tazeler

MUTANT: her biri BELLEKTE uretilir, gecici dizindeki KOPYAYA yazilir (canli dosyaya ASLA),
adli iddiayi dusurmek ZORUNDADIR; kontrol mutanti (davranissiz yorum) YESIL kalmak ZORUNDADIR.

CIKIS: 0 yesil · 1 kirmizi · 2 olculemedi (node yok). Son satir:
  ODEME_DONUS_HATA VAKA=<n>/<n> MUTANT=<olen>/<toplam> rc=<0|1>
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
INDEX = os.path.join(ROOT, "index.html")

BAS = "/* ===== ÖDEME DÖNÜŞ HATA KUTUSU ===== BEGIN odemeDonusHata"
SON = "END odemeDonusHata ===== */"

OK_ALERT_PARCALARI = [
    'alert("Ödemeniz alındı ✅\\nSipariş no: " + no + dokum +',
    '"\\n\\nÜretim başlıyor. Kargoya verildiğinde takip numarasını e-posta adresinize göndereceğiz.");',
]

# --------------------------------------------------------------------------------------
# NODE KOSUCUSU — index.html'den (env PRUVO_INDEX) govdeleri cikarir, sahte DOM'da kosar.
# Cikti: her satir "V<n>|OK|ad" ya da "V<n>|FAIL|ad|detay".
# --------------------------------------------------------------------------------------
KOSUCU = r'''
const fs = require("node:fs");
const ham = fs.readFileSync(process.env.PRUVO_INDEX, "utf8");
const sonuc = [];
function ol(kod, ad, kosul, detay) {
  sonuc.push(kod + "|" + (kosul ? "OK" : "FAIL") + "|" + ad + (kosul ? "" : "|" + (detay || "")));
}
function fonksiyon(ad) {
  const b = ham.indexOf("function " + ad + "(");
  if (b < 0) throw new Error("CAPA YOK: " + ad);
  const s = ham.indexOf("\n  }\n", b);
  if (s < 0) throw new Error("FONKSIYON SONU YOK: " + ad);
  return ham.slice(b, s + 5);
}
function blok() {
  const b = ham.indexOf("/* ===== \u00d6DEME D\u00d6N\u00dc\u015e HATA KUTUSU ===== BEGIN odemeDonusHata");
  const sonCapa = "END odemeDonusHata ===== */";
  const s = ham.indexOf(sonCapa);
  if (b < 0 || s < 0) throw new Error("BLOK CAPASI YOK");
  return ham.slice(b, s + sonCapa.length);
}
const WA_SABITI = (/var WHATSAPP = "(\d+)"/.exec(ham) || [])[1];

class El {
  constructor(tag, kok) { this.tag = tag; this.id = ""; this.className = ""; this.children = [];
    this.parentNode = null; this.style = {}; this._text = ""; this.attrs = {}; this.kok = kok;
    this.disabled = false; this.href = ""; this.onclick = null; this.target = ""; this.rel = ""; this.type = ""; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(""); }
  set innerHTML(v) { this.kok.innerHtmlAtamasi.push(this.id + ":" + String(v).slice(0, 40)); this._text = ""; this.children = []; }
  get innerHTML() { return ""; }
  setAttribute(k, v) { this.attrs[k] = v; }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  insertBefore(c, ref) { c.parentNode = this; const i = this.children.indexOf(ref);
    if (i < 0) this.children.push(c); else this.children.splice(i, 0, c); return c; }
  removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); c.parentNode = null; return c; }
  get classList() { const o = this; return { add(c) { o.className += " " + c; }, remove(c) { o.className = o.className.split(" ").filter((x) => x !== c).join(" "); } }; }
  bul(id) { if (this.id === id) return this; for (const c of this.children) { const r = c.bul(id); if (r) return r; } return null; }
  tikla() { if (typeof this.onclick === "function") this.onclick(); }
}

/** Taze sahte sayfa: sepet paneli + #cartItems + odeme formu elemanlari. */
function sayfaKur(sepet, odenebilir) {
  const kok = { innerHtmlAtamasi: [] };
  const root = new El("body", kok);
  const mk = (id, tag) => { const e = new El(tag || "div", kok); e.id = id; return e; };
  const panel = mk("cartPanel", "aside");
  const items = mk("cartItems");
  const foot = new El("div", kok); foot.className = "cart-panel-foot";
  const pay = mk("cartPay", "button"); pay.disabled = !odenebilir;
  foot.appendChild(pay);
  const odemeForm = mk("odemeForm", "form"); odemeForm.style.display = "none";
  const havale = mk("havaleEkran"); const odemeHata = mk("odemeHata");
  panel.appendChild(items); panel.appendChild(foot);
  const overlay = mk("cartOverlay"); overlay.className = "cart-overlay open"; panel.className = "cart-panel open";
  [panel, overlay, odemeForm, havale, odemeHata].forEach((e) => root.appendChild(e));
  const ortam = { root, panel, items, foot, pay, odemeForm, kok, cagrilar: [], sepet: sepet.slice(), acik: false,
    document: {
      getElementById: (id) => root.bul(id),
      createElement: (t) => new El(t, kok),
      querySelector: (s) => (s === ".cart-panel-foot" ? foot : null),
    } };
  return ortam;
}

function odemeDonusKos(sorgu, sepet, odenebilir, noSessionStorage) {
  const o = sayfaKur(sepet, odenebilir);
  const govdeIsle = fonksiyon("odemeDonusuIsle");
  const govdeFormu = fonksiyon("odemeFormuGoster");
  const govdeKapat = fonksiyon("closeCart");
  const fab = new Function("o", `
    const document = o.document; const WHATSAPP = ${JSON.stringify(WA_SABITI)};
    const location = { search: o.sorgu, pathname: "/" };
    const history = { replaceState(){ o.cagrilar.push("replaceState"); } };
    const window = {}; const alert = function(m){ o.cagrilar.push("alert:" + m); };
    const sessionStorage = { getItem(){ return null; }, removeItem(){} };
    const PRUVO_SECENEK = { sepetYukle(){ return o.sepet; }, kurusMetni(k){ return String(k); }, KDV_YUZDE: 20 };
    const pruvoFeedId = (x) => x; const SHOP_UC = "/api/shop"; const fetch = () => Promise.reject(new Error("ag yok"));
    const saveCart = function(){}; const updateCartFab = function(){};
    let cart = o.sepet;
    function cartLines(){ return cart.map(function(satir){ return satir.kayip ? {satir:satir, urun:null, kayip:true} : {satir:satir, urun:{id:satir.id, baslik:satir.baslik}}; }); }
    function waKodla(s){ return encodeURIComponent(s); }
    function waRefliMetin(s){ return s; }
    function turnstileYukle(){ o.cagrilar.push("turnstile"); }
    function odemeYontemTazele(){ o.cagrilar.push("yontemTazele"); }
    function odemeOzetTazele(){ o.cagrilar.push("ozetTazele"); }
    function odemeFormuAcildiOlayi(){ o.cagrilar.push("formAcildiOlayi"); }
    function openCart(){ o.cagrilar.push("openCart"); o.acik = true; o.pay.disabled = !o.odenebilir; }
    ${govdeIsle}
    ${blok()}
    ${govdeFormu}
    ${govdeKapat}
    return { odemeDonusuIsle, odemeFormuGoster, closeCart, tazele: odemeDonusHataTazele };
  `);
  o.sorgu = sorgu; o.odenebilir = odenebilir;
  const f = fab(o);
  f.odemeDonusuIsle();
  return { o, f };
}
const bekle = () => new Promise((r) => setTimeout(r, 5));
const SEPET = [{ id: "a", baslik: "Urun A" }, { id: "b", baslik: "Urun B" }];

(async () => {
  try {
    // V6a hata donusu: kutu cizilir
    let { o, f } = odemeDonusKos("?siparis=hata&no=PR-1", SEPET, true);
    await bekle();
    const kutu = o.panel.bul("odemeDonusHata");
    ol("V6a", "hata donusunde kutu DOM'da", !!kutu, "kutu yok");
    ol("V6b", "kutu #cartItems'tan ONCE (cartPanel icinde)",
      !!kutu && o.panel.children.indexOf(kutu) >= 0 && o.panel.children.indexOf(kutu) < o.panel.children.indexOf(o.items),
      "sira=" + JSON.stringify(o.panel.children.map((c) => c.id || c.className)));
    ol("V6c", "panel acildi (openCart cagrildi)", o.cagrilar.includes("openCart"), JSON.stringify(o.cagrilar));
    ol("V6d", "alert KULLANILMADI", !o.cagrilar.some((c) => c.startsWith("alert:")), JSON.stringify(o.cagrilar));
    ol("V6e", "sepet silinmedi", o.sepet.length === 2, "sepet=" + o.sepet.length);
    const metin = kutu ? kutu.textContent : "";
    ol("V6f", "kutu metinleri", metin.includes("Ödeme tamamlanmadı") && metin.includes("Ödemeyi yeniden dene") &&
      metin.includes("WhatsApp'tan yaz") && metin.includes("Sipariş no: PR-1"), metin);
    const wa = o.root.bul("odemeDonusWa");
    const beklenen = "https://wa.me/" + WA_SABITI + "?text=" +
      encodeURIComponent(["Ödeme tamamlanmadı", "Sipariş no: PR-1", "Urun A", "Urun B"].join("\n"));
    ol("V3r", "WhatsApp href WHATSAPP sabitinden + yalniz veri satirlari", !!wa && wa.href === beklenen, wa && wa.href);
    ol("V3s", "WhatsApp baglantisi target=_blank rel=noopener", !!wa && wa.target === "_blank" && wa.rel === "noopener",
      wa && (wa.target + "/" + wa.rel));
    const yeniden = o.root.bul("odemeDonusYeniden");
    ol("V6g", "odeme acik iken 'yeniden dene' gorunur", !!yeniden && yeniden.style.display === "block", yeniden && yeniden.style.display);
    ol("V6h", "history.replaceState cagrildi", o.cagrilar.includes("replaceState"), JSON.stringify(o.cagrilar));
    if (yeniden) yeniden.tikla();
    ol("V6i", "yeniden dene -> odeme formu GORUNUR", o.odemeForm.style.display === "block", o.odemeForm.style.display);
    ol("V6j", "odeme formu acilinca kutu KALKTI", !o.panel.bul("odemeDonusHata"), "kutu duruyor");
    ol("V5r", "calisirken innerHTML hic atanmadi", o.kok.innerHtmlAtamasi.length === 0, JSON.stringify(o.kok.innerHtmlAtamasi));

    // V6k odeme kilitli -> dugme gizli
    ({ o, f } = odemeDonusKos("?siparis=hata", SEPET, false));
    await bekle();
    const y2 = o.root.bul("odemeDonusYeniden");
    ol("V6k", "odeme kilitliyse 'yeniden dene' GIZLI", !!y2 && y2.style.display === "none", y2 && y2.style.display);
    // bos sepet
    ({ o, f } = odemeDonusKos("?siparis=hata", [], false));
    await bekle();
    const y3 = o.root.bul("odemeDonusYeniden");
    ol("V6l", "sepet bossa 'yeniden dene' GIZLI", !!y3 && y3.style.display === "none", y3 && y3.style.display);
    const wa3 = o.root.bul("odemeDonusWa");
    ol("V6m", "no yoksa 'Sipariş no' satiri YOK",
      !!wa3 && decodeURIComponent(wa3.href.split("?text=")[1]) === "Ödeme tamamlanmadı", wa3 && wa3.href);
    // kilit acilinca (katalog yuklenince) dugme belirir
    ({ o, f } = odemeDonusKos("?siparis=hata", SEPET, false));
    await bekle();
    o.pay.disabled = false; f.tazele();
    const y4 = o.root.bul("odemeDonusYeniden");
    ol("V6n", "kilit acilinca (renderCartPanel -> tazele) dugme belirir", !!y4 && y4.style.display === "block", y4 && y4.style.display);

    // x ve panel kapanisi
    ({ o, f } = odemeDonusKos("?siparis=hata&no=X", SEPET, true));
    await bekle();
    o.root.bul("odemeDonusKapat") && o.root.bul("odemeDonusKapat").tikla();
    ol("V6o", "x dugmesi kutuyu kaldirir", !o.panel.bul("odemeDonusHata"), "kutu duruyor");
    ({ o, f } = odemeDonusKos("?siparis=hata&no=X", SEPET, true));
    await bekle();
    f.closeCart();
    ol("V6p", "panel kapanisi (closeCart) kutuyu kaldirir", !o.panel.bul("odemeDonusHata"), "kutu duruyor");

    // V5: saldirgan no
    ({ o, f } = odemeDonusKos("?siparis=hata&no=" + encodeURIComponent("<img src=x onerror=alert(1)>"), SEPET, true));
    await bekle();
    const nokutu = o.root.bul("odemeDonusNo");
    ol("V5s", "no DOM'a textContent ile (etiket olarak yorumlanmaz)",
      !!nokutu && nokutu.children.length === 0 && nokutu.textContent.includes("<img") && o.kok.innerHtmlAtamasi.length === 0,
      JSON.stringify(o.kok.innerHtmlAtamasi));

    // V4 ok kolu hala alert basar ve kutu YOK
    ({ o, f } = odemeDonusKos("?siparis=ok&no=PR-9&t=1000&kdv=100", SEPET, true));
    await bekle();
    ol("V4r", "ok kolu: alert basildi, hata kutusu YOK",
      o.cagrilar.some((c) => c.startsWith("alert:Ödemeniz alındı")) && !o.panel.bul("odemeDonusHata"), JSON.stringify(o.cagrilar));
  } catch (e) {
    ol("VX", "kosucu patlamadi", false, String(e && e.message || e));
  }
  process.stdout.write(sonuc.join("\n") + "\n");
})();
'''


def kaynak_sonucu(kaynak_yolu):
    """Node kosucusunu verilen index.html kopyasi uzerinde kostur -> {kod: (ok, ad, detay)} · rc."""
    gecici = tempfile.mkdtemp(prefix="odeme-donus-kosucu-")
    try:
        betik = os.path.join(gecici, "kosucu.cjs")
        with open(betik, "w", encoding="utf-8") as f:
            f.write(KOSUCU)
        env = dict(os.environ, PRUVO_INDEX=kaynak_yolu)
        r = subprocess.run(["node", betik], capture_output=True, text=True, timeout=60, env=env)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
    sonuc = {}
    for satir in r.stdout.splitlines():
        p = satir.split("|")
        if len(p) >= 3:
            sonuc[p[0]] = (p[1] == "OK", p[2], p[3] if len(p) > 3 else "")
    return sonuc, r.returncode, r.stderr


def statik_sonuc(ham):
    """V1/V2/V3/V4/V5/V7 — kaynak metni iddialari. {kod: (ok, ad, detay)}"""
    s = {}
    b = ham.find("function odemeDonusuIsle(){")
    e = ham.find("\n  }\n", b) if b >= 0 else -1
    govde = ham[b:e + 5] if b >= 0 and e >= 0 else ""
    hata_kolu = govde.rsplit("    }else{\n", 1)[-1] if govde else ""
    s["V1a"] = (bool(govde) and "alert(" not in hata_kolu and "odemeDonusHataGoster" in hata_kolu,
                "hata kolunda alert( YOK, kutu cagrilir", hata_kolu[:120])
    s["V1b"] = (bool(govde) and 'history.replaceState(null, "", location.pathname);' in govde,
                "history.replaceState satiri AYNEN duruyor", "")
    bi, si = ham.find(BAS), ham.find(SON)
    blok = ham[bi:si] if bi >= 0 and si > bi else ""
    s["V0"] = (bool(blok), "odemeDonusHata blok capalari bulundu", "capa yok")
    gerekli = ['"Ödeme tamamlanmadı"', '"Ödemeyi yeniden dene"', "WhatsApp'tan yaz",
               "Sepetiniz duruyor. Kartla yeniden deneyebilir, Havale / EFT seçebilir ya da WhatsApp'tan yazabilirsiniz.",
               'id="odemeDonusHata"' if False else 'kutu.id = "odemeDonusHata"']
    eksik = [g for g in gerekli if g not in blok]
    s["V2"] = (not eksik, "kutu basligi + alt satir + iki eylem metni kaynakta VAR", "eksik: %r" % eksik)
    s["V3a"] = (bool(blok) and '"https://wa.me/" + WHATSAPP + "?text=" + waKodla(waRefliMetin(' in blok,
                "WhatsApp href'i WHATSAPP sabitinden + waKodla(waRefliMetin()) ile kurulur", "")
    elle = re.findall(r"wa\.me/\s*[\"']?\d|\b\d{10,13}\b", blok)
    s["V3b"] = (bool(blok) and not elle, "blokta elle yazilmis telefon numarasi YOK", repr(elle))
    s["V4a"] = (all(p in govde for p in OK_ALERT_PARCALARI), "siparis=ok alert metni DEGISMEDI", "")
    s["V5a"] = (bool(blok) and "innerHTML" not in blok and "outerHTML" not in blok and "insertAdjacentHTML" not in blok,
                "blokta innerHTML/outerHTML/insertAdjacentHTML YOK", "")
    s["V5b"] = (bool(hata_kolu) and "innerHTML" not in hata_kolu, "hata kolunda innerHTML YOK", "")

    def fn(ad):
        i = ham.find("function %s(" % ad)
        j = ham.find("\n  }\n", i) if i >= 0 else -1
        return ham[i:j + 5] if i >= 0 and j >= 0 else ""

    s["V7a"] = ("odemeDonusHataKaldir();" in fn("odemeFormuGoster") and "odemeDonusHataKaldir();" in fn("closeCart"),
                "odemeFormuGoster(true) ve closeCart kutuyu kaldirir", "")
    s["V7b"] = ("odemeDonusHataTazele();" in fn("renderCartPanel"), "renderCartPanel kutuyu tazeler", "")
    s["V7c"] = (re.search(r"if\(ac\)\{[^}]*odemeDonusHataKaldir\(\);", fn("odemeFormuGoster")) is not None,
                "kutu YALNIZ form ACILIRKEN (ac=true) kalkar", "")
    return s


# --------------------------------------------------------------------------------------
# MUTANTLAR — (ad, eski, yeni, dusmesi_gereken_iddia_oneki)
# --------------------------------------------------------------------------------------
MUTANTLAR = [
    ("M1 kutu cizimi kalkar (panele eklenmez)",
     'panel.insertBefore(kutu, document.getElementById("cartItems"));', "",
     ["V6a", "V6b"]),
    ("M2 wa href sabit numaraya doner",
     '"https://wa.me/" + WHATSAPP + "?text=" + waKodla(waRefliMetin(satirlar.join("\\n")))',
     '"https://wa.me/905000000000?text=" + waKodla(waRefliMetin(satirlar.join("\\n")))',
     ["V3a", "V3b", "V3r"]),
    ("M3 ok kolu bozulur",
     'alert("Ödemeniz alındı ✅\\nSipariş no: "', 'alert("Ödeme alındı\\nSipariş no: "',
     ["V4a", "V4r"]),
    ("M4 no innerHTML'e doner",
     'noSatir.textContent = "Sipariş no: " + odemeDonusHataNo;',
     'noSatir.innerHTML = "Sipariş no: " + odemeDonusHataNo;',
     ["V5a", "V5r", "V5s"]),
    ("M5 hata kolu alert'e doner",
     "setTimeout(function(){ try{ odemeDonusHataGoster(no); }catch(e){} }, 0);",
     'alert("Ödeme tamamlanmadı.");',
     ["V1a", "V6a"]),
    ("M6 yeniden dene formu acmaz",
     "yeniden.onclick = function(){ odemeFormuGoster(true); };", "yeniden.onclick = function(){};",
     ["V6i"]),
    ("M7 odeme kilidi yok sayilir (dugme hep gorunur)",
     'dugme.style.display = (pay && !pay.disabled) ? "block" : "none";', 'dugme.style.display = "block";',
     ["V6k", "V6l"]),
    ("M8 form acilinca kutu kalkmaz",
     "if(ac){ turnstileYukle(); odemeDonusHataKaldir(); odemeFormuAcildiOlayi(); }", "if(ac){ turnstileYukle(); odemeFormuAcildiOlayi(); }",
     ["V6j", "V7a", "V7c"]),
]
KONTROL_MUTANTI = ("K0 davranissiz yorum", "var odemeDonusHataNo = \"\";", "var odemeDonusHataNo = \"\"; /* yorum */")


def tum_sonuclar(kaynak_yolu, ham):
    s = statik_sonuc(ham)
    kos, rc, hata = kaynak_sonucu(kaynak_yolu)
    return {**s, **kos}, rc, hata


def main():
    if not shutil.which("node"):
        print("ODEME_DONUS_HATA=OLCULEMEDI sebep=node-yok")
        return 2
    with open(INDEX, encoding="utf-8") as f:
        ham = f.read()

    print("ODEME DONUSU HATA KUTUSU — canli index.html")
    sonuc, rc, hata = tum_sonuclar(INDEX, ham)
    n = len(sonuc)
    gecen = 0
    kirmizi = []
    for kod in sorted(sonuc):
        ok, ad, detay = sonuc[kod]
        print(("  ✅ " if ok else "  ❌ ") + kod + " " + ad + ("" if ok else " — " + detay))
        if ok:
            gecen += 1
        else:
            kirmizi.append(kod)
    if rc != 0 or "VX" in sonuc:
        kirmizi.append("kosucu rc=%s %s" % (rc, hata[-300:]))
    if n < 25:
        kirmizi.append("vaka sayisi beklenenden az (%d)" % n)

    print("\nMUTANTLAR (gecici KOPYA; canli dosyaya yazilmaz)")
    gecici = tempfile.mkdtemp(prefix="odeme-donus-mutant-")
    olen, toplam = 0, 0
    try:
        # kontrol mutanti YESIL kalmali
        ad, eski, yeni = KONTROL_MUTANTI
        toplam_kontrol_ok = False
        if ham.count(eski) == 1:
            yol = os.path.join(gecici, "k0.html")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(ham.replace(eski, yeni))
            ks, krc, _ = tum_sonuclar(yol, ham.replace(eski, yeni))
            toplam_kontrol_ok = krc == 0 and all(v[0] for v in ks.values())
        print(("  ✅ " if toplam_kontrol_ok else "  ❌ ") + ad + " YESIL kaldi (kosucu mutasyonu ayirt edebiliyor)")
        if not toplam_kontrol_ok:
            kirmizi.append("kontrol mutanti yesil kalmadi")
        for ad, eski, yeni, beklenen in MUTANTLAR:
            toplam += 1
            if ham.count(eski) != 1:
                print("  ❌ %s — capa TEKIL degil (%d)" % (ad, ham.count(eski)))
                kirmizi.append("mutant capasi: " + ad)
                continue
            mham = ham.replace(eski, yeni)
            yol = os.path.join(gecici, "m%d.html" % toplam)
            with open(yol, "w", encoding="utf-8") as f:
                f.write(mham)
            ms, mrc, _ = tum_sonuclar(yol, mham)
            dusen = sorted(k for k, v in ms.items() if not v[0])
            ok = set(beklenen) <= set(dusen)   # ADLI iddialarin HEPSI dusmek zorunda
            print(("  ✅ " if ok else "  ❌ ") + "%s -> dusen: %s (beklenen: %s)" % (ad, ",".join(dusen), ",".join(beklenen)))
            if ok:
                olen += 1
            else:
                kirmizi.append("mutant YASADI: " + ad)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
    with open(INDEX, encoding="utf-8") as f:
        if f.read() != ham:
            kirmizi.append("canli index.html DEGISTI")

    rc_son = 1 if kirmizi else 0
    if kirmizi:
        print("\nKIRMIZI: " + " | ".join(kirmizi))
    print("ODEME_DONUS_HATA VAKA=%d/%d MUTANT=%d/%d rc=%d" % (gecen, n, olen, toplam, rc_son))
    return rc_son


if __name__ == "__main__":
    sys.exit(main())
