#!/usr/bin/env node
/**
 * PARITE TESTI — D1 /ara ucu, sitenin bugunku aramasiyla BIREBIR ayni mi?
 *
 *   node tools/parite-test.js            # ~1200 sorgu
 *   node tools/parite-test.js 300        # daha az sorgu (hizli)
 *
 * NEDEN BOYLE: referans, index.html'deki norm()+haystack()+filtered()
 * fonksiyonlarinin BIREBIR KOPYASI (asagida). Kendi yorumumuzu degil, sitenin
 * BUGUN calisan davranisini olcuyoruz — "yeni indeks eskisine karsi dogrulanabilsin"
 * diye arama edge'e simdi tasiniyor (DEVAM.md, Okan karari 15 Tem).
 *
 * Bu test ayni anda arama metninin (hs) dogrulugunu da kanitlar: D1'e Python
 * (tools/arama.py) yaziyor, referans JS uretiyor. Turkce kucultme farki olsaydi
 * (or. "İ") sonuclar ayrisirdi -> test kirmizi yanardi.
 *
 * Karsilastirilan: (1) toplam eslesme sayisi, (2) donen id listesi SIRASIYLA
 * (seq DESC = katalog sirasi iddiasi da boylece sinanir).
 *
 * ⚠️ CIKIS KODLARI: TEK KAYNAK -> tools/parite-ortak.js dosya basindaki
 *   "CIKIS KODU SOZLESMESI" blogu. Burada IKINCI BIR TABLO YAZILMAZ (ucuncu bir surum
 *   olusmasin diye). Ozet: 0 = parite · 1 = aciklanamayan ayrisim · 3 = OLCULEMEDI.
 *   Yonetici ilke: 1 > 3 > 0; hicbir ariza yolu 0 uretemez.
 * Bu test YEREL checkout'un urunler.json'unu okur; bayat bir worktree'de kosarsa eskiden
 * KIRMIZI yaniyordu (olculdu: 108/300, tamami "D1 fazla" yonunde). Artik ayirt ediliyor.
 */

const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const ortak = require("./parite-ortak.js");

const KOK = path.dirname(__dirname);
// Katalog yolu: DAIMA bu checkout'un kendisi. PARITE_URUNLER yalniz fikstur/kabul testi
// icin vardir (tools/parite-fikstur.js) — normal kosumda verilmez.
const URUNLER_YOLU = process.env.PARITE_URUNLER || path.join(KOK, "urunler.json");
const UC = process.env.ARA_UC || "https://pruvo-whatsapp-bot.gmlmz.workers.dev/ara";
function ucEtiketiTuret(uc) {
  try {
    const url = new URL(uc);
    const araYolu = url.pathname === "/ara" || url.pathname === "/ara/";
    if (url.hostname.endsWith(".workers.dev") || araYolu) {
      return "/ara Worker (pruvo-bot)";
    }
    if (url.hostname === "pruvo3d.com" && !araYolu) return "site (Pages)";
  } catch (_) {
    // Tanimlanamayan uc sessizce site sayilmaz.
  }
  return "BILINMEYEN UC";
}
const UC_ETIKETI = ucEtiketiTuret(UC);
const LIMIT = 1000;          // /ara'nin azami limiti; ustu sorgular sadece sayidan karsilastirilir
const ESZAMANLI = 8;

// ─── REFERANS = index.html'in GERCEK KODU (kopya DEGIL) ──────────────────────
// 🔴 5 AGU 2026 — BURADA ELLE KOPYA TUTULMAZ, OKUMADAN DOKUNMA:
// Bu dosya eskiden index.html'in norm()+haystack()+filtered() uclusunu ELLE KOPYALIYORDU.
// index.html "marka adiyla yapilan sorgu"yu UYELIK ∪ BASLIKTA TAM KELIME yuklemine
// baglayinca (8913db28) ve uc da ayni kurala gecince (`marka_arama` uyeligi), kopya
// sessizce BAYAT AYNA'ya dondu: test 33/1199 ayrisim basiyordu ama SITE ile UC ARASINDA
// KUSUR YOKTU — sapan taraf testin kendisiydi (olculdu: mini 69/69, haval 2/2, rover 9/9,
// mercedes 1037/1037, seat 90/90, citroën 413/413; kopya sirasiyla 1134/600/91/1041/120/69
// veriyordu). [[ikiz-tanim-sessiz-ayrisma]]
//
// Referans artik tools/index-arama-referansi.js uzerinden index.html'den AYIKLANIP
// CALISTIRILIR: musterinin tarayicisinda kosan yuklemin TA KENDISI. Ikinci bir govde
// olmadigi icin yapisal olarak bayatlayamaz; capa tutmazsa (blok yeniden adlandi,
// cip indeksi uretilemedi) HATA atilir -> OLCULEMEDI (cikis 3), sessiz YESIL DEGIL.
//
// KAPSAM: bu test "site (index.html) ile uc (/ara) ayni kumeyi mi veriyor" olcer.
// Marka sorgusunun IKI GOVDESI (index.html ↔ tools/arama.py) arasindaki parite AYRICA
// tools/marka-liste-test.py'de olculur (68 sorgu, gercek katalog).
const REFERANS = require("./index-arama-referansi.js");
// MARKA KATLAMA SINIFI — uyelik ELLE LISTE DEGIL, `markaKatla`dan TURER (tek govde).
const SINIF = require("./parite-marka-sinifi.js");
// TEMBEL: modul `require` edildiginde (fikstur/mutasyon harness'i) index.html okunmaz.
function ref() { return REFERANS.referans(); }
function norm(s) { return ref().norm(s); }
function aramaKok(w) { return ref().aramaKok(w); }
function haystack(p) { return ref().haystack(p); }
function filtered(PRODUCTS, query, activeCat, activeBrand, Rv, uyeMiV) {
  const R = Rv || ref();
  // uyeMiV: main referansinin marka-cip yuklemi (KOD-SENKRON marka-cip kolu); yoksa dal sinifi.
  const S = uyeMiV ? { uyeMi: uyeMiV } : SINIF.markaSinifi(PRODUCTS);
  // Arama yuklemi: index.html'in TEK ARAMA PLANI (marka sorgusu -> uyelik ∪ baslikta tam
  // kelime; marka olmayan sorgu -> serbest metin). Ikinci kez yazilmaz.
  const plan = R.aramaPlani(query);
  // Marka cipi: uc `marka=` yuklemiyle AYNI: p.marka ∋ HAM(activeBrand)
  // OR p.marka_kanon ∋ katla(activeBrand). Duz `indexOf(activeBrand)` yazsaydik
  // "Mercedes" cipi "Mercedes-Benz"li urunu kacirirdi ve cip ile arama sessizce ayrisirdi.
  return PRODUCTS.filter(function (p) {
    if (activeCat !== "Tümü" && p.kategori !== activeCat) { return false; }
    if (activeBrand !== "Tümü" && !S.uyeMi(p, activeBrand)) { return false; }
    return R.aramaPlaniEsler(p, plan);
  });
}
// ─────────────────────────────────────────────────────────────────────────────

