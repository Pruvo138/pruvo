#!/usr/bin/env python3
"""SEPET DALGA 1 — mobil sepet onarimi (ArTisT 22 Ara denetimi, BaBa hukmu) kabul testi.

    python3 tools/sepet-dalga1-test.py

MADDELER (ArTisT kusur numarasi):
  K4 SEPET ACILISI  katalog verisi gelmeden sepet "Urun bilgisi yuklenemedi / Odeme kapali /
                    0,00 TL" CIZMEZ: iskelet + "Sepet yukleniyor…". Yukleme BITINCE hala kayipsa
                    (eksik id ya da ag hatasi) bugunku hata metni AYNEN cikar.
  K7 SEPETTE ✓      urun sayfasinda ikinci dokunus urunu CIKARMAZ, sepeti acar (/?sepet=1);
                    dugme metni "Sepette ✓ — Sepete git".
  K1 FORM OZETI     odeme formu acikken kalem sayisi + Ara toplam + Gonderim + Toplam; son dugme
                    "<yontem> — <toplam>" (odemeButonMetni tek kaynak); tutar sepet toplamiyla AYNI.
  K3 GRI DUGME      onay isaretsiz / guvenlik dogrulamasi bekleniyor -> tek satir neden; engel
                    kalkinca bos.
  K5 SEPET ALTI     WhatsApp (WHATSAPP sabiti, yalniz urun basliklari) + sitede ZATEN yazan
                    teslim cumlesi (secenekler.js BEYAN) + /teslimat-iade/ baglantisi.
  K2 ALT CUBUK      urun sayfasi alt serit fiyati kesilmez (ellipsis/nowrap yok).
  OLAY              odeme formu ACILDIGINDA GA4 `odeme_formu_acildi` sepet oturumu basina 1 kez;
                    begin_checkout kaynakta AYNI yerde 1 adet.

OLCUM YOLU: index.html'in KENDI inline scripti + secenekler.js node:vm'de sahte DOM'da kosar
(emsal shop/test/sepet-panel.js); K7 icin tools/sepet-secim-kapisi.py'nin urun-sayfasi
kosucusu (GERCEK build.render_product ciktisi) kullanilir. Kopya/yeniden yazim YOK.
MUTANT: her biri BELLEKTE uretilir, gecici dizindeki KOPYAYA yazilir (canli dosyaya ASLA);
adli iddiayi dusurmek ZORUNDADIR; kontrol mutanti YESIL kalmak ZORUNDADIR.

CIKIS: 0 yesil · 1 kirmizi · 2 olculemedi (node yok). Son satir:
  SEPET_DALGA1 VAKA=<n>/<n> MUTANT=<olen>/<toplam> rc=<0|1>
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

INDEX = os.path.join(ROOT, "index.html")
SECENEK = os.path.join(ROOT, "secenekler.js")

# --------------------------------------------------------------------------------------
# NODE KOSUCUSU — index.html (env PRUVO_INDEX) + secenekler.js'i sahte DOM'da kosar.
# Cikti: "<kod>|OK|ad" / "<kod>|FAIL|ad|detay"
# --------------------------------------------------------------------------------------
KOSUCU = r'''
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const INDEX = fs.readFileSync(process.env.PRUVO_INDEX, "utf8");
const SECENEK_SRC = fs.readFileSync(process.env.PRUVO_SECENEK, "utf8");
const { inlineScriptBul } = require(path.join(process.env.PRUVO_KOK, "tools", "html-blok-ayikla.js"));
const SCRIPT = inlineScriptBul(INDEX, "cartLines");
if (!SCRIPT) { throw new Error("index.html inline sepet scripti bulunamadi"); }
const sonuc = [];
function ol(kod, ad, kosul, detay) {
  sonuc.push(kod + "|" + (kosul ? "OK" : "FAIL") + "|" + ad + (kosul ? "" : "|" + (detay || "")));
}
const bekle = (ms) => new Promise((r) => setTimeout(r, ms));

function eleman(tag) {
  const el = {
    tagName: String(tag || "div").toUpperCase(), children: [], parentNode: null,
    style: {}, dataset: {}, attrs: {}, className: "", textContent: "",
    disabled: false, checked: false, value: "", href: "", onclick: null, onerror: null,
  };
  let html = "";
  Object.defineProperty(el, "innerHTML", { get() { return html; },
    set(v) { html = String(v); el.children.length = 0; } });
  el.classList = {
    add(c) { if (!this.contains(c)) { el.className = (el.className + " " + c).trim(); } },
    remove(c) { el.className = el.className.split(/\s+/).filter((x) => x !== c).join(" "); },
    contains(c) { return el.className.split(/\s+/).indexOf(c) !== -1; },
    toggle(c) { this.contains(c) ? this.remove(c) : this.add(c); },
  };
  el.appendChild = (c) => { el.children.push(c); c.parentNode = el; return c; };
  el.insertBefore = (c) => { el.children.unshift(c); c.parentNode = el; return c; };
  el.removeChild = (c) => { el.children = el.children.filter((x) => x !== c); };
  el.setAttribute = (k, v) => { el.attrs[k] = String(v); };
  el.removeAttribute = (k) => { delete el.attrs[k]; };
  el.getAttribute = (k) => (k in el.attrs ? el.attrs[k] : null);
  el._d = {};
  el.addEventListener = (t, fn) => { el._d[t] = fn; };
  el.tetikle = (t) => { const fn = el._d[t]; if (fn) { return fn({ preventDefault() {} }); } };
  el.focus = () => {}; el.scrollIntoView = () => {};
  el.querySelector = () => null; el.querySelectorAll = () => [];
  return el;
}
function metin(el) {
  let s = (el.textContent || "") + " " + (el.innerHTML || "");
  for (const c of el.children) { s += " " + metin(c); }
  return s;
}
function tumu(el, f, acc) {
  acc = acc || [];
  if (f(el)) { acc.push(el); }
  for (const c of el.children) { tumu(c, f, acc); }
  return acc;
}

/* ayar: sepet · katalog · ozetBekle(true => ozet.json elle serbest birakilir) · idsBekle ·
   ozetReddet · yontem ("kart"|"havale") · turnstile(true => sahte widget) */
async function sayfaKur(ayar) {
  const kimlikler = new Map();
  const seciciler = new Map();
  const izler = { ga4: [], fetch: [] };
  const belge = {
    addEventListener() {}, removeEventListener() {},
    getElementById(id) {
      if (!kimlikler.has(id)) { const e = eleman("div"); e.id = id; kimlikler.set(id, e); }
      return kimlikler.get(id);
    },
    createElement: (t) => eleman(t),
    querySelector(sel) {
      if (sel === '#odemeYontem input[name="oYontem"]:checked') {
        return ayar.yontem ? { value: ayar.yontem } : null;
      }
      if (!seciciler.has(sel)) { seciciler.set(sel, eleman("div")); }
      return seciciler.get(sel);
    },
    body: eleman("body"), execCommand: () => true, cookie: "",
  };
  const depo = { pruvo_sepet: JSON.stringify(ayar.sepet || []) };
  const serbest = {};
  const kart = (p) => ({ id: p.id, baslik: p.baslik, kategori: p.kategori || "Otomobil", marka: [],
                         fiyat: p.fiyat || "", gorsel: null, parametrik: false, aciklama: "" });
  const cevap = (govde, ok) => Promise.resolve({ ok: ok !== false, status: 200,
    json: () => Promise.resolve(JSON.parse(JSON.stringify(govde))) });
  const katalog = ayar.katalog || [];
  const ctx = {
    document: belge,
    location: { hash: "", search: "?sepet=1", pathname: "/", href: "", replace() {} },
    history: { replaceState() {} },
    localStorage: { getItem: (k) => (k in depo ? depo[k] : null),
                    setItem: (k, v) => { depo[k] = String(v); }, removeItem: (k) => { delete depo[k]; } },
    sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    fetch(url, opts) {
      const u = String(url);
      izler.fetch.push(u);
      if (u.indexOf("/baslat") !== -1) { return cevap({ hata: "test-baslat" }, false); }
      if (u.indexOf("ids=") !== -1) {
        if (ayar.idsBekle) { return new Promise((r) => { serbest.ids = () => r({ ok: true, status: 200,
          json: () => Promise.resolve({ urunler: (ayar.tazeKatalog || []).map(kart) }) }); }); }
        return cevap({ urunler: (ayar.tazeKatalog || []).map(kart) });
      }
      if (u.indexOf("ozet.json") !== -1) {
        if (ayar.ozetReddet) { return Promise.reject(new TypeError("Failed to fetch")); }
        const g = { surum: 1, toplam: katalog.length, kategoriler: {}, markalar: {},
                    parametrik: [], yeni: katalog.map(kart) };
        if (ayar.ozetBekle) { return new Promise((r) => { serbest.ozet = () => r({ ok: true, status: 200,
          json: () => Promise.resolve(JSON.parse(JSON.stringify(g))) }); }); }
        return cevap(g);
      }
      if (u.indexOf("/katalog") !== -1 || u.indexOf("/ara") !== -1) {
        if (ayar.ozetReddet) { return Promise.reject(new TypeError("Failed to fetch")); }
        return cevap({ urunler: katalog.map(kart), toplam: katalog.length });
      }
      if (u.indexOf("urunler.json") !== -1) { return cevap(katalog); }
      return cevap({});
    },
    console: { log() {}, error() {} }, alert() {}, navigator: {}, URLSearchParams,
    setTimeout, clearTimeout, addEventListener() {}, removeEventListener() {},
    scrollTo() {}, scrollY: 0, innerHeight: 720,
  };
  ctx.window = ctx;
  ctx.pruvoGA4Track = function (ad, veri) { izler.ga4.push([ad, veri]); };
  ctx.pruvoMetaTrack = function () {};
  if (ayar.turnstile) {
    izler.turnstile = { opts: null, token: "" };
    ctx.turnstile = { render(kutu, opts) { izler.turnstile.opts = opts; return 7; },
                      getResponse() { return izler.turnstile.token; }, reset() {} };
  }
  vm.createContext(ctx);
  vm.runInContext(SECENEK_SRC, ctx, { filename: "secenekler.js" });
  vm.runInContext(SCRIPT, ctx, { filename: "index-inline.js" });
  await bekle(30);
  return { el: (id) => belge.getElementById(id), kimlikler, belge, ctx, depo, izler, serbest,
           bekleKisa: () => bekle(40) };
}

const URUN = { id: "u1", baslik: "Test Urun Bir", kategori: "Otomobil", fiyat: "200 TL" };
const URUN2 = { id: "u2", baslik: "Test Urun Iki", kategori: "Marin", fiyat: "150 TL" };
const SATIR = { id: "u1", malzeme: "PLA", renk: "Siyah", adet: 1 };
const SATIR2 = { id: "u2", malzeme: "PLA", renk: "Siyah", adet: 2 };

function panel(s) {
  const pay = s.el("cartPay");
  return {
    payMetin: pay.textContent, payPasif: !!pay.disabled,
    toplamSatiri: s.el("cartTotalRow").style.display,
    satirlar: s.el("cartItems").children,
    hepsi: metin(s.el("cartItems")) + " " + pay.textContent,
    iskeletSayisi: s.el("cartItems").children.filter((c) => /\biskelet\b/.test(c.className)).length,
  };
}

(async () => {
  /* ===== K4: katalog GELMEDEN — hata/0,00 TL/Odeme kapali YOK, iskelet var ===== */
  {
    const s = await sayfaKur({ sepet: [SATIR], katalog: [URUN], ozetBekle: true });
    const p = panel(s);
    ol("V-K4a", "katalog gelmeden satirda 'Urun bilgisi yuklenemedi' CIZILMEZ, iskelet var",
       p.hepsi.indexOf("Ürün bilgisi yüklenemedi") === -1 && p.iskeletSayisi === 1, p.hepsi);
    ol("V-K4b", "katalog gelmeden dugme 'Sepet yükleniyor…' + pasif; 'Ödeme kapalı' YOK",
       p.payMetin === "Sepet yükleniyor…" && p.payPasif && p.hepsi.indexOf("Ödeme kapalı") === -1, p.payMetin);
    ol("V-K4c", "katalog gelmeden toplam satiri GIZLI (0,00 TL gorunmez)",
       p.toplamSatiri === "none", String(p.toplamSatiri));
    serbest = s.serbest; serbest.ozet();
    await s.bekleKisa(); await s.bekleKisa();
    const q = panel(s);
    ol("V-K4d", "katalog gelince gercek satir + normal dugme + toplam gorunur",
       q.hepsi.indexOf("Test Urun Bir") !== -1 && q.payMetin === "Havale/EFT veya Kartla Güvenli Öde" &&
       !q.payPasif && q.toplamSatiri === "flex" && q.iskeletSayisi === 0, JSON.stringify([q.payMetin, q.toplamSatiri]));
  }
  /* eksik kalem: ozet geldi ama /katalog?ids= UCUSTA -> hala iskelet; bitince GERCEK kayip metni */
  {
    const s = await sayfaKur({ sepet: [SATIR], katalog: [URUN2], idsBekle: true });
    await s.bekleKisa();
    const p = panel(s);
    ol("V-K4e", "eksik kalem istegi ucustayken de iskelet (hata YOK)",
       p.iskeletSayisi === 1 && p.hepsi.indexOf("Ürün bilgisi yüklenemedi") === -1 && p.payMetin === "Sepet yükleniyor…", p.hepsi);
    s.serbest.ids();
    await s.bekleKisa(); await s.bekleKisa();
    const q = panel(s);
    ol("V-K4f", "yukleme BITINCE hala kayipsa bugunku hata metni + 'Ödeme kapalı' AYNEN (gercek kayip gizlenmez)",
       q.hepsi.indexOf("Ürün bilgisi yüklenemedi") !== -1 &&
       q.payMetin === "Ödeme kapalı — yüklenemeyen ürün satırı var" && q.payPasif && q.iskeletSayisi === 0, q.hepsi);
  }
  /* ag hatasi: katalog HIC gelmeyecek -> iskelet sonsuza dek KALMAZ */
  {
    const s = await sayfaKur({ sepet: [SATIR], katalog: [URUN], ozetReddet: true });
    await s.bekleKisa(); await s.bekleKisa();
    const q = panel(s);
    ol("V-K4g", "katalog istegi DUSTUGUNDE iskelet kalkar, gercek hata metni cikar",
       q.iskeletSayisi === 0 && q.hepsi.indexOf("Ürün bilgisi yüklenemedi") !== -1 &&
       q.payMetin === "Ödeme kapalı — yüklenemeyen ürün satırı var", q.hepsi);
  }

  /* ===== K1 + K3 + OLAY + K5: odeme formu ===== */
  {
    const s = await sayfaKur({ sepet: [SATIR, SATIR2], katalog: [URUN, URUN2], turnstile: true });
    await s.bekleKisa();
    const sepetAra = s.el("cartAra").textContent, sepetKargo = s.el("cartKargo").textContent,
          sepetToplam = s.el("cartTotal").textContent;
    // K5: sepet alti yardim (form acilmadan once, sepet ekraninda)
    const yardim = s.el("cartYardim");
    const wa = yardim.children[0] && yardim.children[0].children[0];
    ol("V-K5a", "sepet altinda WhatsApp baglantisi: WHATSAPP sabitinden + yalniz urun basliklari",
       !!wa && /^https:\/\/wa\.me\/905451386526\?text=/.test(wa.href) &&
       decodeURIComponent(wa.href.split("?text=")[1]) === "Test Urun Bir\nTest Urun Iki" , wa ? wa.href : "baglanti yok");
    const yMetin = metin(yardim);
    ol("V-K5b", "sepet altinda sitede ZATEN yazan teslim cumlesi (BEYAN) + /teslimat-iade/ baglantisi",
       yMetin.indexOf(s.ctx.PRUVO_SECENEK.BEYAN.SAYFA_OZEL) !== -1 &&
       tumu(yardim, (e) => e.href === "/teslimat-iade/").length === 1, yMetin);

    s.el("cartPay").onclick();
    await s.bekleKisa();
    const oz = metin(s.el("odemeOzet"));
    const satirDegeri = (sinif) => { const d = tumu(s.el("odemeOzet"), (e) => (e.className || "").indexOf(sinif) !== -1)[0];
                                     return d ? d.children[1].textContent : null; };
    ol("V-K1a", "form acikken ozet DOM'da: '2 kalem' + Ara toplam + Gonderim + Toplam",
       oz.indexOf("2 kalem") !== -1 && oz.indexOf("Ara toplam") !== -1 && oz.indexOf("Gönderim") !== -1 &&
       oz.indexOf("Toplam") !== -1, oz);
    ol("V-K1b", "ozet tutarlari sepet ekraniyla AYNI sayi (ara/gonderim/toplam)",
       satirDegeri("oz-ara") === sepetAra && satirDegeri("oz-kargo") === sepetKargo &&
       satirDegeri("oz-toplam") === sepetToplam && !!sepetToplam && sepetToplam !== "0,00 TL",
       JSON.stringify([satirDegeri("oz-ara"), sepetAra, satirDegeri("oz-kargo"), sepetKargo, satirDegeri("oz-toplam"), sepetToplam]));
    ol("V-K1c", "kart dugmesi 'iyzico ile Öde — <toplam>' (toplam sepet toplamiyla AYNI)",
       s.el("odemeGonder").textContent === "iyzico ile Öde — " + sepetToplam, s.el("odemeGonder").textContent);
    // havale
    s.belge.querySelector('#odemeYontem input[name="oYontem"]:checked');
    s.ctx.__yontem = "havale";
  }
  {
    const s = await sayfaKur({ sepet: [SATIR], katalog: [URUN], yontem: "havale" });
    await s.bekleKisa();
    const sepetToplam = s.el("cartTotal").textContent;
    s.el("cartPay").onclick();
    await s.bekleKisa();
    ol("V-K1d", "havale dugmesi 'Havale ile Sipariş Ver — <toplam>' (odemeButonMetni tek kaynak)",
       s.el("odemeGonder").textContent === "Havale ile Sipariş Ver — " + sepetToplam, s.el("odemeGonder").textContent);
  }
  {
    const s = await sayfaKur({ sepet: [SATIR], katalog: [URUN], turnstile: true });
    await s.bekleKisa();
    s.el("cartPay").onclick();
    await s.bekleKisa();
    const nedenMetni = () => s.el("odemeNeden").textContent;
    s.el("oOnay").checked = false; s.el("oOnay").tetikle("change");
    ol("V-K3a", "onay kutusu isaretsiz -> neden satiri DOLU (sozlesme onay metni)",
       nedenMetni() === "Devam etmek için sözleşme onay kutusunu işaretleyin." && s.el("odemeGonder").disabled === true, nedenMetni());
    s.el("oOnay").checked = true; s.el("oOnay").tetikle("change");
    ol("V-K3b", "onay isaretli + guvenlik widget'i yok -> neden satiri BOS",
       nedenMetni() === "" && s.el("odemeGonder").disabled === false, nedenMetni());
    // turnstile: script eklendi -> onload tetikle -> widget cizildi, jeton yok
    const sc = s.belge.body.children.filter((c) => c.tagName === "SCRIPT" && /turnstile/.test(c.src || ""))[0];
    if (sc && sc.onload) { sc.onload(); }
    ol("V-K3c", "guvenlik dogrulamasi bekleniyor (widget var, jeton yok) -> 'Güvenlik doğrulaması bekleniyor…'",
       nedenMetni() === "Güvenlik doğrulaması bekleniyor…", nedenMetni());
    s.izler.turnstile.token = "jeton";
    if (s.izler.turnstile.opts && s.izler.turnstile.opts.callback) { s.izler.turnstile.opts.callback(); }
    ol("V-K3d", "dogrulama cozulunce engel kalkar -> neden satiri BOS",
       nedenMetni() === "", nedenMetni());
  }
  /* OLAY: form acilisinda 1 kez; ikinci acilista 0; sepet bosalinca yeni oturum */
  {
    const s = await sayfaKur({ sepet: [SATIR, SATIR2], katalog: [URUN, URUN2] });
    await s.bekleKisa();
    const adet = () => s.izler.ga4.filter((x) => x[0] === "odeme_formu_acildi").length;
    ol("V-OLAY-a", "sepet acilinca (form acilmadan) olay ATESLENMEZ", adet() === 0 && s.izler.ga4.length === 0, JSON.stringify(s.izler.ga4));
    s.el("cartPay").onclick(); await s.bekleKisa();
    const e1 = s.izler.ga4.filter((x) => x[0] === "odeme_formu_acildi");
    ol("V-OLAY-b", "form acilisinda olay 1 kez; kalemler + TRY + urun toplami; musteri alani YOK",
       e1.length === 1 && e1[0][1].currency === "TRY" && e1[0][1].items.length === 2 &&
       e1[0][1].items.every((k) => k.item_id && k.quantity >= 1) && e1[0][1].value > 0 &&
       Object.keys(e1[0][1]).sort().join(",") === "currency,items,value", JSON.stringify(e1));
    s.el("odemeVazgec").onclick(); await s.bekleKisa();
    s.el("cartPay").onclick(); await s.bekleKisa();
    ol("V-OLAY-c", "ayni sepet oturumunda ikinci form acilisinda olay ATESLENMEZ (toplam hala 1)",
       adet() === 1, String(adet()));
    s.el("cartClear").onclick(); await s.bekleKisa();
    ol("V-OLAY-d", "sepet BOSALINCA oturum biter: sonraki sepet formu yeniden sayilir (bayrak sifirlandi)",
       /var odemeFormuAcildiGitti = false;/.test(INDEX) && /if\(!cart\.length\)\{ odemeFormuAcildiGitti = false; \}/.test(INDEX), "bayrak sifirlama satiri yok");
  }
  /* ===== kaynak olcumleri ===== */
  const bc = INDEX.split('window.pruvoGA4Track("begin_checkout", gIcVeri)').length - 1;
  ol("V-OLAY-e", "begin_checkout cagrisi kaynakta AYNI yerde TEK adet (odemeBaslat icinde, InitiateCheckout ikizi)",
     bc === 1 && INDEX.indexOf('window.pruvoMetaTrack("InitiateCheckout", icVeri)') !== -1 &&
     INDEX.indexOf('window.pruvoGA4Track("begin_checkout", gIcVeri)') > INDEX.indexOf("async function odemeBaslat()"), String(bc));
  ol("V-OLAY-f", "yeni olay beyaz listede + Meta tarafina yeni olay EKLENMEDI",
     /PRUVO_GA4_OLAYLARI = \[[^\]]*'odeme_formu_acildi'[^\]]*\]/.test(INDEX) &&
     (INDEX.match(/pruvoMetaTrack\(\s*["']odeme/g) || []).length === 0, "beyaz liste/Meta");
  ol("V-K1e", "gonderim sirasindaki metinler AYNEN: 'Ödeme sayfası hazırlanıyor…' / 'Sipariş kaydediliyor…'",
     INDEX.indexOf('btn.textContent = havale ? "Sipariş kaydediliyor…" : "Ödeme sayfası hazırlanıyor…";') !== -1, "metin degisti");
  process.stdout.write(sonuc.join("\n") + "\n");
})().catch((e) => { process.stdout.write(sonuc.join("\n") + "\nHATA|FAIL|kosucu dustu|" + String(e && e.stack || e) + "\n"); process.exit(3); });
'''.replace("serbest = s.serbest; serbest.ozet();", "s.serbest.ozet();")

HATALAR = []
SAYAC = {"vaka": 0, "ok": 0}


def kontrol(kosul, mesaj):
    SAYAC["vaka"] += 1
    if kosul:
        SAYAC["ok"] += 1
    else:
        HATALAR.append(mesaj)
    print(("  ✅ " if kosul else "  ❌ ") + mesaj)
    return bool(kosul)


def node_kos(index_yolu, secenek_yolu=SECENEK, kok=ROOT):
    tmp = tempfile.mkdtemp(prefix="sepet-d1-")
    try:
        yol = os.path.join(tmp, "kosucu.js")
        with open(yol, "w", encoding="utf-8") as f:
            f.write(KOSUCU)
        env = dict(os.environ, PRUVO_INDEX=index_yolu, PRUVO_SECENEK=secenek_yolu, PRUVO_KOK=kok)
        r = subprocess.run(["node", yol], capture_output=True, text=True, env=env, timeout=180)
        return r.returncode, r.stdout, r.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def index_vakalari(index_yolu):
    """index.html sahte-DOM vakalari -> {kod: (ok, ad, detay)}; kosucu dusmesi ayrica bildirilir."""
    rc, out, err = node_kos(index_yolu)
    sonuc, dustu = {}, None
    for satir in out.splitlines():
        p = satir.split("|", 3)
        if len(p) < 3:
            continue
        if p[0] == "HATA":
            dustu = p[3] if len(p) > 3 else "?"
            continue
        sonuc[p[0]] = (p[1] == "OK", p[2], p[3] if len(p) > 3 else "")
    if dustu is not None or (rc not in (0,) and not sonuc):
        sonuc["__DUSTU__"] = (False, "kosucu dustu", (dustu or err or "")[-600:])
    return sonuc


# --------------------------------------------------------------------------------------
# K7 — urun sayfasi kosucusu (tools/sepet-secim-kapisi.py NODE_RUNNER'i + ikinci dokunus adimi)
# --------------------------------------------------------------------------------------
def _modul(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


K7_KANCA = "/* c2 — sepeti bosalt"
K7_ADIM = r'''
/* K7 — sepette iken ikinci dokunus: sepet DEGISMEZ, /?sepet=1'e gider, etiket "Sepete git" */
{
  const once = JSON.stringify(sepet());
  const hrefOnce = ctx.location.href;
  const etiketOnce = cart ? cart.getAttribute("aria-label") : null;
  if (cart) { cart.click(); }
  sonuc.k7 = { once, sonra: JSON.stringify(sepet()), hrefOnce, hrefSonra: ctx.location.href, etiketOnce };
}
'''


def k7_olc(sayfa_yolu, sepet_kosucu_kaynak, gecici):
    ssk = SSK
    kaynak = sepet_kosucu_kaynak.replace(K7_KANCA, K7_ADIM + K7_KANCA, 1)
    assert kaynak != sepet_kosucu_kaynak, "K7 kancasi bulunamadi"
    runner = os.path.join(gecici, "k7-kosucu.js")
    with open(runner, "w", encoding="utf-8") as f:
        f.write(kaynak)
    r = subprocess.run(["node", runner, ROOT, sayfa_yolu], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return None, (r.stderr or "")[-500:]
    return json.loads(r.stdout), None


SSK = None


def main():
    global SSK
    if not shutil.which("node"):
        print("SEPET_DALGA1=OLCULEMEDI sebep=node-yok")
        print("SEPET_DALGA1 VAKA=0/0 MUTANT=0/0 rc=2")
        return 2
    import build  # noqa: E402
    SSK = _modul("sepet_secim_kapisi_d1", os.path.join(TOOLS, "sepet-secim-kapisi.py"))
    with open(INDEX, encoding="utf-8") as f:
        index_metin = f.read()
    with open(os.path.join(TOOLS, "build.py"), encoding="utf-8") as f:
        build_metin = f.read()

    print("INDEX.HTML SAHTE-DOM VAKALARI (K4 · K1 · K3 · K5 · OLAY)")
    vk = index_vakalari(INDEX)
    if "__DUSTU__" in vk:
        kontrol(False, "index kosucusu dustu: %s" % vk["__DUSTU__"][2])
    BEKLENEN_INDEX = ["V-K4a", "V-K4b", "V-K4c", "V-K4d", "V-K4e", "V-K4f", "V-K4g", "V-K5a", "V-K5b",
                      "V-K1a", "V-K1b", "V-K1c", "V-K1d", "V-K1e", "V-K3a", "V-K3b", "V-K3c", "V-K3d",
                      "V-OLAY-a", "V-OLAY-b", "V-OLAY-c", "V-OLAY-d", "V-OLAY-e", "V-OLAY-f"]
    for kod in BEKLENEN_INDEX:
        if kod not in vk:
            kontrol(False, "%s: vaka KOSMADI (kosucu cikti vermedi)" % kod)
            continue
        ok, ad, detay = vk[kod]
        kontrol(ok, "%s %s%s" % (kod, ad, "" if ok else "  [detay: %s]" % detay[:240]))

    print("\nK7 — URUN SAYFASI (GERCEK build.render_product ciktisi, node:vm)")
    gecici = tempfile.mkdtemp(prefix="sepet-d1-k7-")
    sayfa_metin = None
    try:
        sayfalar, hata = SSK.sayfalari_uret(gecici, fiksturler=[{"id": "bmw-kaput-a-ma-kolu"}])
        if sayfalar is None:
            kontrol(False, "V-K7 sayfa uretilemedi: %s" % hata)
        else:
            sayfa = sayfalar["bmw-kaput-a-ma-kolu"]
            with open(sayfa, encoding="utf-8") as f:
                sayfa_metin = f.read()
            veri, h = k7_olc(sayfa, SSK.NODE_RUNNER, gecici)
            if veri is None:
                kontrol(False, "V-K7 kosucu dustu: %s" % h)
            else:
                k7 = veri.get("k7") or {}
                bos = json.loads(k7.get("once") or "[]")
                kontrol(len(bos) == 1 and k7.get("once") == k7.get("sonra"),
                        "V-K7a ikinci dokunus sepet adedini/icerigini DEGISTIRMEZ (once=%d satir, sonra ayni)" % len(bos))
                kontrol(k7.get("hrefSonra") == "/?sepet=1" and k7.get("hrefOnce") != "/?sepet=1",
                        "V-K7b ikinci dokunus sepet paneline gider (/?sepet=1; sepetim yolu); href=%r" % k7.get("hrefSonra"))
                kontrol(k7.get("etiketOnce") == "Sepette ✓ — Sepete git",
                        "V-K7c sepetteyken dugme etiketi 'Sepette ✓ — Sepete git' (aria/title; bulundu: %r)" % k7.get("etiketOnce"))
        kontrol("Sepette ✓ — Sepete git" in build_metin and "c.splice(i,1)" not in build_metin,
                "V-K7d build.py: cikarma (splice) yolu YOK, dugme metni kaynakta")
        css = build.PAGE_CSS
        m = re.search(r"\.serit-fiyat\{([^}]*)\}", css)
        kural = m.group(1) if m else ""
        kontrol(bool(m) and "text-overflow" not in kural and "nowrap" not in kural and "overflow-wrap" in kural,
                "V-K2a alt serit fiyati KESILMEZ: ellipsis/nowrap yok, satir kirilir (.serit-fiyat{%s})" % kural.strip()[:90])
        kontrol(bool(re.search(r"@media\(max-width:420px\)\{\s*\.serit-fiyat\{font-size:15px\}\s*\.serit-sepet\{[^}]*max-width:60%", css))
                and css.count("@media(max-width:420px){") == 1,
                "V-K2b dar ekranda (<=420px) fiyat yazisi kuculur + buton daralir (tek seviye @media)")
        # 24 Ara 2026: ek artik ONERILEN tutara degil YALNIZ en dusuk tutara eklenir (davranis
        # olcumu: sepet-secim-kapisi.py bolum e). Burada kaynak kablosu civilenir.
        kontrol("fiyatEl.textContent = ozet.fiyatMetni;" in build_metin
                and "ozet.fiyatMetni + " not in build_metin
                and "enAz.fiyatMetni + PRUVO_SECENEK.BASLAYAN_SONEK" in build_metin,
                "V-K2c '…'den başlayan' eki YALNIZ en dusuk tutara eklenir, one cikan tutar eksiz")

        # ---------------------------------------------------------------- MUTANTLAR
        print("\nMUTANTLAR (bellekte uretilir, gecici KOPYAYA yazilir; canli dosyaya ASLA)")
        olen = 0
        toplam = 0
        mut_tmp = tempfile.mkdtemp(prefix="sepet-d1-mut-")
        try:
            def index_mut(ad, eski, yeni, beklenen_kod, kontrol_mu=False):
                nonlocal olen, toplam
                toplam += 1
                if index_metin.count(eski) != 1:
                    print("  ⚠️  %s -> CAPA YOK/BIRDEN COK (%d)" % (ad, index_metin.count(eski)))
                    HATALAR.append("mutant capa: " + ad)
                    return
                yol = os.path.join(mut_tmp, "index-%d.html" % toplam)
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(index_metin.replace(eski, yeni, 1))
                sonuc = index_vakalari(yol)
                dusen = [k for k, (ok, _, _) in sonuc.items() if not ok]
                if kontrol_mu:
                    if not dusen:
                        olen += 1
                        print("  ok  %s -> YESIL (kontrol)" % ad)
                    else:
                        HATALAR.append("KONTROL mutanti kirmizi: %s %s" % (ad, dusen))
                        print("  ❌  %s -> KONTROL KIRMIZI %s" % (ad, dusen))
                    return
                if beklenen_kod in dusen:
                    olen += 1
                    print("  ok  %s -> %s DUSTU" % (ad, beklenen_kod))
                else:
                    HATALAR.append("mutant SAG KALDI: %s (dusen: %s)" % (ad, dusen))
                    print("  ❌  %s -> SAG KALDI (dusen: %s)" % (ad, dusen))

            # K4: yukleme bayragi hep false -> iskelet hic cizilmez (hata hemen basilir)
            index_mut("M1 K4: sepetYukleniyorMu hep false (iskelet yok, hata hemen cikar)",
                      "    return katalogBekleniyor() && lines.some(function(L){ return L.kayip; });",
                      "    return false;", "V-K4a")
            # K4: yukleme bitse de iskelet kalir (gercek kayip gizlenir)
            index_mut("M2 K4: katalog hatasi bayragi kalkar (iskelet sonsuza dek, gercek kayip gizlenir)",
                      "\n        katalogHatali = true;             // DALGA 1 / K4: beklenecek katalog kalmadı — iskelet yerine gerçek metin\n",
                      "\n", "V-K4g")
            index_mut("M3 K4: iskelet dalinda toplam satiri gizlenmez ('0,00 TL' gorunur)",
                      '"cartTotalRow","cartAraRow",', '"cartAraRow",', "V-K4c")
            # K1: dugme metninde toplam yok
            index_mut("M4 K1: son dugme metni toplami tasimaz",
                      '    return h.ara > 0 ? temel + " — " + PRUVO_SECENEK.kurusMetni(h.toplam) : temel;',
                      "    return temel;", "V-K1c")
            index_mut("M5 K1: form ozeti yazilmaz (form acikken ozet yok)",
                      "    kutu.innerHTML = \"\";\n    var lines = cartLines();\n    var h = sepetHesap(lines);\n    if(!lines.length || !(h.ara > 0)){ return; }",
                      "    kutu.innerHTML = \"\";\n    return;", "V-K1a")
            # 23 Ara 2026: kargo 0 oldugundan `h.ara` == `h.toplam`; eski mutant (toplam yerine
            # ara toplam) ESDEGERDI ve sag kaliyordu. Ikiz hesap artik GERCEKTEN farkli sayi uretir:
            # ozet, kalkmis kargo ucretini kendi basina ekler.
            index_mut("M6 K1: ozet toplami sepet toplamindan AYRI hesaplanir (ikiz hesap)",
                      '    satir("oz-toplam", "Toplam", PRUVO_SECENEK.kurusMetni(h.toplam));',
                      '    satir("oz-toplam", "Toplam", PRUVO_SECENEK.kurusMetni(h.ara + 15000));', "V-K1b")
            # K3
            index_mut("M7 K3: onay isaretsizken neden satiri bos",
                      '      return "Devam etmek için sözleşme onay kutusunu işaretleyin.";\n    }\n    if(turnstileWidget',
                      '      return "";\n    }\n    if(turnstileWidget', "V-K3a")
            index_mut("M8 K3: guvenlik dogrulamasi bekleniyor satiri yazilmaz",
                      '      return "Güvenlik doğrulaması bekleniyor…";', '      return "";', "V-K3c")
            # K5
            index_mut("M9 K5: WhatsApp baglantisi elle yazilmis numarayla",
                      '    wa.href = "https://wa.me/" + WHATSAPP + "?text="',
                      '    wa.href = "https://wa.me/905000000000?text="', "V-K5a")
            index_mut("M10 K5: iade baglantisi dusurulur",
                      '    ia.href = "/teslimat-iade/"; ia.target = "_blank"; ia.rel = "noopener";\n    ia.textContent = "Teslimat & İade";',
                      '    ia.textContent = "Teslimat & İade";', "V-K5b")
            # OLAY
            index_mut("M11 OLAY: olay her form acilisinda atesler (oturum bayragi yok)",
                      "    if(odemeFormuAcildiGitti){ return; }\n    odemeFormuAcildiGitti = true;",
                      "    odemeFormuAcildiGitti = false;", "V-OLAY-c")
            index_mut("M12 OLAY: olay sepet acilisinda (form acilmadan) atesler",
                      "    var hesapKutu = null;" if False else "    if(ac){ turnstileYukle(); odemeDonusHataKaldir(); odemeFormuAcildiOlayi(); }",
                      "    odemeFormuAcildiOlayi();\n    if(ac){ turnstileYukle(); odemeDonusHataKaldir(); }", "V-OLAY-a")
            index_mut("M13 OLAY: olay govdesine musteri alani sizar",
                      '      var oVeri = { currency: "TRY", items: oKalemler };',
                      '      var oVeri = { currency: "TRY", items: oKalemler, musteri_adi: "Ahmet" };', "V-OLAY-b")
            index_mut("M14 OLAY: begin_checkout cagrisi cogalir",
                      'if(typeof window.pruvoGA4Track === "function"){ window.pruvoGA4Track("begin_checkout", gIcVeri); }',
                      'if(typeof window.pruvoGA4Track === "function"){ window.pruvoGA4Track("begin_checkout", gIcVeri); window.pruvoGA4Track("begin_checkout", gIcVeri); }',
                      "V-OLAY-e")
            index_mut("M15 K1: gonderim sirasindaki metin degisir",
                      'btn.textContent = havale ? "Sipariş kaydediliyor…" : "Ödeme sayfası hazırlanıyor…";',
                      'btn.textContent = havale ? "Sipariş kaydediliyor" : "Ödeme sayfası hazırlanıyor…";', "V-K1e")
            # KONTROL: davranissiz yorum
            index_mut("K1 KONTROL: yalniz yorum metni degisir",
                      "/* DALGA 1 / K1: sepet ekranı ile ödeme formu özetinin TEK hesap noktası",
                      "/* DALGA 1 / K1: sepet ekranı ile ödeme formu özetinin tek hesap noktası", "", True)

            # K7 mutantlari: URETILMIS sayfa metni uzerinde (build.py'nin cikti kalibi)
            def sayfa_mut(ad, eski, yeni, beklenen, hepsi=False):
                nonlocal olen, toplam
                toplam += 1
                if sayfa_metin is None or sayfa_metin.count(eski) < 1:
                    print("  ⚠️  %s -> CAPA YOK" % ad)
                    HATALAR.append("mutant capa: " + ad)
                    return
                yol = os.path.join(mut_tmp, "sayfa-%d.html" % toplam)
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(sayfa_metin.replace(eski, yeni) if hepsi else sayfa_metin.replace(eski, yeni, 1))
                veri, h = k7_olc(yol, SSK.NODE_RUNNER, mut_tmp)
                k7 = (veri or {}).get("k7") or {}
                dustu = False
                if beklenen == "V-K7a":
                    dustu = k7.get("once") != k7.get("sonra")
                elif beklenen == "V-K7b":
                    dustu = k7.get("hrefSonra") != "/?sepet=1"
                elif beklenen == "V-K7c":
                    dustu = k7.get("etiketOnce") != "Sepette ✓ — Sepete git"
                if dustu:
                    olen += 1
                    print("  ok  %s -> %s DUSTU" % (ad, beklenen))
                else:
                    HATALAR.append("mutant SAG KALDI: " + ad)
                    print("  ❌  %s -> SAG KALDI" % ad)

            sayfa_mut("M16 K7: ikinci dokunus urunu yine CIKARIR (eski toggle)",
                      'location.href = "/?sepet=1"; return;', 'c.splice(i,1); PRUVO_SECENEK.sepetKaydet(c); render(); return;', "V-K7a")
            sayfa_mut("M17 K7: ikinci dokunus sepete gitmez",
                      'location.href = "/?sepet=1";', 'location.href = "/";', "V-K7b")
            sayfa_mut("M18 K7: dugme etiketi eski metne doner",
                      '"Sepette ✓ — Sepete git"', '"Sepette ✓ — çıkarmak için tıklayın"', "V-K7c", hepsi=True)

            # K2 mutanti: CSS'e ellipsis geri girer
            toplam += 1
            css_mut = css.replace("line-height:1.2;overflow-wrap:anywhere}",
                                  "line-height:1.2;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}", 1)
            m2 = re.search(r"\.serit-fiyat\{([^}]*)\}", css_mut)
            k2_dustu = css_mut != css and not ("text-overflow" not in m2.group(1) and "nowrap" not in m2.group(1))
            if k2_dustu:
                olen += 1
                print("  ok  M19 K2: ellipsis+nowrap geri gelir -> V-K2a DUSTU")
            else:
                HATALAR.append("mutant SAG KALDI: M19 K2")
                print("  ❌  M19 K2 -> SAG KALDI")
        finally:
            shutil.rmtree(mut_tmp, ignore_errors=True)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)

    # M19'un yukaridaki kontrolu ayni kuralla V-K2a'yi olcen regex'tir (kendini-aynalama degil: CSS metnine
    # mutant girip ayni yukleme kalibina sokuluyor); ek olarak kontrol: uretilen CSS'te kural bir kez var.
    kontrol(css.count(".serit-fiyat{flex") == 1, "V-K2d .serit-fiyat kurali tek (ikiz tanim yok)")

    vaka, ok = SAYAC["vaka"], SAYAC["ok"]
    rc = 0 if (not HATALAR and ok == vaka and olen == toplam and toplam >= 6) else 1
    for h in HATALAR:
        print("  KIRMIZI: " + h[:300])
    print("SEPET_DALGA1 VAKA=%d/%d MUTANT=%d/%d rc=%d" % (ok, vaka, olen, toplam, rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
