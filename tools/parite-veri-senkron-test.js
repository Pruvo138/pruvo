#!/usr/bin/env node
"use strict";
/**
 * VERİ-SENKRON SINIFI KABUL TESTİ (3 Ara 2026, KraL) — AGSIZ, canlıya 0 istek.
 *
 * ÖLÇER: tools/parite-test.js `veriSenkronMu` hükmü + dal↔main VERİ farkı kapısı
 * (main referansı `ayni` DEĞİLSE / main verisi okunamıyorsa kapı KAPALI → ayrışma
 * KIRMIZI kalır). Sınıfın gerekçesi parite-test.js "VERİ-SENKRON SINIFI" başlığında
 * (ikinci kez YAZILMAZ).
 *
 *   VS1  metni değişen ürün            -> sınıf (çıkış 3, sebep=veri-senkron)
 *   VS2  fark-dışı ürün (metni aynı)   -> sınıf KAPALI -> ayrışma KIRMIZI kalır (1)
 *   VS3  uç main verisiyle uyuşmuyor   -> sınıf KAPALI -> KIRMIZI (1)
 *   VS4  boş fark + sıra farkı         -> sınıf KAPALI -> KIRMIZI (1)
 *   VS5  silinen ürün (main'de var)    -> sınıf (çıkış 3, sebep=veri-senkron)
 *   VS6  arama kodu da farklı          -> sınıf KAPALI -> KIRMIZI (1)
 *   VS7  main verisi okunamıyor        -> sınıf KAPALI -> KIRMIZI (1)
 *
 *   VM1  ③ metin kontrolü `true`      -> VS2 yakalar
 *   VM2  ① kaldırıldı                 -> VS3 yakalar
 *   VM3  ④ kaldırıldı                 -> VS4 yakalar
 *   VM4  kod-farkı kapısı kaldırıldı  -> VS6 yakalar
 *
 * NASIL: yerel HTTP sunucusu sahte bir "D1 /ara + /katalog" ucu kurar; sahte ucun
 * katalogu MAIN verisidir (D1 main verisini taşır), checkout (dal) katalogu ise
 * SENARYO'nun dal verisidir. Arama kodu TEK kaynaktan gelir (index.html'den ayıklanan
 * referans). AĞ: canlıya 0 istek (yalnız 127.0.0.1).
 *
 * 🔴 VS2 NEDEN BİRİM (SAF) KABUL? Simetrik farkta "fark-dışı" (iki katalogda da var,
 * aranabilir metni AYNI) bir ürün, arama kodu aynıyken END-TO-END olarak ÜRETİLEMEZ:
 * aynı kod + aynı metin -> aynı üyelik -> ürün zaten simetrik farkta OLMAZ. Bu yüzden
 * ③ kuralı BİRİM düzeyinde ölçülür (VS2), ①②④ ise uçtan uca (VS1/VS3/VS4/VS5).
 *
 * rc=0 hepsi geçti · rc=1 bir iddia düştü.
 */

const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const http = require("node:http");
const { spawn, spawnSync } = require("node:child_process");

const KOK = path.dirname(__dirname);
const TOOLS = __dirname;
// Test-only: ölçülecek parite-test.js yolu (önce-kırmızı kanıtı için ESKİ sürüm verilir).
const MODUL = process.env.PARITE_VS_MODUL || path.join(TOOLS, "parite-test.js");
const TUMU = "Tümü";

// ── SENTETİK KATALOG ────────────────────────────────────────────────────────────
// ⚠️ SÖZLÜK 90+ AYRI KELİME: sorgu üreticileri `kelimeler[i % 90]` gibi indeksler
// kullanır; sözlük küçükse `undefined` sorgu üretir ve test ÇÖKER.
const MARKALAR = ["Audi", "Volvo", "Bmw"];
const KATEGORILER = ["Otomobil", "Marin", "Tamirat"];
const PARCALAR = ["conta", "braket", "pervane", "klips"];
const SIFATLAR = ["ön", "arka", "sağ", "sol", "üst"];
const ADET = 100;