// ── KOD-SENKRON SINIFI (25 Eki 2026, KraL halef-61) ─────────────────────────────
// OLCULEN VAKA: TANINMIS PARTI 1 (Olympus, Pentax ...) dal index.html'ine girdi; parite
// 1339/1342 — `Pentax` /ara 107 ↔ site 104, `olympus` 120 ↔ 112. Kusur YOKTU: uc marka
// sorgusunu D1 `marka_arama` kolonundan cevaplar, kolon index.html TANINMIS evreninden
// Pages BUILD'inde (`d1-sync --adim`) uretilir -> merge'e kadar uc main'in evrenindedir.
// Cekirdek sorgular (markaKatla'dan turer, KIRPILMAZ) bu ayrismayi HER kosumda yakar;
// yani arama semantigini degistiren HER dal SERIT B TEST 5'te yapisal KIRMIZI olurdu.
// HUKUM: ayrisan sorgu, uc cevabi `origin/main` index.html'iyle kurulan site referansina
// BIREBIR uyuyorsa (ve o sorguda dal ile main sitesi GERCEKTEN farkliysa) ayrisma
// KOD-SENKRON'dur -> OLCULEMEDI (cikis 3) + `sebep=kod-senkron kapanis=deploy-nobeti`.
// Main sitesiyle de uyusmayan her ayrisma KIRMIZI KALIR. Kapsam DAR (BaBa tik 166):
//   - yalniz TANINMIS TURETIMI: sorgunun dal ya da main marka kanonu (`aramaPlani().kanon`)
//     dal ↔ main TANINMIS_MARKALAR SIMETRIK FARKINDA olmali; fark disi marka KIRMIZI;
//   - fark BOSSA sinif BOS (anaReferans `ayni` doner, cagiran sinifi hic kurmaz);
//   - `marka=Tümü` sorgulari: sorgu kanonu farkta olmali (yukaridaki kural).
// MARKA-CIP KOLU (26 Eki 2026, KraL halef-62 — BaBa tik 186 (B)(2) "TASARIM ise KOD-SENKRON
// += MINI"). OLCULEN VAKA: PARTI 1 SERIT B 40238926757 `q="Mini"|"" marka=MINI` /ara 212 ↔ dal
// 228. Kok: dal Blackmagic/Insta360/BYD'yi TANINMIS'e aldi -> o markalarin "ATEM Mini",
// "One X Mini", "Dolphin Mini" urunleri baslik TAM KELIME kuraliyla MINI kanonu da kazandi
// (main'de ayni kural DJI Mini / iPad Mini icin zaten isliyor: 74/212). Sorgu kanonu ("Mini")
// farkta DEGIL, yani ust kural bunu goremez. Bu kol DAHA DAR bir sart koyar: dal ↔ main
// sonuc kumesinin SIMETRIK FARKINDAKI HER urun TANINMIS farkindaki bir markaya ait olmali
// (`farkUrunuMu`). Tek bir fark-disi urun bile sinifi KAPATIR -> KIRMIZI kalir.
// BASLIK-KOLU EKSENI (26 Eki 2026, KraL halef-64 — BaBa tik 214b). OLCULEN VAKA: homonim dali
// SERIT B 40318409428 TEST 5 6 sorgu (Mini 228/297 -> 138 · Rover 80/81 -> 3): dal
// `BASLIK_KOLU_KAPALI` ile Mini/Rover/Alpine/Sigma baslik jetonu kolunu kapatti, uc merge'e
// kadar main kuralini tasir. TANINMIS farki BOS oldugundan ust kural goremez. `baslikFark` =
// dal ↔ main BASLIK_KOLU_KAPALI simetrik farki: sorgu kanonu onun icindeyse ya da (marka-cip)
// simetrik farktaki urun MAIN kanonunda o markayi tasiyorsa (`farkUrunuKur` anaKanon kolu)
// sinif dogar. Fark-disi tek urun yine KAPATIR.
function kodSenkronMu({ sinif, anaSinif, bekIds, bekAnaIds, kanonDal, kanonAna, fark,
  baslikFark, markaCip, farkUrunuMu, baslikUrunuMu }) {
  if (sinif !== ortak.SINIF_ACIKLANAMAYAN) return false;
  if (anaSinif !== ortak.SINIF_GECTI) return false;
  const F = new Set(fark || []);
  const Fb = new Set(baslikFark || []);
  if (!F.size && !Fb.size) return false;
  const a = new Set(bekIds), b = new Set(bekAnaIds);
  if (a.size === b.size && [...a].every((id) => b.has(id))) return false;  // dal == main: kod farki YOK
  if (markaCip) {
    if (typeof farkUrunuMu !== "function") return false;                  // fail-closed
    const simetrik = [...a].filter((id) => !b.has(id)).concat([...b].filter((id) => !a.has(id)));
    return simetrik.every((id) => farkUrunuMu(id, F));
  }
  if (F.has(kanonDal) || F.has(kanonAna)) return true;
  if (!(Fb.has(kanonDal) || Fb.has(kanonAna))) return false;
  // Baslik kolu serbest metinde de URUN duzeyinde dar (BaBa tik 214b sart 1): simetrik farkin
  // HER urunu ARAMA baslik kuralinda (`baslikMarkalari`, cip kanonu DEGIL — olculdu: "Mini
  // Eklemli ..." aramada Mini, cip kanonunda degil) Fb markasini main'de tasiyip dalda
  // kaybetmis olmali (dal ⊆ main).
  if (typeof baslikUrunuMu !== "function") return false;                  // fail-closed
  const simetrik = [...a].filter((id) => !b.has(id)).concat([...b].filter((id) => !a.has(id)));
  return simetrik.every((id) => baslikUrunuMu(id));
}

/** SAF. Serbest metin baslik kolu kahini: urun Fb markasini MAIN referansinin
 *  `baslikMarkalari`'nda tasiyip DAL referansininkinde kaybetmis mi? Iki referans AYRI
 *  nesneler uzerinde kosar (`anaUrunKopyasi`; p._bm sizintisi). */
function baslikUrunuKur(dalHarita, anaHarita, dalR, anaR, baslikFark) {
  const Fb = new Set(baslikFark || []);
  return (id) => {
    const pd = dalHarita.get(id), pa = anaHarita.get(id);
    if (!pd || !pa || !Fb.size) return false;
    const D = dalR.baslikMarkalari(pd);
    return anaR.baslikMarkalari(pa).some((m) => Fb.has(m) && D.indexOf(m) === -1);
  };
}

/** Main referansi icin AYRI urun nesneleri. 🔴 OLCULDU (26 Eki, halef-64): index.html
 *  `baslikMarkalari()` sonucunu urun nesnesine (`p._bm`) onbellekler; dal ve main referansi
 *  AYNI nesneleri paylasinca dalin hesabi main'e SIZAR (homonim dali: main sitesi q="Mini"
 *  228 yerine dalin 138'ini verdi -> KOD-SENKRON 4 sorguyu tanimadi). Sig kopya, `_` onekli
 *  onbellek alanlari ATILIR (ozgun nesneye dokunulmaz). */
function anaUrunKopyasi(urunler) {
  return urunler.map((p) => {
    const k = {};
    for (const a of Object.keys(p)) { if (a[0] !== "_") k[a] = p[a]; }
    return k;
  });
}

/** SAF. Urun fark markasina mi ait? TANINMIS kolu: p.marka[] ya da dal kanonu ∩ F.
 *  BASLIK kolu (yalniz `baslikFark` markalari): MAIN kanonu ∩ Fb — dal kolu kapattigi icin
 *  o urun main'de baslikla kazandigi markayi dalda kaybeder; marka[]/dal kanonu SAYILMAZ. */
function farkUrunuKur(urunHaritasi, dalKanon, anaKanon, baslikFark) {
  const Fb = new Set(baslikFark || []);
  const kanonda = (harita, id, K) => {
    try { return JSON.parse((harita || {})[id] || "[]").some((m) => K.has(m)); } catch (_) {
      return false;
    }
  };
  return (id, F) => {
    const p = urunHaritasi.get(id);
    if (!p) return false;
    if (((p.marka) || []).some((m) => F.has(m))) return true;
    if (kanonda(dalKanon, id, F)) return true;
    if (!Fb.size) return false;
    // Urun Fb markasini main'de TASIYIP dalda KAYBETMIS olmali (kolun tek etkisi budur).
    let ana, dal;
    try { ana = JSON.parse((anaKanon || {})[id] || "[]"); dal = JSON.parse((dalKanon || {})[id] || "[]"); }
    catch (_) { return false; }
    return ana.some((m) => Fb.has(m) && dal.indexOf(m) === -1);
  };
}

// ── VERİ-SENKRON SINIFI (3 Ara 2026, KraL) ──────────────────────────────────────
// OLCULEN VAKA: dal yalnız VERİ değiştirince (ürün açıklaması/başlığı/markası...)
// yerel arama canlı D1'den (main verisi) ayrışır → "D1 EKSİK" → AÇIKLANAMAYAN →
// çıkış 1 (KIRMIZI). Oysa farkın TEK sebebi veridir: D1 main verisini taşıyor, dal
// verisi ileride. HUKUM: ayrışan sorgu, uç cevabı `origin/main` VERİSİYLE kurulan
// referansa BİREBİR uyuyorsa VE farkın HER ürününü veri farkı açıklıyorsa ayrışma
// VERİ-SENKRON'dur → ÖLÇÜLEMEDİ (çıkış 3) + `sebep=veri-senkron kapanis=deploy-nobeti`.
//
// DÖRT ŞART (hepsi birlikte; biri eksikse sınıfa GİRMEZ):
//   ① Uç cevabı, `origin/main` VERİSİYLE (dal arama koduyla `ref()`) kurulan referansa
//     BİREBİR: `siniflandir({bekIds: bekMainIds, alinan: uç id'leri})` sonucu SINIF_GECTI.
//   ② Dal yerel cevabı (bekIds) ile main-veri cevabı (bekMainIds) GERÇEKTEN farklı
//     (küme ya da sıra).
//   ③ Simetrik farktaki HER ürün: ya main'de var dalda yok (silindi), ya dalda var
//     main'de yok (eklendi), ya iki tarafta da var ve ARANABİLİR METNİ (aramanın
//     kullandığı haystack; `ref()`in haystack fonksiyonu — ikinci tanım YAZMA) dal ile
//     main arasında FARKLI. Tek bir fark-dışı ürün sınıfı KAPATIR (KIRMIZI kalır).
//   ④ Simetrik fark BOŞ iken (yalnız sıra farkı) sınıfa GİRMEZ → KIRMIZI.
//
// KAPI (en dar yorum): arama KODU da değişmişse veri-senkron KAPALI — iki sınıf birbirini
// örtmez. Kod farkı `REFERANS.anaReferans()` ile ÖLÇÜLÜR: ana referans kurulamazsa
// (hata) ya da `ayni` DEĞİLSE kapı kapalı. `git show`/JSON bozuk → kapalı (fail-closed):
// ayrışmalar KIRMIZI kalır.
function veriSenkronMu({ sinif, anaVeriSinif, bekIds, bekMainIds, dalHarita, mainHarita,
  haystackAl }) {
  if (sinif !== ortak.SINIF_ACIKLANAMAYAN) return false;
  // MUT-VM2 — ① uç cevabı main-veri referansına BİREBİR olmalı
  if (anaVeriSinif !== ortak.SINIF_GECTI) return false;
  const dal = bekIds || [];
  const ana = bekMainIds || [];
  // ② dal ↔ main-veri cevabı gerçekten farklı (küme ya da sıra)
  if (dal.length === ana.length && dal.every((id, i) => ana[i] === id)) return false;
  const A = new Set(dal), B = new Set(ana);
  const sim = [...A].filter((id) => !B.has(id)).concat([...B].filter((id) => !A.has(id)));
  // MUT-VM3 — ④ simetrik fark BOŞ (yalnız sıra farkı) → sınıfa GİRMEZ
  if (!sim.length) return false;
  // ③ simetrik farktaki HER ürün veri farkıyla açıklanmalı
  return sim.every((id) => {
    const pd = (dalHarita || new Map()).get(id);
    const pm = (mainHarita || new Map()).get(id);
    if (!pd || !pm) return true;   // eklendi (yalnız dal) / silindi (yalnız main)
    // MUT-VM1 — ③ aranabilir metin dal ↔ main arasında FARKLI olmalı
    return haystackAl(pd) !== haystackAl(pm);
  });
}

// ── MAIN VERİSİ (origin/main:urunler.json) ───────────────────────────────────────
// VERİ-SENKRON sınıfının referansı: D1'nin TAŞIDIĞI veri (main) + DALIN arama kodu.
// `git show` okunamazsa / JSON bozuksa → hata → sınıf KAPALI (fail-closed): ayrışma
// KIRMIZI kalır (sessiz YESIL/3 YOK).
let _MAIN_VERI = null;
function mainVeriYukle() {
  if (_MAIN_VERI !== null) return _MAIN_VERI;
  const kok = process.env.PARITE_INDEX_KOK || KOK;
  const hedef = process.env.PARITE_KOD_SENKRON_REF || "origin/main";
  // 🔴 KAPSAM KOŞULU: main VERİSİ, yerel (checkout) KATALOGUYLA AYNI dosya ailesinden
  // olmalı — sınıf "bu checkout'un main'deki hali"ni karşılaştırır, başka bir katalogu
  // DEĞİL. Fikstur/mutasyon harness'inde yerel katalog geçici bir dosyadır, main verisi
  // ise deponun GERÇEK 32 MB'lık kataloğu: karşılaştırma ANLAMSIZ olurdu ve 32 MB her
  // ÇOCUK süreçte yeniden ayrıştırılırdı (olculdu: mutasyon bataryası ~28 dk uzadı).
  // Kapalı → sınıf DEVRE DIŞI → ayrışma KIRMIZI kalır (fail-closed).
  if (path.resolve(URUNLER_YOLU) !== path.resolve(path.join(kok, "urunler.json"))) {
    _MAIN_VERI = { hata: "yerel katalog main verisiyle aynı ağaçta değil (kapsam koşulu)" };
    return _MAIN_VERI;
  }
  try {
    const ham = execFileSync("git", ["-C", kok, "show", hedef + ":urunler.json"],
      { encoding: "utf8", maxBuffer: 64 * 1024 * 1024, stdio: ["ignore", "pipe", "ignore"] });
    const j = JSON.parse(ham);
    if (!Array.isArray(j)) throw new Error("urunler.json dizi DEĞİL");
    _MAIN_VERI = { urunler: j.filter((p) => !p.gizli) };
  } catch (e) {
    _MAIN_VERI = { hata: "main VERİSİ okunamadı (" + (e && e.message) + ")" };
  }
  return _MAIN_VERI;
}