function katalogUret() {
  const liste = [];
  for (let i = 0; i < ADET; i++) {
    const marka = MARKALAR[i % MARKALAR.length];
    const parca = PARCALAR[i % PARCALAR.length];
    const sifat = SIFATLAR[i % SIFATLAR.length];
    const model = "vsword" + String(i).padStart(3, "0");   // BENZERSİZ kelime (3 hane)
    liste.push({
      id: "b-" + i,
      kategori: KATEGORILER[i % KATEGORILER.length],
      marka: [marka],
      baslik: marka + " " + model + " " + sifat + " " + parca + " tutucu",
      aciklama: "Özel üretim " + parca + " parçası " + model + ". Yaklaşık dış ölçüler: " +
        (20 + i) + " x " + (30 + i) + " x " + (10 + i) + " mm.",
      fiyat: (100 + i) + " TL",
      gorseller: [],
    });
  }
  return liste;
}
// SORGULAR: "vsword007" bir BAŞLIK kelimesidir (ürün 7'nin başlığında) -> sorgu havuzunda
// vardır. Ürün 3'ün AÇIKLAMASI bu kelimeyi taşır/taşımaz -> aranabilir metin farkı.
const TOKEN = "vsword007";
const U3 = 3, U7 = 7;

/** Ürün 3'ün açıklamasına TOKEN ekle (DAL'da var, main'de yok → dal bulur, D1 bulamaz). */
function dalMetinli(katalog) {
  const k = katalog.map((p) => Object.assign({}, p));
  k[U3].aciklama = k[U3].aciklama + " " + TOKEN + " ek metin";
  return k;
}
/** Ürün 3'ün açıklaması her iki tarafta da TOKEN'ı taşır (metin aynı). */
function herIkiTaraftaToken(katalog) {
  const k = katalog.map((p) => Object.assign({}, p));
  k[U3].aciklama = k[U3].aciklama + " " + TOKEN + " ek metin";
  return k;
}

/** SORGUNUN eşleştiği ek ürün (başlığında TOKEN). */
function eslesenUrun(id) {
  return {
    id: id, kategori: "Otomobil", marka: ["Audi"],
    baslik: "Audi " + TOKEN + " ek parça", aciklama: "Ana üretimden kalan parça.",
    fiyat: "150 TL", gorseller: [],
  };
}

// ── GEÇİCİ AĞAÇ (dal çalışma ağacı + origin/main deposu) ─────────────────────────
const TMP_ONCE = fs.readdirSync(os.tmpdir());