/** VERİ-SENKRON KAPI: (a) arama KODU dal ↔ main aynı mı, (b) main VERİSİ okunabiliyor mu? */
function veriKapisiDurumu() {
  const A = REFERANS.anaReferans();
  /* MUT-VM4:BAS — kod-farkı kapısı (kaldırılırsa VS6 yanlış yeşil olur) */
  if (!A || A.hata) return { acik: false, sebep: "main referansı kurulamadı (" + ((A && A.hata) || "yok") + ")" };
  if (!A.ayni) return { acik: false, sebep: "arama KODU dal ↔ main farklı" };
  /* MUT-VM4:BIT */
  const M = mainVeriYukle();
  if (M.hata) return { acik: false, sebep: M.hata };
  if (process.env.PARITE_VS_TANI === "1") {
    console.log("  VS-TANI KAPI ACIK: main verisi %d urun", M.urunler.length);
  }
  return { acik: true, urunler: M.urunler };
}

// TEMBEL YUKLEME: bu dosya `require` edildiginde (fikstur/mutasyon harness'i) 11 MB'lik
// katalogu OKUMAK GEREKMEZ — ve izole bir temp dizinde kopyasi kosarken orada urunler.json
// olmadigi icin ANINDA COKERDI. Katalog yalniz gercekten gerektiginde okunur.
let _URUNLER_ONBELLEK = null;
function urunleriYukle() {
  if (!_URUNLER_ONBELLEK) {
    // `gizli` kayitlar yerel korpusa GIRMEZ: index.html filtered() da, canli uc da
    // (D1 `yayinda=1`; gizli = kalici taslak) onlari gostermez — parite ayni kumeyi olcer.
    _URUNLER_ONBELLEK = JSON.parse(fs.readFileSync(URUNLER_YOLU, "utf8"))
      .filter((p) => !p.gizli);
  }
  return _URUNLER_ONBELLEK;
}

/** Gercekci sorgu havuzu: katalogun kendi kelimeleri + markalar + kategoriler + kenar durumlar. */
/**
 * @param {boolean} [sinifsiz]  YALNIZ ariza yolu: marka katlama sinifi turetilemediginde
 *   korpus ESKI EKSENLERLE kurulur. Normal kosumda VERILMEZ; verildigi hal cagiran
 *   tarafindan ACIKCA OLCULEMEDI olarak raporlanir.
 */
function sorgulariUret(hedef, urunler, sinifsiz) {
  const PRODUCTS = urunler || urunleriYukle();
  const sorgular = [];
  const ekle = (q, kat, marka) => sorgular.push({ q, kat: kat || "Tümü", marka: marka || "Tümü" });

  const markalar = [...new Set(PRODUCTS.flatMap((p) => p.marka || []))];
  const kategoriler = [...new Set(PRODUCTS.map((p) => p.kategori))];

  // Kelime sikligi (basliklardan) — musterinin yazacagi kelimeler
  const sayac = new Map();
  for (const p of PRODUCTS) {
    for (const w of norm(p.baslik || "").split(/\s+/)) {
      if (w.length >= 2) sayac.set(w, (sayac.get(w) || 0) + 1);
    }
  }
  const kelimeler = [...sayac.entries()].sort((a, b) => b[1] - a[1]).map((e) => e[0]);

  // 1) Tek kelime (sik -> nadir)
  for (const w of kelimeler.slice(0, 400)) ekle(w);
  // 2) Marka adlari (kisa marka gurultusu dahil: "opel" vb.)
  for (const m of markalar.slice(0, 150)) ekle(m);
  // 3) Kategori adlari
  for (const k of kategoriler) ekle(k);
  // 4) Cok kelimeli (marka + parca) — asil kullanim
  for (let i = 0; i < 200 && i < markalar.length * 2; i++) {
    const m = markalar[i % markalar.length];
    const w = kelimeler[(i * 7) % Math.min(kelimeler.length, 200)];
    ekle(m + " " + w);
  }
  // 5) Baslik ikilileri (gercek ifadeler)
  for (let i = 0; i < 200; i++) {
    const p = PRODUCTS[(i * 31) % PRODUCTS.length];
    const ws = (p.baslik || "").split(/\s+/).filter(Boolean);
    if (ws.length >= 2) {
      const j = i % Math.max(1, ws.length - 1);
      ekle(ws[j] + " " + ws[j + 1]);
    }
  }
  // 6) Kategori/marka filtresi + arama (FAZ 3 icin)
  for (let i = 0; i < 100; i++) {
    ekle(kelimeler[i % 60], kategoriler[i % kategoriler.length]);
    ekle(kelimeler[(i * 3) % 60], "Tümü", markalar[i % markalar.length]);
  }
  // 7) KENAR DURUMLAR — asil kirilma noktalari
  const kenar = [
    "menteşe", "MENTEŞE", "Menteşe",        // Turkce buyuk/kucuk (İ/I tuzagi)
    "ıspanak", "Işık", "İzmir", "IŞIK",     // noktali/noktasiz I
    "çğöşüâî", "ÇĞÖŞÜ",
    "a4", "x5", "e46", "s3",                // 2 harfli (trigram indeksi kullanamaz)
    "a", "b", "1",                          // tek harf
    "ring", "ing", "pel", "raket",          // ALT-DIZE (kelime basi degil) — FTS5 prefix bunu kaciririrdi
    "o-ring", "o ring",
    "%", "_", "%%", "a%b", "a_b", "100%",   // LIKE joker karakterleri
    "'", "''", "' OR 1=1 --",               // tirnak / enjeksiyon
    "audi   a4",                            // coklu bosluk
    "  bosluk  ",
    "yokboylebirsey12345",                  // sonuc yok
    "audi a4 kapi kolu klips",              // uzun cok kelimeli
  ];
  for (const q of kenar) ekle(q);

  // ── 8) MARKA KATLAMA SINIFI — SIRADAN BAGIMSIZ, KIRPILMAYAN CEKIRDEK ──────────────
  // 🔴 NEDEN AYRI (olculdu 10 Agu 2026): yukaridaki 2. ve 6. adimlar `marka=` eksenini
  // `markalar.slice(0,150)` / `markalar[i % markalar.length]` (i < 100) ile ornekler,
  // yani KATALOG SIRASINA baglidir. `markaKatla(V) !== V` olan 32 degerin indeksleri
  // 27..2571 arasinda dagilmisti; ilk 100'de YALNIZ 1 tanesi vardi. Alarm bu yuzden
  // YAPISAL OLARAK ISTIKRARSIZDI: bir urun partisi diziyi yeniden siralayinca hicbir sey
  // duzelmeden yesile donebilirdi. Sinif uyeligi burada markaKatla'dan TURER (elle liste
  // YOK, sabit sayi YOK) ve `hedef` argumaniyla KIRPILMAZ.
  // Cekirdek KONTROL degerlerini de tasir (markaKatla(V) === V): "sinif kirmizi" ile
  // "her marka degeri kirmizi" ayirt edilebilsin diye ([[beyan-edilmis-survivor]]).
  const cekirdek = sinifsiz ? [] : SINIF.cekirdekSorgular(PRODUCTS, "site").sorgular;

  // Karistir (deterministik) ve hedefe kirp
  for (let i = sorgular.length - 1; i > 0; i--) {
    const j = (i * 2654435761) % (i + 1);
    [sorgular[i], sorgular[j]] = [sorgular[j], sorgular[i]];
  }
  // 🔴 KIRPMA CEKIRDEGE DOKUNMAZ: `hedef` verilse bile sinif sorgulari DUSMEZ; hedef
  // cekirdekten kucukse sonuc cekirdek kadar olur (kapsam hizdan ONCE gelir).
  const kalan = hedef ? Math.max(0, hedef - cekirdek.length) : sorgular.length;
  return cekirdek.concat(sorgular.slice(0, kalan));
}