function git(kok, args) {
  return spawnSync("git", ["-C", kok].concat(args),
    { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
}

/**
 * Ağaç kurar: index.html (dal'ınki) · urunler.json (dal verisi) · main-urunler.json
 * (D1'nin taşıdığı main verisi) · tools/ (cip-indeks.py + import'ları, sembol) ·
 * git deposu: origin/main = main durumu.
 */
function agacKur(senaryo) {
  const dizin = fs.mkdtempSync(path.join(os.tmpdir(), "parite-veri-senkron-"));
  const kok = path.join(dizin, "kok");
  fs.mkdirSync(kok);
  const dalIndex = fs.readFileSync(path.join(KOK, "index.html"), "utf8");
  const mainIndex = senaryo.kodFarkli
    ? dalIndex.replace(/var TANINMIS_MARKALAR = \[([\s\S]*?)\];/,
      (m, ic) => "var TANINMIS_MARKALAR = [" + ic + ", \"VS6Marka\"];")
    : dalIndex;
  fs.writeFileSync(path.join(kok, "index.html"), dalIndex);
  fs.writeFileSync(path.join(kok, "urunler.json"), JSON.stringify(senaryo.dal));
  fs.writeFileSync(path.join(kok, "main-urunler.json"), JSON.stringify(senaryo.main));
  // tools/: cip-indeks.py + import'ları sembol (gerçek dosya değil — sembol de yeter:
  // python sembolü çözer, git ise sembolü sembol olarak arşivler).
  const toolsDir = path.join(kok, "tools");
  fs.mkdirSync(toolsDir);
  for (const ad of ["cip-indeks.py", "model_kanon.py", "marka_model_build.py",
    "marka-kanon-uret.py", "d1-sync.py", "arama.py", "git_ortami.py",
    "uzlastirici_karantina.py"]) {
    const kaynak = path.join(TOOLS, ad);
    if (fs.existsSync(kaynak)) fs.symlinkSync(kaynak, path.join(toolsDir, ad));
  }
  // git deposu: origin/main = main durumu
  git(kok, ["init", "-q"]);
  git(kok, ["config", "user.email", "veri-senkron-test@localhost"]);
  git(kok, ["config", "user.name", "veri-senkron-test"]);
  git(kok, ["config", "commit.gpgsign", "false"]);
  fs.writeFileSync(path.join(kok, "index.html"), mainIndex);
  fs.writeFileSync(path.join(kok, "urunler.json"),
    senaryo.mainVeriBozuk ? "{ BOZUK JSON" : JSON.stringify(senaryo.main));
  git(kok, ["add", "-A"]);
  git(kok, ["commit", "-q", "-m", "main verisi"]);
  git(kok, ["update-ref", "refs/remotes/origin/main", "HEAD"]);
  // çalışma ağacı = DAL durumu
  fs.writeFileSync(path.join(kok, "index.html"), dalIndex);
  fs.writeFileSync(path.join(kok, "urunler.json"), JSON.stringify(senaryo.dal));
  return { dizin, kok };
}

/** MUTANT kopyası: parite-test.js'in mutasyonlu sürümü + kardeş dosyalar (sembol). */
function mutantKur(kok, mutasyon) {
  const dizin = path.join(kok, "mutant");
  fs.mkdirSync(dizin);
  let kaynak = fs.readFileSync(MODUL, "utf8");
  const uygulandi = mutasyon(kaynak);
  if (!uygulandi.ok) throw new Error("mutasyon uygulanamadı: " + mutasyon.ad);
  fs.writeFileSync(path.join(dizin, "parite-test.js"), uygulandi.kaynak);
  for (const ad of ["parite-ortak.js", "index-arama-referansi.js", "parite-marka-sinifi.js"]) {
    fs.symlinkSync(path.join(TOOLS, ad), path.join(dizin, ad));
  }
  return path.join(dizin, "parite-test.js");
}

// ── SAHTE "D1" UCU ─────────────────────────────────────────────────────────────
const REF = require("./parite-test.js");   // referans fonksiyonları (norm/haystack/filtered)

function sunucuKur(canli, opts) {
  const o = opts || {};
  const idHarita = new Map(canli.map((p) => [p.id, p]));
  const sunucu = http.createServer((req, res) => {
    const u = new URL(req.url, "http://127.0.0.1");
    const gonder = (obj) => {
      res.writeHead(200, { "content-type": "application/json; charset=utf-8" });
      res.end(JSON.stringify(obj));
    };
    if (u.pathname === "/katalog") {
      const ham = (u.searchParams.get("ids") || "").split(",").map((s) => s.trim()).filter(Boolean);
      if (ham.length) {
        const bulunan = ham.slice(0, 100).map((i) => idHarita.get(i)).filter(Boolean);
        return gonder({ toplam: bulunan.length, urunler: bulunan.map((p) => ({ id: p.id })) });
      }
      return gonder({ toplam: canli.length, sayfa: 1, urunler: [] });
    }
    if (u.pathname === "/ara") {
      const q = u.searchParams.get("q") || "";
      const kat = u.searchParams.get("kategori") || TUMU;
      const marka = u.searchParams.get("marka") || TUMU;
      let limit = parseInt(u.searchParams.get("limit") || "", 10);
      if (!Number.isFinite(limit) || limit < 1) limit = 20;
      let hepsi = REF.filtered(canli, q, kat, marka);
      if (o.hayalet && q === o.hayalet.q) hepsi = hepsi.concat([{ id: o.hayalet.id }]);
      return gonder({ toplam: hepsi.length, urunler: hepsi.slice(0, limit).map((p) => ({ id: p.id })) });
    }
    return gonder({ hata: "bilinmeyen yol" });
  });
  return new Promise((cozul) => {
    sunucu.listen(0, "127.0.0.1", () => cozul({
      port: sunucu.address().port,
      kapat() {
        try { if (typeof sunucu.closeAllConnections === "function") sunucu.closeAllConnections(); }
        catch (e) { /* yoksay */ }
        sunucu.close();
      },
    }));
  });
}

// ── ÇOCUK KOŞUM ────────────────────────────────────────────────────────────────
const COCUK_SURE_SINIRI_MS = 180000;

function kosumCalistir(kok, port, modulYolu) {
  return new Promise((cozul) => {
    const c = spawn(process.execPath, [modulYolu || MODUL], {
      env: Object.assign({}, process.env, {
        ARA_UC: "http://127.0.0.1:" + port + "/ara",
        PARITE_URUNLER: path.join(kok, "urunler.json"),
        PARITE_INDEX_KOK: kok,
        PARITE_KOD_SENKRON_REF: "origin/main",
      }),
      cwd: os.tmpdir(),
    });
    let cikti = "", hata = "", bitti = false;
    const zamanlayici = setTimeout(() => {
      if (bitti) return;
      cikti += "\n🔴 SÜRE SINIRI: çocuk süreç ÖLDÜRÜLDÜ\n";
      try { c.kill("SIGKILL"); } catch (e) { /* yoksay */ }
    }, COCUK_SURE_SINIRI_MS);
    c.stdout.on("data", (d) => { cikti += d; });
    c.stderr.on("data", (d) => { hata += d; });
    c.on("close", (rc) => {
      bitti = true;
      clearTimeout(zamanlayici);
      cozul({ rc, cikti, hata });
    });
  });
}

// ── MUTASYONLAR (izole kopya) ──────────────────────────────────────────────────
const MUTASYONLAR = {
  VM1: {
    ad: "VM1 ③ metin kontrolü `true`",
    metin: "    return haystackAl(pd) !== haystackAl(pm);",
    yerine: "    return true; // MUTANT VM1",
  },
  VM2: {
    ad: "VM2 ① kaldırıldı",
    metin: "  if (anaVeriSinif !== ortak.SINIF_GECTI) return false;",
    yerine: "  // MUTANT VM2: ① kontrolü kaldırıldı",
  },
  VM3: {
    ad: "VM3 ④ kaldırıldı",
    metin: "  if (!sim.length) return false;",
    yerine: "  // MUTANT VM3: ④ kontrolü kaldırıldı",
  },
  VM4: {
    ad: "VM4 kod-farkı kapısı kaldırıldı",
    metin: "/* MUT-VM4:BAS", yerine: "",
    son: "/* MUT-VM4:BIT */", sonYerine: "",
  },
};

function mutasyonUygula(kaynak, m) {
  if (m.son) {
    const i = kaynak.indexOf(m.metin);
    const j = kaynak.indexOf(m.son);
    if (i === -1 || j === -1 || j < i) return { ok: false };
    return { ok: true, kaynak: kaynak.slice(0, i) + m.yerine + kaynak.slice(j + m.son.length) };
  }
  const n = kaynak.split(m.metin).length - 1;
  if (n !== 1) return { ok: false };
  return { ok: true, kaynak: kaynak.split(m.metin).join(m.yerine) };
}

// ── SENARYOLAR ─────────────────────────────────────────────────────────────────
function senaryolar() {
  const taban = katalogUret();
  const S = {};
  // VS1: dal'ın açıklaması main'de OLMAYAN bir kelimeyi TAŞIR → dal bulur, D1 bulamaz.
  // Katalog sayıları EŞİTTİR → on-kosul "siniflandirma KAPALI" der → ayrışma
  // ACIKLANAMAYAN olur → sınıf devreye girer.
  S.VS1 = {
    ad: "VS1 metni değişen ürün -> sınıf (çıkış 3, sebep=veri-senkron)",
    dal: dalMetinli(taban), main: taban.map((p) => Object.assign({}, p)),
    beklenen: { cikis: 3, sebep: "veri-senkron" },
  };
  // VS3: aynı senaryo + uç main verisiyle UYUŞMUYOR (hayalet ürün) → ① tutmaz → KIRMIZI.
  S.VS3 = {
    ad: "VS3 uç main verisiyle de uyuşmuyor -> KIRMIZI (1)",
    dal: S.VS1.dal, main: S.VS1.main,
    hayalet: { q: TOKEN, id: "hayalet-1" },
    beklenen: { cikis: 1 },
  };
  // VS4: aynı ürün kümesi, FARKLI sıra → simetrik fark BOŞ → sınıf KAPALI → KIRMIZI.
  const sirali = herIkiTaraftaToken(taban);
  const u3 = sirali[U3], u7 = sirali[U7];
  sirali[U3] = u7; sirali[U7] = u3;                       // main'de sıra ters
  S.VS4 = {
    ad: "VS4 boş fark + sıra farkı -> KIRMIZI (1)",
    dal: herIkiTaraftaToken(taban), main: sirali,
    beklenen: { cikis: 1 },
  };
  // VS5: main'de VAR ama dal'da YOK (silinen) VE dal'da VAR ama main'de YOK (eklenen)
  // → simetrik farkın ikisi de veri farkıyla açıklanır → sınıf. Sayılar eşit → on-kosul
  // "siniflandirma KAPALI" der (supurme yok → eksik id RED'i yok).
  S.VS5 = {
    ad: "VS5 eklenen/silinen ürün -> sınıf (çıkış 3, sebep=veri-senkron)",
    dal: taban.map((p) => Object.assign({}, p)).concat([eslesenUrun("eklendi-1")]),
    main: taban.map((p) => Object.assign({}, p)).concat([eslesenUrun("silinen-1")]),
    beklenen: { cikis: 3, sebep: "veri-senkron" },
  };
  // VS6: arama KODU da farklı (main index.html'de TANINMIS listesi değişmiş) → KAPALI.
  S.VS6 = {
    ad: "VS6 arama kodu da farklı -> sınıf KAPALI -> KIRMIZI (1)",
    dal: S.VS1.dal, main: S.VS1.main, kodFarkli: true,
    beklenen: { cikis: 1 },
  };
  // VS7: main VERİSİ okunamıyor (origin/main:urunler.json bozuk) → KAPALI → KIRMIZI.
  S.VS7 = {
    ad: "VS7 main verisi okunamıyor (git show/JSON bozuk) -> KIRMIZI (1)",
    dal: S.VS1.dal, main: S.VS1.main, mainVeriBozuk: true,
    beklenen: { cikis: 1 },
  };
  return S;
}

// ── VS2 (BİRİM) ────────────────────────────────────────────────────────────────
// Simetrik farktaki ürün İKİ katalogda da var ve aranabilir metni AYNI → ③ reddi →
// sınıf KAPALI → ayrışma KIRMIZI kalır. (Aynı metin farkı olsaydı sınıf açılırdı.)
function vs2Karar(kararFn) {
  const dalHarita = new Map([["a", { id: "a", baslik: "A" }], ["b", { id: "b", baslik: "B" }]]);
  const mainHarita = new Map([["a", { id: "a", baslik: "A" }], ["b", { id: "b", baslik: "B" }]]);
  const hs = (p) => "hs:" + p.baslik;
  const farkDisi = kararFn({
    sinif: "aciklanamayan", anaVeriSinif: "gecti",
    bekIds: ["a"], bekMainIds: ["a", "b"], dalHarita, mainHarita, haystackAl: hs,
  });
  // KONTROL: aynı girdi, ama "b"nin metni FARKLI → sınıf AÇILMALI (pozitif kontrol).
  const farkliHarita = new Map([["a", { id: "a", baslik: "A" }], ["b", { id: "b", baslik: "B2" }]]);
  const metinFarkli = kararFn({
    sinif: "aciklanamayan", anaVeriSinif: "gecti",
    bekIds: ["a"], bekMainIds: ["a", "b"], dalHarita, mainHarita: farkliHarita, haystackAl: hs,
  });
  return { farkDisi, metinFarkli };
}

// ── ANA ────────────────────────────────────────────────────────────────────────
const kalan = [];
let vakaSay = 0, vakaGecti = 0, mutSay = 0, mutGecti = 0;
function ona(kosul, ad, detay, grup) {
  if (grup === "mutant") { mutSay++; if (kosul) mutGecti++; } else { vakaSay++; if (kosul) vakaGecti++; }
  console.log("  %s %s", kosul ? "GECTI" : "KALDI", ad);
  if (!kosul) {
    kalan.push(ad);
    if (detay !== undefined) console.log("      -> %s", String(detay).slice(0, 600));
  }
}

(async () => {
  const S = senaryolar();
  const agaclar = [];
  const sunucular = [];
  const temizle = () => {
    for (const s of sunucular) { try { s.kapat(); } catch (e) { /* yoksay */ } }
    for (const a of agaclar) {
      try { fs.rmSync(a.dizin, { recursive: true, force: true }); } catch (e) { /* yoksay */ }
    }
    // cip-indeks önbelleği gibi geçici izleri temizle (makinede iz bırakma yasağı).
    try {
      for (const ad of fs.readdirSync(os.tmpdir())) {
        if (TMP_ONCE.indexOf(ad) === -1 && /^pruvo-|^parite-veri-senkron-/.test(ad)) {
          try { fs.rmSync(path.join(os.tmpdir(), ad), { recursive: true, force: true }); } catch (e) { }
        }
      }
    } catch (e) { /* yoksay */ }
  };

  /** Bir senaryoyu uçtan uca koşar: sahte uç + çocuk parite-test.js. */
  async function senaryoKos(sen, modulYolu) {
    const agac = agacKur(sen);
    agaclar.push(agac);
    process.env.PARITE_INDEX_KOK = agac.kok;
    process.env.PARITE_URUNLER = path.join(agac.kok, "main-urunler.json");
    const uc = await sunucuKur(sen.main, { hayalet: sen.hayalet });
    sunucular.push(uc);
    const kosum = await kosumCalistir(agac.kok, uc.port, modulYolu);
    return kosum;
  }

  try {
    // ── VS1 / VS3 / VS4 / VS5 / VS6 / VS7 (uçtan uca) ─────────────────────────────
    for (const ad of ["VS1", "VS3", "VS4", "VS5", "VS6", "VS7"]) {
      const sen = S[ad];
      const r = await senaryoKos(sen);
      sen._cikti = r.cikti;
      const bek = sen.beklenen;
      const sebepVar = !bek.sebep || r.cikti.indexOf("sebep=" + bek.sebep) !== -1;
      // KIRMIZI beklenen senaryoda sınıf KAPALI olmalı: "sebep=veri-senkron" satiri
      // OLMAZ (aksi halde sınıf KIRMIZIYI maskelemiş olurdu).
      const sinifKapali = bek.cikis === 1
        ? r.cikti.indexOf("sebep=veri-senkron") === -1 : true;
      ona(r.rc === bek.cikis && sebepVar && sinifKapali,
        ad + " — " + sen.ad + " (rc=" + r.rc + " beklenen=" + bek.cikis + ")",
        r.cikti.slice(-1200));
    }

    // ── VS2 (BİRİM: ③ metin kontrolü) ─────────────────────────────────────────
    {
      const P = require(MODUL);
      const { farkDisi, metinFarkli } = vs2Karar(P.veriSenkronMu);
      // "eklendi" kuralı (dal'da var, main'de yok) -> sınıf AÇILIR
      const ekHarita = new Map([["y", { id: "y", baslik: "Y" }]]);
      const eklendi = P.veriSenkronMu({
        sinif: "aciklanamayan", anaVeriSinif: "gecti", bekIds: ["y"], bekMainIds: [],
        dalHarita: ekHarita, mainHarita: new Map(), haystackAl: (p) => p.baslik,
      });
      // VS2 tek VAKA: ③ reddi + iki pozitif kontrol (metin farkı / eklenen ürün).
      ona(farkDisi === false && metinFarkli === true && eklendi === true,
        "VS2 — fark-dışı ürün (metni aynı) -> sınıf KAPALI -> ayrışma KIRMIZI kalır (1) " +
        "[+ metin farkı ve eklenen ürün pozitif kontrolleri]",
        "farkDisi=" + farkDisi + " metinFarkli=" + metinFarkli + " eklendi=" + eklendi);
    }

    // ── MUTANTLAR (izole kopya) ─────────────────────────────────────────────────
    // VM1 → VS2 yakalar · VM2 → VS3 · VM3 → VS4 · VM4 → VS6
    const mutantHedef = { VM1: "VS2", VM2: "VS3", VM3: "VS4", VM4: "VS6" };
    for (const mAd of ["VM1", "VM2", "VM3", "VM4"]) {
      const m = MUTASYONLAR[mAd];
      // Mutant kopyası: ayrı bir ağaçta kurulur (izole).
      const izole = agacKur({ dal: S.VS1.dal, main: S.VS1.main });
      agaclar.push(izole);
      let mutantYolu;
      try {
        mutantYolu = mutantKur(izole.kok, (kaynak) => {
          const sonuc = mutasyonUygula(kaynak, m);
          return sonuc.ok ? sonuc : { ok: false };
        });
      } catch (e) {
        ona(false, mAd + " — mutant kopyası kurulamadı: " + e.message, undefined, "mutant");
        continue;
      }
      const hedefVS = mutantHedef[mAd];
      let yakalandi = false, detay = "";
      if (hedefVS === "VS2") {
        // VM1: ③ kontrolü `true` -> fark-dışı ürün artık sınıfa GİRER (birim).
        const Pm = require(mutantYolu);
        const { farkDisi } = vs2Karar(Pm.veriSenkronMu);
        yakalandi = farkDisi !== false;
        detay = "mutant farkDisi=" + farkDisi;
      } else {
        const sen = S[hedefVS];
        const r = await senaryoKos(sen, mutantYolu);
        const bek = sen.beklenen;
        // Mutant beklenen sonucu BOZDUĞUNDA yakalandı sayılır (çıkış kodu değişti).
        // YAKALAMA ÖLÇÜTÜ: mutant sinifi AÇTI (normal kosuda "sebep=veri-senkron" YOKTU,
        // mutant kosusunda VAR). Cikis kodu tek başina olcut DEGIL: ayni kosumda baska
        // bir aciklanamayan ayrisim KIRMIZI'yi korur (1 > 3 > 0) -> kod degismeyebilir.
        const normalSinf = (S[hedefVS]._cikti || "").indexOf("sebep=veri-senkron") === -1;
        const mutantSinf = r.cikti.indexOf("sebep=veri-senkron") !== -1;
        yakalandi = normalSinf && mutantSinf;
        detay = "mutant rc=" + r.rc + " beklenen=" + bek.cikis + " sinif-acildi=" +
          mutantSinf + " | " +
          (r.cikti.slice(-400) + r.hata.slice(-300)).replace(/\n/g, " ");
      }
      ona(yakalandi, mAd + " — " + m.ad + " (" + hedefVS + " yakalamalı) · " + detay,
        undefined, "mutant");
    }

    console.log("-".repeat(70));
    if (kalan.length) {
      console.log("SONUC: KIRMIZI ❌ — %d iddia kaldı (vaka=%d/%d mutant=%d/%d)",
        kalan.length, vakaGecti, vakaSay, mutGecti, mutSay);
      temizle();
      process.exit(1);
    }
    console.log("SONUC YESIL vaka=%d/%d mutant=%d/%d", vakaGecti, vakaSay, mutGecti, mutSay);
    temizle();
    process.exit(0);
  } catch (e) {
    console.log("HATA: " + (e && e.stack ? e.stack : e));
    temizle();
    process.exit(1);
  }
})();