// Her calisma icin benzersiz — asagiya bak.
const NONCE = ortak.nonceUret();
const SAYAC = ortak.sayacYeni();

// MARKA DALI DUSUSU — YENIDEN SORMA (10 Kas 2026, KraL; BaBa Tamirci teslimi).
// OLCULEN VAKA: main SERIT B 7 kosumun 6'sinda TEST 5 KIRMIZI, her seferinde 1-2 MARKA
// sorgusu, AYNI SHA'da (6d24ff5d) 02:56Z YESIL / 13:01Z KIRMIZI. /ara sayilari yerelde
// SERBEST METIN ile hesaplanan sayiya birebir: audi 1177, hyundai 616, SMEG 4, SMART 38,
// gopro 300, Vauxhall 82 (marka dali: 1136/611/3/13/259/569). Kok: uc `araD1` marka dali
// D1 hickiriginda FAIL-OPEN serbest metne duser (pruvo-bot `markaSorguKanonu` catch ->
// null; `MARKA-ARAMA(site) DUSTU`) ve cevapta bunu belli eden alan YOK. Kusur kodda degil,
// ANLIKTIR. Hukum: marka sorgusu (`aramaPlani(q).kanon` dolu) aciklanamayan ayrisirsa YENI
// nonce ile BIR KEZ daha sorulur; ikinci cevap eslesirse sorgu GECER (satir basilir),
// eslesmezse ILK hukum (KIRMIZI) aynen kalir. Kalici kirilma iki kez ayrisir -> maskelenmez.
const MARKA_DUSUS_BEKLE_MS = 3000;
const markaDusus = { yeniden: 0, eslesti: 0 };

async function araSor({ q, kat, marka }, nonce) {
  const u = new URL(UC);
  u.searchParams.set("q", q);
  u.searchParams.set("limit", String(LIMIT));
  if (kat !== "Tümü") u.searchParams.set("kategori", kat);
  if (marka !== "Tümü") u.searchParams.set("marka", marka);
  // ONBELLEK KIRICI — SART. /ara "cache-control: public, max-age=60" ile doner; Cloudflare
  // edge'i ISTEK'teki "cache-control: no-cache"i YOK SAYAR (asagidaki header tek basina
  // ISE YARAMIYOR). Bu olmadan test Worker'i degil CDN'i olcer — bozuk bir surum, 60 sn
  // once onbellege girmis DOGRU cevapla YESIL yanabilir. FAZ 2'de yasandi (15 Tem),
  // ayni hata bu dosyada da vardi; ayni cozum.
  u.searchParams.set("_nonce", nonce || NONCE);
  // UA: Cloudflare WAF varsayilan urllib/requests UA'sina 403 verir; 403/429 "ayrisma"
  // DEGIL "olculemedi" olarak yukari atilir (ortak.WafHatasi).
  const { govde } = await ortak.canliGetir(u.toString(), SAYAC, ortak.DENEME);
  if (govde && govde.hata) throw new Error(govde.hata);
  return govde;
}

// Referans fonksiyonlari DISA VER: kabul fikstur'u (tools/parite-fikstur.js) sahte "D1"
// ucunu BU fonksiyonlarla kurar. Elle kopya olsaydi fikstur zamanla ESKI davranisi
// dogrulamaya devam ederdi. `require.main` kapisi: import etmek testi KOSTURMAZ.
module.exports = {
  norm, aramaKok, haystack, filtered, sorgulariUret, urunleriYukle,
  ucEtiketiTuret, KOK, LIMIT, kodSenkronMu, farkUrunuKur, anaUrunKopyasi, baslikUrunuKur,
  veriSenkronMu, mainVeriYukle, veriKapisiDurumu,
};

if (require.main === module) (async () => {
  // ── MARKA ADI SORGUSU EKSENI — SITE YUZEYI (opsiyonel, VARSAYILAN KAPALI) ─────────
  // 🔴 NEDEN AYRI BAYRAK: yukaridaki referans filtered() BILEREK eski (serbest metin)
  // halindedir, yani BU testin yesili marka sorgusunda site==uc DEMEK DEGILDIR. Marka
  // ekseni o boslugu kapatir ve BUGUN (uc gecmeden once) KIRMIZI yanar — bu beklenendir.
  // Bu yuzden varsayilan kosuma GIRMEZ ve bloklayan seride DEGILDIR; gecis indikten sonra
  // baglanmasi MIMAR karariddir. Govde TEK: tools/parite-marka-ekseni.js (ikinci kopya YOK).
  //   node tools/parite-test.js --marka-ekseni [--ornek=N]
  if (process.argv.includes("--marka-ekseni")) {
    return process.exit(await require("./parite-marka-ekseni.js").calistirCLI({ yuzey: "site" }));
  }

  const t0 = Date.now();
  const OLCULEMEDI = [];
  const bitir = (kod) => process.exit(kod);
  // ── REFERANS KURULUMU: HICBIR SEY OLCULMEDEN once ([[hukum-yanlis-birimde]]) ──
  // Referans index.html'den turer; capa tutmazsa (blok yeniden adlandi / cip indeksi
  // uretilemedi) hata sorgu URETIMINDE ya da dongude patlar ve kosum "ayrisma buldu"
  // (cikis 1) ya da ham cokme gibi gorunurdu — halbuki hicbir sey OLCULMEMISTIR.
  // Ariza KENDI biriminde, OLCULEMEDI (cikis 3) olarak raporlanir.
  // 🔴 SIRA ONEMLI: sorgulariUret() norm() cagirir, norm() referansa gider. Bu blok
  // sorgu uretiminden SONRAYA alinirsa fail-closed yol yeniden cikis 1'e duser.
  try {
    ref();
  } catch (e) {
    OLCULEMEDI.push("site arama referansi KURULAMADI (" + (e && e.message) +
      ") -> 0 sorgu olculdu");
    console.log("⚪ " + OLCULEMEDI[0]);
    return bitir(ortak.sonucYaz({
      etiket: UC_ETIKETI, gecti: 0, atlandi: 0, hatalar: [], onKosul: null,
      sayac: SAYAC, sn: ((Date.now() - t0) / 1000).toFixed(1),
      fazlaKume: null, olculemedi: OLCULEMEDI,
    }));
  }

  const PRODUCTS = urunleriYukle();
  const YEREL_IDLER = [...new Set(PRODUCTS.map((p) => p.id))];
  const YEREL_ID_KUME = new Set(YEREL_IDLER);
  const hedef = parseInt(process.argv[2] || "", 10);
  // Sinif cekirdegi (marka katlama) turetilemezse kosum ESKI EKSENLERLE surer ve bu
  // ACIKCA OLCULEMEDI olur — `return` YOK, cunku on-kosul KIRMIZISI ariza yuzunden
  // silinmemeli (1 > 3 > 0). Korpusun sinifi tasidigi AYRI kapida (parite-kapsam-test.js)
  // ag olmadan olculur.
  let sorgular;
  try {
    sorgular = sorgulariUret(Number.isFinite(hedef) ? hedef : 0, PRODUCTS);
  } catch (e) {
    OLCULEMEDI.push("marka katlama sinifi TURETILEMEDI (" + (e && e.message) +
      ") -> `marka=` sinif ekseni OLCULMEDI");
    console.log("⚪ " + OLCULEMEDI[OLCULEMEDI.length - 1]);
    sorgular = sorgulariUret(Number.isFinite(hedef) ? hedef : 0, PRODUCTS, true);
  }
  console.log("Parite testi: %d sorgu | %d urun (%s) | uc: %s",
    sorgular.length, PRODUCTS.length, URUNLER_YOLU, UC);
  console.log("MARKA KATLAMA SINIFI: `marka=` ekseninde %d sorgu (uyelik markaKatla'dan " +
    "TURER, elle liste YOK)", sorgular.filter((s) => s.marka !== "Tümü").length);
  // TAVAN katalogdan TURER (sabit degil) -> tek kaynak: ortak.supurmeTavani.
  console.log("ISTEK BUTCESI: sorgu(%d) + on-kosul(1) [+ sayilar ayriysa supurme " +
    "min(ceil(%d/%d), tavan %d) = %d parti] | zaman asimi %d ms/istek, deneme %d\n",
    sorgular.length, YEREL_IDLER.length, ortak.IDS_PARTI,
    ortak.supurmeTavani(YEREL_IDLER.length),
    Math.min(Math.ceil(YEREL_IDLER.length / ortak.IDS_PARTI),
      ortak.supurmeTavani(YEREL_IDLER.length)),
    ortak.ZAMAN_ASIMI_MS, ortak.DENEME);

  // Sessiz baypas olmasin: test-only env verildiyse HEM stdout HEM stderr'e (A15).
  const fikstur = ortak.fiksturNotu();
  if (fikstur) {
    console.log("⚠️ " + fikstur);
    console.error("⚠️ " + fikstur);
    OLCULEMEDI.push(fikstur);
  }

  // ── ON-KOSUL: checkout katalogu CANLI ile ayni mi? (gurultu imzasini ayirmak icin) ──
  let onKosul;
  try {
    onKosul = await ortak.onKosulOlc({ uc: UC, yerelIdler: YEREL_IDLER, sayac: SAYAC, nonce: NONCE });
  } catch (e) {
    if (e && e.olcum) {
      // Duvar/ariza on-kosulda: hicbir sorgu OLCULMEDI -> hatalar bos, karar yine
      // TEK noktada verilir (kirmizi bulunsaydi 1 olurdu).
      OLCULEMEDI.push(ortak.olcumNotu(e, UC_ETIKETI));
      OLCULEMEDI.push("on-kosul basarisiz -> 0/" + sorgular.length + " sorgu olculdu");
      return bitir(ortak.sonucYaz({
        etiket: UC_ETIKETI, gecti: 0, atlandi: 0, hatalar: [], onKosul: null,
        sayac: SAYAC, sn: ((Date.now() - t0) / 1000).toFixed(1),
        fazlaKume: null, olculemedi: OLCULEMEDI,
      }));
    }
    throw e;
  }
  for (const n of onKosul.notlar) console.log("  " + n);
  if (onKosul.kirmizi) {
    console.log("\nSONUC: PARITE YOK ❌ — %s", onKosul.kirmizi);
    console.log("   (Bu yon katalog farkiyla ACIKLANAMAZ: site gosterir, Ege GOREMEZ.)");
    console.log("canli istek: %d", SAYAC.istek);
    return bitir(ortak.CIKIS_KIRMIZI);
  }

  // ── SUPURME TAVANI: kanit uretilemedi -> ACIK OLCULEMEDI, sorgu OLCULMEZ ───────────
  // 🔴 SIRA: on-kosul KIRMIZISI yukarida dondu (1 > 3 > 0). Buradaki durus, katalog
  // farkiyla aciklanabilir sapmalari DAYANAKSIZ kirmiziya cevirmemek icindir.
  if (onKosul.durdu) {
    OLCULEMEDI.push((/sebep=yayin-kuyrugu/.test(onKosul.durdu) ? "yayin kuyrugu" :
      "supurme tavani") + " -> 0/" + sorgular.length + " sorgu olculdu");
    return bitir(ortak.sonucYaz({
      etiket: UC_ETIKETI, gecti: 0, atlandi: 0, hatalar: [], onKosul,
      sayac: SAYAC, sn: ((Date.now() - t0) / 1000).toFixed(1),
      fazlaKume: null, olculemedi: OLCULEMEDI,
    }));
  }

  let gecti = 0, atlandi = 0;
  const hatalar = [];
  const kodSenkron = [];
  // KOD-SENKRON referansi TEMBEL: yalniz ilk ACIKLANAMAYAN ayrismada kurulur. Fikstur
  // modunda KAPALI (fikstur kendi sahte ucunu kurar; ikinci referans onu olcmez).
  let _ana, _fark = [], _baslikFark = [];
  function anaRef() {
    if (_ana === undefined) {
      const A = fikstur ? { hata: "fikstur modu" } : REFERANS.anaReferans();
      _ana = A.ref || null;
      _fark = A.fark || [];
      _baslikFark = A.baslikFark || [];
      console.log("  KOD-SENKRON referansi: %s", A.ref ? "origin/main index.html KURULDU, " +
        "TANINMIS farki " + _fark.length + " [" + _fark.join(", ") + "] · BASLIK_KOLU farki " +
        _baslikFark.length + " [" + _baslikFark.join(", ") + "]" :
        A.ayni ? "TANINMIS farki BOS (sinif BOS)" : "KAPALI — " + A.hata +
        " (ayrismalar KIRMIZI kalir)");
    }
    return _ana;
  }
  let _anaUrunler = null;
  const anaUrunleri = () => (_anaUrunler = _anaUrunler || anaUrunKopyasi(PRODUCTS));
  let _baslikUrunu = null;
  const baslikUrunu = () => (_baslikUrunu = _baslikUrunu || baslikUrunuKur(
    new Map(PRODUCTS.map((p) => [p.id, p])), new Map(anaUrunleri().map((p) => [p.id, p])),
    ref(), anaRef(), _baslikFark));
  let _farkUrunu = null;
  function farkUrunu() {
    if (!_farkUrunu) {
      _farkUrunu = farkUrunuKur(new Map(PRODUCTS.map((p) => [p.id, p])),
        SINIF.markaSinifi(PRODUCTS).markaKanon, (anaRef() || {}).markaKanon, _baslikFark);
    }
    return _farkUrunu;
  }
  const fazlaKume = new Set();
  let sirada = 0;
  let olcumArizasi = null;

  // ── VERİ-SENKRON REFERANSI (3 Ara 2026) ───────────────────────────────────────
  // Uç cevabının main VERİSİYLE (dal arama koduyla) kurulan referansa BİREBİR olup
  // olmadığını ve farkın her ürününü veri farkının açıklayıp açıklamadığını ölçer.
  // Kapı kapalıysa (arama kodu farklı / main verisi okunamadı) sınıf DEVRE DIŞI → ayrışma
  // KIRMIZI kalır (fail-closed).
  const veriSenkron = [];
  let _veriKapisi = null;
  const veriKapisi = () => (_veriKapisi = _veriKapisi || veriKapisiDurumu());
  let _mainUrunler = null, _mainHarita = null, _dalHarita = null, _mainIdKume = null;
  function veriSenkronSinifi(k, s, g, bekIds) {
    try {
      const kap = veriKapisi();
      if (!kap.acik) return null;
      if (!_mainUrunler) {
        _mainUrunler = kap.urunler;
        _mainHarita = new Map(_mainUrunler.map((p) => [p.id, p]));
        _mainIdKume = new Set(_mainUrunler.map((p) => p.id));
        _dalHarita = new Map(PRODUCTS.map((p) => [p.id, p]));
      }
      // Marka-cip ekseni: main verisi için DALIN marka kanonu kullanılır (kanon DAL
      // kataloğundan türer; main'e ÖZGÜ kanon haritası üretmek 32 MB'lık katalogu diske
      // YAZMAYI gerektirirdi — diskte iz bırakma yasağı). Main'e özgü bir ürün kanonda
      // yoksa referans onu TUTMAZ → ① tutmaz → sınıf KAPALI (KIRMIZI). Bu yön güvenli.
      const uye = SINIF.uyeMiKur(ref(), SINIF.markaSinifi(PRODUCTS).markaKanon);
      const bekMainIds = filtered(_mainUrunler, s.q, s.kat, s.marka, ref(), uye)
        .map((p) => p.id);
      const kAnaVeri = ortak.siniflandir({
        bekIds: bekMainIds,
        alinan: (g.urunler || []).map((u) => u.id),
        toplam: g.toplam,
        limit: LIMIT,
        yerelIdKume: _mainIdKume,
        gecikmeModu: onKosul.gecikmeModu,
        taslakKume: onKosul.taslakIdler,
      });
      if (process.env.PARITE_VS_TANI === "1") {
        console.log("  VS-TANI q=%j kat=%j marka=%j dal=%d main=%d anaSinif=%s dalIds=%s mainIds=%s",
          s.q, s.kat, s.marka, bekIds.length, bekMainIds.length, kAnaVeri.sinif,
          bekIds.slice(0, 6).join(","), bekMainIds.slice(0, 6).join(","));
      }
      if (!veriSenkronMu({ sinif: k.sinif, anaVeriSinif: kAnaVeri.sinif,
        bekIds, bekMainIds, dalHarita: _dalHarita, mainHarita: _mainHarita,
        haystackAl: (p) => ref().haystack(p) })) return null;
      return { dal: bekIds.length, main: bekMainIds.length };
    } catch (e) {
      if (process.env.PARITE_VS_TANI === "1") {
        console.log("  VS-TANI HATA: %s", (e && e.stack ? e.stack : e));
      }
      return null;   // ölçülemedi -> sınıf kapalı -> ayrışma KIRMIZI kalır
    }
  }
  // Pencere ucun ilan ettigi toplami KAPSAMAYAN sorgu sayisi: o sorgularda pencere
  // disindaki yerel id'ler OLCULMEDI -> nihai metin kesin hukum BASMAZ (durustluk kapisi).
  let olculemeyenPencere = 0;

  async function isci() {
    while (sirada < sorgular.length && !olcumArizasi) {
      const s = sorgular[sirada++];
      // Referans: sitenin BUGUNKU sonucu
      const bek = filtered(PRODUCTS, s.q, s.kat, s.marka);
      const bekIds = bek.map((p) => p.id);

      // /ara boş sorgu + filtresiz durumu bilerek reddediyor (tum katalogu dokmemek icin)
      if (!s.q.trim() && s.kat === "Tümü" && s.marka === "Tümü") { atlandi++; continue; }

      let g;
      try { g = await araSor(s); } catch (e) {
        // OLCUM ARIZASI (WAF/429/zaman asimi/tavan) ayrisma DEGIL -> kosumu durdur,
        // ama BULUNMUS kirmizilar silinmez: karar sonucYaz'da verilir.
        if (e && e.olcum) { olcumArizasi = olcumArizasi || e; return; }
        hatalar.push({ ...s, sinif: ortak.SINIF_ACIKLANAMAYAN, sebep: "istek hatasi: " + e.message });
        continue;
      }

      const sinifla = (cevap) => ortak.siniflandir({
        bekIds,
        alinan: (cevap.urunler || []).map((u) => u.id),
        toplam: cevap.toplam,
        limit: LIMIT,
        yerelIdKume: YEREL_ID_KUME,
        gecikmeModu: onKosul.gecikmeModu,
        // Kanitlanmis TASLAK (D1'de VAR, yayinda=0) id'ler yerel beklentiden DUSULUR:
        // uc onlari BILEREK gizler, aranabilirlikleri olculebilir bir sey degildir.
        taslakKume: onKosul.taslakIdler,
      });
      let k = sinifla(g);
      // MARKA DALI DUSUSU: tek yeniden sorma (gerekce: MARKA_DUSUS_BEKLE_MS ustundeki blok).
      if (k.sinif === ortak.SINIF_ACIKLANAMAYAN && ref().aramaPlani(s.q).kanon) {
        markaDusus.yeniden++;
        if (!fikstur) await new Promise((r) => setTimeout(r, MARKA_DUSUS_BEKLE_MS));
        let g2 = null;
        try { g2 = await araSor(s, NONCE + "y"); } catch (e) {
          // Ariza ILK hukmu SILMEZ: kosum durur ama bu sorgunun kirmizisi asagida yazilir.
          if (e && e.olcum) olcumArizasi = olcumArizasi || e;
        }
        const k2 = g2 ? sinifla(g2) : null;
        console.log("  MARKA_DUSUS_YENIDEN q=%j kat=%j marka=%j ilk=%s yeniden=%s -> %s", s.q,
          s.kat, s.marka, g.toplam, g2 ? g2.toplam : "OLCULEMEDI",
          k2 && k2.sinif === ortak.SINIF_GECTI ? "ESLESTI (anlik dusus)" : "ESLESMEDI (ilk hukum kalir)");
        if (k2 && k2.sinif === ortak.SINIF_GECTI) { markaDusus.eslesti++; g = g2; k = k2; }
      }
      for (const id of k.fazla) fazlaKume.add(id);
      if (!k.kesin) olculemeyenPencere++;
      if (k.sinif === ortak.SINIF_GECTI) { gecti++; continue; }
      const markaCip = s.marka !== "Tümü";
      if (k.sinif === ortak.SINIF_ACIKLANAMAYAN && anaRef() &&
        (!markaCip || anaRef().markaKanon)) {
        // Marka-cip: main sitesinin cip yuklemi main kanonuyla (ayni index.html evreni).
        const anaUye = markaCip ? SINIF.uyeMiKur(anaRef(), anaRef().markaKanon) : null;
        const bekAnaIds = filtered(anaUrunleri(), s.q, s.kat, s.marka, anaRef(), anaUye)
          .map((p) => p.id);
        const kAna = ortak.siniflandir({
          bekIds: bekAnaIds,
          alinan: (g.urunler || []).map((u) => u.id),
          toplam: g.toplam,
          limit: LIMIT,
          yerelIdKume: YEREL_ID_KUME,
          gecikmeModu: onKosul.gecikmeModu,
          taslakKume: onKosul.taslakIdler,
        });
        if (kodSenkronMu({ sinif: k.sinif, anaSinif: kAna.sinif, bekIds, bekAnaIds,
          kanonDal: ref().aramaPlani(s.q).kanon, kanonAna: anaRef().aramaPlani(s.q).kanon,
          fark: _fark, baslikFark: _baslikFark, markaCip,
          farkUrunuMu: markaCip ? farkUrunu() : null,
          baslikUrunuMu: (!markaCip && _baslikFark.length) ? baslikUrunu() : null })) {
          kodSenkron.push({ ...s, dal: bekIds.length, ana: bekAnaIds.length, uc: g.toplam });
          continue;
        }
        // TANI (yalniz PARITE_KS_TANI=1): KOD-SENKRON'un NEDEN reddettigini adiyla bas.
        if (process.env.PARITE_KS_TANI === "1") {
          const A1 = new Set(bekIds), B1 = new Set(bekAnaIds);
          const sim = bekIds.filter((id) => !B1.has(id)).concat(bekAnaIds.filter((id) => !A1.has(id)));
          const fu = markaCip ? farkUrunu() : baslikUrunu();
          const red = sim.filter((id) => !fu(id, new Set(_fark)));
          console.log("  TANI q=%j marka=%j anaSinif=%s dal=%d main=%d uc=%s kanon dal=%j ana=%j " +
            "simetrik=%d fark-disi=%d ilk=%j", s.q, s.marka, kAna.sinif, bekIds.length,
            bekAnaIds.length, g.toplam, ref().aramaPlani(s.q).kanon, anaRef().aramaPlani(s.q).kanon,
            sim.length, red.length, red.slice(0, 5));
        }
      }
      // ── VERİ-SENKRON: dal VERİSİ ilerideyse ayrışma "açıklanamayan" değildir ──────
      if (k.sinif === ortak.SINIF_ACIKLANAMAYAN) {
        const vs = veriSenkronSinifi(k, s, g, bekIds);
        if (vs) {
          veriSenkron.push({ ...s, dal: vs.dal, main: vs.main, uc: g.toplam });
          continue;
        }
      }
      hatalar.push({ ...s, sinif: k.sinif, sebep: k.sebep });
    }
  }

  await Promise.all(Array.from({ length: ESZAMANLI }, isci));
  const sn = ((Date.now() - t0) / 1000).toFixed(1);

  // 🔴 KOK SEBEP ONARIMI: ariza BURADA cikis vermez, yalnizca NOT olur. Karar
  // hatalar[] degerlendirildikten SONRA sonucYaz()'da verilir (1 > 3 > 0).
  if (olcumArizasi) {
    OLCULEMEDI.push(ortak.olcumNotu(olcumArizasi, UC_ETIKETI));
    OLCULEMEDI.push("kosum ERKEN DURDU: " + (gecti + hatalar.length + atlandi) + "/" +
      sorgular.length + " sorgu olculdu");
  }

  if (kodSenkron.length) {
    console.log("\nKOD-SENKRON (%d sorgu) — uc cevabi origin/main sitesiyle BIREBIR, dal sitesi " +
      "ileride (D1 marka_arama merge build'inde yenilenir):", kodSenkron.length);
    for (const h of kodSenkron.slice(0, 25)) {
      console.log("  q=%j kat=%j marka=%j -> dal=%d main=%d uc=%s", h.q, h.kat, h.marka, h.dal,
        h.ana, h.uc);
    }
    OLCULEMEDI.push("KOD-SENKRON: " + kodSenkron.length + " sorgu yalniz dal index.html " +
      "arama semantigiyle ayrisiyor (uc = origin/main sitesi) -> parite BELGELENMEDI " +
      "sebep=kod-senkron kapanis=deploy-nobeti");
  }

  console.log("MARKA_DUSUS_YENIDEN=%d eslesti=%d", markaDusus.yeniden, markaDusus.eslesti);

  if (veriSenkron.length) {
    console.log("\nVERİ-SENKRON (%d sorgu) — uç cevabı origin/main VERİSİYLE birebir " +
      "(dal verisi ileride, D1 merge build'inde yenilenir):", veriSenkron.length);
    for (const h of veriSenkron.slice(0, 25)) {
      console.log("  q=%j kat=%j marka=%j -> dal=%d main=%d uc=%s", h.q, h.kat, h.marka,
        h.dal, h.main, h.uc);
    }
    OLCULEMEDI.push("VERİ-SENKRON: " + veriSenkron.length + " sorgu yalnız dal VERİSİ ile " +
      "ayrışıyor (uç = origin/main verisi) -> parite BELGELENMEDİ sebep=veri-senkron " +
      "kapanis=deploy-nobeti");
  }

  // Aciklama GORULEN fazlaligi tasiyabiliyor mu? Tasimiyorsa (yetim satir) COKER -> KIRMIZI.
  const t = ortak.fazlalikTeshis(fazlaKume, onKosul.acik);
  if (t.kirmizi) {
    hatalar.push({ q: "(kosum geneli)", kat: "-", marka: "-",
      sinif: ortak.SINIF_ACIKLANAMAYAN, sebep: t.kirmizi });
  }

  const kod = ortak.sonucYaz({
    etiket: UC_ETIKETI, gecti, atlandi, hatalar, onKosul, sayac: SAYAC, sn, fazlaKume,
    olculemedi: OLCULEMEDI, olculemeyenPencere, veriSenkron: veriSenkron.length,
  });
  if (kod === ortak.CIKIS_GECTI) {
    console.log("\nSONUC: BIREBIR PARITE ✅ (%d sorgu, %s ile ayni)", gecti, UC_ETIKETI);
  } else if (kod === ortak.CIKIS_OLCULEMEDI && !hatalar.length && !OLCULEMEDI.length) {
    console.log("\n(hicbir ayrisim yok)");
  }
  if (kod === ortak.CIKIS_OLCULEMEDI && fikstur && !hatalar.length) {
    // Fikstur modunda "yesil" karsiligi: ayrisim SAYISI sifir. Cikis yine 3.
    console.log("\nFIKSTUR: BIREBIR ESLESTI (%d sorgu) — cikis 0 VERILMEZ (fikstur modu)", gecti);
  }
  return bitir(kod);
})();
