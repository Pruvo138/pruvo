#!/usr/bin/env node
/**
 * KONFIGUR FAIL-CLOSED KABUL TESTI — "D1'de var, Worker bundle'inda yok" penceresinde
 * SESSIZ EKSIK TAHSILAT olmadigini kanitlar.
 *
 *   node shop/test/konfigur-fail-closed.mjs
 *
 * NASIL (OFFLINE — wrangler/ag/gercek odeme YOK): shop/src/index.js'in KENDISI Node'a
 * yuklenir, D1 ve iyzico yerine bellek-ici sahteleri konur. Fiyat, worker'in D1'e YAZDIGI
 * satirdan okunur — yani gercek para yolundan. Hicbir dis servise istek gitmez, hicbir
 * siparis olusmaz, hicbir kalici dosya degismez.
 *
 * NODE 20 UYUMU (CI arizasi, 28 Tem — deploy.yml node-version 20): bu test once ESM yukleme
 * kancasi (module.registerHooks, Node 22.15+) kullaniyordu; yerelde Node 25'te YESIL, CI'da
 * "TypeError: module.registerHooks is not a function" ile KIRMIZI yandi ve TUM site yayinini
 * durdurdu. Kanca KALDIRILDI: Worker kaynaklari (bare JSON import'lari gomulu sabitlere
 * cevrilerek) shop/ ALTINDA AYNI DERINLIKTE gecici bir dizine (shop/src-test-tmp-<pid>/)
 * yazilir ve oradan import edilir — goreli yollar (../../secenekler.js, ../../jenerator/...)
 * aynen cozulur. Kullanilan API'lerin hepsi Node 20 tabaninda: fs/path/url/vm/child_process +
 * global fetch/Request/Response (18+). Dizin calisma sonunda (finally + process 'exit')
 * silinir; bayat kopyalar her kosumun BASINDA da supurulur.
 *
 * KOSTUGU 5 SET (+ set 6 KARGO: /baslat siparis toplami = sepet ekranindaki genel toplam,
 *   V6 + sabit-25000 mutanti M3; Okan 9 Eki ucretsiz gonderim notu ile birlikte eklendi):
 *   (a) REGRESYON — 13 konfigur urununun hepsi, KONFIGURLAR'da VARKEN: fiyat DEGISMEDI
 *       (yeni index == eski index (git HEAD) == front /konfigur.js orakili, birebir kurus).
 *   (b) PARA KANITI — urun D1'de var, KONFIGURLAR'da YOK: 400 "konfigur-urun", sabit fiyat
 *       HESAPLANMAZ, D1'e satir YAZILMAZ, iyzico oturumu ACILMAZ.
 *   (c) YANLIS-POZITIF — canli katalogdan genis konfigursuz orneklem: hicbiri "konfigur-urun"
 *       yemez (+ konfigurBeklenirMi tahmini TUM katalogda 13/13 birebir).
 *   (d) VAKUM (mutasyon) — index.js'ten kapi SILINIRSE (a)+(c) yesil kalmali ama (b) KIRMIZI
 *       yanmali. Mutant yesil kalirsa bu test OLU nobetcidir -> suite KIRMIZI.
 *   (e) MUSTERI METNI — worker'in DONDURDUGU hata kodu index.html HATA_METNI'nde karsiligini
 *       bulmali (jenerik "Odeme baslatilamadi" metnine DUSMEMELI), metin WhatsApp'a yonlendirmeli
 *       ve marka kurallarina uymali (baski/basim/3D ailesi + sehir adi YOK). Girdi silinirse
 *       (vakum) jenerik metne duser -> iddia KIRMIZI. Hata kodu UYDURULMAZ, worker'dan alinir.
 */

import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath, pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";

const BURASI = path.dirname(fileURLToPath(import.meta.url));
const SHOP = path.dirname(BURASI);
const KOK = path.dirname(SHOP);
const SRC = path.join(SHOP, "src");
const require = createRequire(import.meta.url);

// ------------------------------------------------- Node 20 uyumlu yukleyici (kanca YOK)
// Worker kaynagi bare JSON import kullanir (esbuild bundle'lar; Node import NITELIGI ister ve
// nitelik sozdiziminin surum tabani Node surumune gore oynar). Surum-bagimsiz cozum: JSON
// import satiri, dosyanin ICERIGI gomulu bir `const` ile DEGISTIRILIR -> geriye hicbir ozel
// sozdizimi kalmaz, her Node'da ayni sekilde ayristirilir.
//
// Kopyalar shop/src ILE AYNI DERINLIKTE (shop/src-test-tmp-<pid>/) durur: dizin-ici goreli
// import'lar (./semalar.js) kopyalara, depo koku import'lari (../../secenekler.js,
// ../../jenerator/...) GERCEK dosyalara cozulur. Depo dosyalari DEGISMEZ; gecici dizin
// finally + process 'exit' ile silinir, bayat kopyalar kosum basinda supurulur.
const TEMP_ONEK = "src-test-tmp-";
const TEMP_DIZIN = path.join(SHOP, TEMP_ONEK + process.pid);

function tempSupur() {
  for (const ad of fs.readdirSync(SHOP)) {
    if (ad.startsWith(TEMP_ONEK)) {
      fs.rmSync(path.join(SHOP, ad), { recursive: true, force: true });
    }
  }
}

/** `import X from "...json";` -> `const X = <json icerigi>;` (fail-closed: bozuk JSON patlar). */
function jsonGom(kaynak, kaynakDizin, etiket) {
  const cikti = kaynak.replace(
    /^import\s+([A-Za-z_$][\w$]*)\s+from\s+"([^"]+\.json)";[ \t]*$/gm,
    (tam, ad, rel) => {
      const ham = fs.readFileSync(path.resolve(kaynakDizin, rel), "utf8").trim();
      JSON.parse(ham);                       // bozuk JSON sessizce sizmasin
      return "const " + ad + " = " + ham + ";";
    });
  // NOBETCI: gomulemeyen bir JSON import kalirsa Node'da anlasilmaz bir sozdizimi/nitelik
  // hatasi verirdi -> burada acikca patla (yeni import bicimi eklenmisse desen guncellensin).
  if (/\bfrom\s+"[^"]*\.json"/.test(cikti)) {
    throw new Error("JSON import gomulemedi (" + etiket + ") — desen guncellenmeli");
  }
  return cikti;
}

function tempKur() {
  tempSupur();
  fs.mkdirSync(TEMP_DIZIN, { recursive: true });
  for (const ad of fs.readdirSync(SRC)) {
    // 🔴 `.mjs` DE KOPYALANIR (31 Agu 2026): ayna shop/src'in TAMAMINI temsil etmeli.
    // `.js` suzgeci shop/src/kanal-sinif.mjs'i sessizce disarida birakiyordu -> onu
    // import eden yonet.js aynada ERR_MODULE_NOT_FOUND ile dusuyordu. Eksik kopya,
    // olculen yuzeyi olculmemis yapar.
    if (!/\.m?js$/.test(ad)) { continue; }
    fs.writeFileSync(path.join(TEMP_DIZIN, ad),
                     jsonGom(fs.readFileSync(path.join(SRC, ad), "utf8"), SRC, ad));
  }
}

tempKur();
process.on("exit", () => { fs.rmSync(TEMP_DIZIN, { recursive: true, force: true }); });

let sanalSayac = 0;
/** Verilen index.js kaynagini (gercek/eski/mutant) gecici dizinden modul olarak yukler. */
async function indexYukle(kaynak) {
  sanalSayac += 1;
  const yol = path.join(TEMP_DIZIN, "index-surum-" + sanalSayac + ".js");
  fs.writeFileSync(yol, jsonGom(kaynak, SRC, "index-surum-" + sanalSayac));
  return await import(pathToFileURL(yol).href);
}

// ---------------------------------------------------------------- sahte cevre (D1 + iyzico)

let iyzicoCagri = 0;
globalThis.fetch = async function sahteFetch(hedef) {
  const u = String(hedef && hedef.url ? hedef.url : hedef);
  if (u.includes("iyzico.test")) {
    iyzicoCagri += 1;
    return new Response(JSON.stringify({
      status: "success", token: "test-token-" + iyzicoCagri,
      paymentPageUrl: "https://odeme.test/sayfa",
    }), { status: 200, headers: { "Content-Type": "application/json" } });
  }
  throw new Error("TESTTE BEKLENMEYEN AG ISTEGI: " + u);
};

/** D1 sahtesi: katalog SELECT'i verilen satirlardan cevaplar, INSERT'leri kaydeder. */
function d1Sahte(satirlar, kayitlar) {
  const harita = new Map(satirlar.map((u) => [u.id, u]));
  return {
    prepare(sql) {
      return {
        bind(...arg) {
          return {
            async all() {
              return { results: arg.map((id) => harita.get(id)).filter(Boolean) };
            },
            async first() { return null; },       // siparis_no carpismasi yok
            async run() { kayitlar.push({ sql, arg }); return { meta: { changes: 1 } }; },
          };
        },
      };
    },
  };
}

const ENV = {
  SITE_URL: "https://pruvo3d.com",
  IYZICO_BASE_URL: "https://iyzico.test",
  IYZICO_API_KEY: "test-api-key",
  IYZICO_SECRET_KEY: "test-secret-key",
};

/** /baslat'i GERCEK worker kodundan cagirir; cevabi + D1'e yazilan satiri dondurur. */
async function baslat(mod, d1Satirlari, kalem) {
  const kayitlar = [];
  const env = Object.assign({}, ENV, { KATALOG: d1Sahte(d1Satirlari, kayitlar) });
  const oncekiIyzico = iyzicoCagri;
  const istek = new Request("https://pruvo3d.com/api/shop/baslat", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sozlesme_onay: true, odeme: "kart",
      musteri: { ad: "Test Musteri", tel: "05321112233", eposta: "test@pruvo3d.com",
                 adres: "Test mahallesi test sokak no 1", sehir: "Mugla" },
      sepet: [kalem],
    }),
  });
  const cevap = await mod.default.fetch(istek, env, { waitUntil() {} });
  let govde = {};
  try { govde = await cevap.json(); } catch (e) { govde = {}; }
  const insert = kayitlar.find((k) => /INSERT INTO siparisler/.test(k.sql));
  let birimKurus = null, tutarKurus = null;
  if (insert) {
    const dizi = insert.arg.find((x) => typeof x === "string" && x.startsWith("["));
    const satir = dizi ? JSON.parse(dizi)[0] : null;
    birimKurus = satir ? satir.birim_kurus : null;
    tutarKurus = insert.arg.find((x) => typeof x === "number" && x > 0) ?? null;
  }
  return { kod: cevap.status, govde, birimKurus, tutarKurus,
           d1Yazildi: Boolean(insert), iyzicoAcildi: iyzicoCagri > oncekiIyzico };
}

// ---------------------------------------------------------------- veri

require(path.join(KOK, "secenekler.js"));
const SECENEK = globalThis.PRUVO_SECENEK;
if (!SECENEK) { throw new Error("secenekler.js yuklenemedi"); }
const FRONT = require(path.join(KOK, "konfigur.js"));   // bagimsiz fiyat orakili

const URUNLER = JSON.parse(fs.readFileSync(path.join(KOK, "urunler.json"), "utf8"));
const KONFIGUR_URUNLER = URUNLER.filter((u) => u.konfigur);

/** Anahtar sirasindan bagimsiz kanonik JSON (d1-sync.py konfigur_kanonik aynasi). */
function kanonik(o) {
  if (o === null || typeof o !== "object") { return JSON.stringify(o); }
  if (Array.isArray(o)) { return "[" + o.map(kanonik).join(",") + "]"; }
  return "{" + Object.keys(o).sort().map((k) => JSON.stringify(k) + ":" + kanonik(o[k]))
    .join(",") + "}";
}

/** urunler.json kaydindan D1 satiri (d1-sync.py'nin yazdigi alanlar + `konfigur` kolonu).
 *  FAZ 4'ten beri fiyat BU KOLONDAN hesaplanir -> satir onsuz kurulursa kalem fail-closed
 *  400 alir; `konfigurUstuneYaz` ile o hal (bos/bozuk metin) bilerek kurulabilir. */
function d1Satiri(u, konfigurUstuneYaz) {
  return { id: u.id, baslik: u.baslik || "", kategori: u.kategori || "",
           fiyat: u.fiyat || "", parametrik: u.parametrik ? 1 : 0,
           gorsel: (u.gorseller && u.gorseller[0]) || "",
           konfigur: konfigurUstuneYaz !== undefined ? konfigurUstuneYaz
             : (u.konfigur ? kanonik(u.konfigur) : "") };
}

// (b) senaryosunun urunu: D1'e YENI girmis konfigur urunu, Worker HENUZ deploy edilmemis
// (KONFIGURLAR'da YOK). Gercek pencerenin birebir modeli.
const YENI_KONFIGUR = { id: "ejderha-serit-dekoratif-figur", baslik: "Ejderha Heykeli — Şerit",
                        kategori: "Skan Art", fiyat: "500 TL", parametrik: 0, gorsel: "" };

// ---------------------------------------------------------------- suite

const KAYNAK = fs.readFileSync(path.join(SHOP, "src", "index.js"), "utf8");

async function suite(mod, etiket, ham) {
  const hata = [];
  const not = (s) => { ham.push("    " + s); };

  // ---- (a) REGRESYON: konfigur urunu KONFIGURLAR'da VARKEN fiyat degismemeli
  const denemeler = [[150, "PLA"], [300, "ASA"], [60, "PLA"]];
  let aSayac = 0;
  for (const u of KONFIGUR_URUNLER) {
    for (const [boy, malzeme] of denemeler) {
      const r = await baslat(mod, [d1Satiri(u)], { id: u.id, malzeme, renk: "Siyah", adet: 1,
                                                   parametreler: { boy_mm: boy } });
      const kat = (u.konfigur.malzemeler.find((m) => m.ad === malzeme) || {}).katsayi;
      const beklenen = FRONT.fiyatKurus(u.konfigur, FRONT.boyDuzelt(u.konfigur, boy), kat);
      if (r.kod !== 200 || r.birimKurus !== beklenen) {
        hata.push("(a) " + u.id + " " + boy + "mm/" + malzeme + ": kod=" + r.kod +
                  " birim=" + r.birimKurus + " (beklenen " + beklenen + ")");
      } else { aSayac += 1; }
    }
  }
  not("(a) regresyon: " + aSayac + "/" + (KONFIGUR_URUNLER.length * denemeler.length) +
      " konfigur kalemi orakille BIREBIR (13 urun x 150/PLA,300/ASA,60/PLA)");

  // ---- (b) PARA KANITI: D1'de var, KONFIGURLAR'da YOK
  const bVaka = [[60, "PLA", 50000], [150, "PLA", 73600], [300, "PLA", 150000],
                 [300, "ASA", 150000]];
  const bSatir = [];
  for (const [boy, malzeme, konfigurFiyat] of bVaka) {
    const r = await baslat(mod, [YENI_KONFIGUR], { id: YENI_KONFIGUR.id, malzeme,
                                                   renk: "Siyah", adet: 1,
                                                   parametreler: { boy_mm: boy } });
    const sabit = SECENEK.satirOzeti(
      { kategori: YENI_KONFIGUR.kategori, fiyat: YENI_KONFIGUR.fiyat, parametrik: false,
        boy_secenekleri: [] },
      { id: YENI_KONFIGUR.id, malzeme, renk: "Siyah", renk_ozel: "", boy_etiket: null,
        adet: 1 }).birimKurus;
    const eksik = konfigurFiyat - sabit;
    bSatir.push(boy + "mm/" + malzeme + " -> kod=" + r.kod + " hata=" +
                (r.govde.hata || "-") + " tahsilat=" + (r.birimKurus == null ? "YOK" : r.birimKurus) +
                " (sabit kol " + sabit + ", konfigur " + konfigurFiyat + ", sessiz eksik " +
                eksik + " kurus)");
    if (r.kod !== 400 || r.govde.hata !== "konfigur-urun") {
      hata.push("(b) " + boy + "mm/" + malzeme + ": " + r.kod + "/" + (r.govde.hata || "-") +
                " (400 konfigur-urun olmali)");
    }
    if (r.birimKurus !== null) { hata.push("(b) SABIT FIYAT HESAPLANDI: " + r.birimKurus); }
    if (r.d1Yazildi) { hata.push("(b) D1'e siparis satiri YAZILDI"); }
    if (r.iyzicoAcildi) { hata.push("(b) iyzico oturumu ACILDI"); }
  }
  bSatir.forEach((s) => not("(b) " + s));

  // ---- (c) YANLIS-POZITIF: konfigursuz genis orneklem 400 yememeli
  const aday = URUNLER.filter((u) => !u.konfigur && !u.parametrik && u.fiyat &&
                                     /[0-9]/.test(String(u.fiyat)));
  const adim = Math.max(1, Math.floor(aday.length / 250));
  const ornek = [];
  for (let i = 0; i < aday.length && ornek.length < 250; i += adim) { ornek.push(aday[i]); }
  let cOk = 0, cYanlis = 0, c200 = 0;
  for (const u of ornek) {
    const r = await baslat(mod, [d1Satiri(u)], { id: u.id, malzeme: "PLA", renk: "Siyah", adet: 1 });
    if (r.govde && r.govde.hata === "konfigur-urun") {
      cYanlis += 1;
      if (cYanlis <= 3) { hata.push("(c) YANLIS-POZITIF: " + u.id + " (" + u.kategori + ")"); }
    } else { cOk += 1; }
    if (r.kod === 200) { c200 += 1; }
  }
  if (cYanlis > 0) { hata.push("(c) toplam yanlis-pozitif: " + cYanlis + "/" + ornek.length); }
  not("(c) yanlis-pozitif: " + ornek.length + " konfigursuz urun denendi -> " + cYanlis +
      " tanesi 'konfigur-urun' yedi (" + c200 + " tanesi 200 ile odenebilir kaldi)");

  // ---- (d) FAZ 4 KAZANIMI: D1'de konfigur VAR, bundle'da YOK -> ARTIK DOGRU FIYATLANIR.
  // (b)'deki pencerenin kapandigi hal: urun urunler.json'a girdi, d1-sync onu D1'e yazdi,
  // Worker artefakti HENUZ deploy edilmedi. FAZ 3'e kadar bu kalem 400 aliyordu (satis
  // kaybi); artik sema D1'den okundugu icin dogru kuruslu 200 doner.
  const kaynakKonf = KONFIGUR_URUNLER[0].konfigur;
  const dSatir = Object.assign({}, YENI_KONFIGUR, { konfigur: kanonik(kaynakKonf) });
  let dSayac = 0;
  for (const [boy, malzeme] of denemeler) {
    const r = await baslat(mod, [dSatir], { id: YENI_KONFIGUR.id, malzeme, renk: "Siyah",
                                            adet: 1, parametreler: { boy_mm: boy } });
    const kat = (kaynakKonf.malzemeler.find((m) => m.ad === malzeme) || {}).katsayi;
    const beklenen = FRONT.fiyatKurus(kaynakKonf, FRONT.boyDuzelt(kaynakKonf, boy), kat);
    if (r.kod !== 200 || r.birimKurus !== beklenen) {
      hata.push("(d) bundle'da OLMAYAN konfigur urunu " + boy + "mm/" + malzeme +
                ": kod=" + r.kod + " birim=" + r.birimKurus + " (beklenen 200/" + beklenen + ")");
    } else { dSayac += 1; }
  }
  not("(d) D1'de VAR / bundle'da YOK: " + dSayac + "/" + denemeler.length +
      " kalem D1 semasiyla DOGRU fiyatlandi (deploy penceresi kapandi)");

  // ---- (e) FAIL-CLOSED (F4'un asil riski): D1 kaydi YOK/BOS/BOZUK iken bundle'a ya da SABIT
  // katalog fiyatina DUSULMEMELI. Uc negatif vaka da 400 + tahsilat YOK olmali; 0 TL / bedava
  // siparis ASLA. Bundle bu urunleri BILIYOR -> "sessiz varsayilan" tam burada olurdu.
  const eVakalar = [["D1 konfigur BOS", ""], ["D1 metni BOZUK JSON", "{bozuk"],
                    ["D1 metni JSON ama DIZI", "[1,2]"]];
  const eKaynak = KONFIGUR_URUNLER[0];
  const eSabit = SECENEK.satirOzeti(
    { kategori: eKaynak.kategori, fiyat: eKaynak.fiyat, parametrik: false,
      boy_secenekleri: [] },
    { id: eKaynak.id, malzeme: "PLA", renk: "Siyah", renk_ozel: "", boy_etiket: null,
      adet: 1 }).birimKurus;
  for (const [ad, metin] of eVakalar) {
    const r = await baslat(mod, [d1Satiri(eKaynak, metin)],
                           { id: eKaynak.id, malzeme: "PLA", renk: "Siyah", adet: 1,
                             parametreler: { boy_mm: 300 } });
    not("(e) " + ad + " -> kod=" + r.kod + " hata=" + (r.govde.hata || "-") +
        " tahsilat=" + (r.birimKurus == null ? "YOK" : r.birimKurus) +
        " (sabit kol olsaydi " + eSabit + ", D1 semasi 150000)");
    if (r.kod !== 400 || r.govde.hata !== "konfigur-urun") {
      hata.push("(e) " + ad + ": " + r.kod + "/" + (r.govde.hata || "-") +
                " (400 konfigur-urun olmali)");
    }
    if (r.birimKurus !== null) { hata.push("(e) " + ad + ": TAHSILAT HESAPLANDI " + r.birimKurus); }
    if (r.d1Yazildi) { hata.push("(e) " + ad + ": D1'e siparis satiri YAZILDI"); }
    if (r.iyzicoAcildi) { hata.push("(e) " + ad + ": iyzico oturumu ACILDI"); }
  }

  return { hata, aSayac, ornekSayisi: ornek.length, cYanlis, cOk, dSayac,
           eVaka: eVakalar.length };
}

// ---------------------------------------------------------------- kosum

const ham = [];
let kirmizi = 0;

let setSayisi = 0;
function baslik(s) { setSayisi += 1; ham.push(s); }

// Kosum ortami CIKTIYA yazilir: CI (deploy.yml node-version 20) ile yerel Node farki bu
// testte bir kez CI'yi kirmiziya cakti (module.registerHooks) — surum log'dan gorunsun.
ham.push("Node: " + process.version + " (CI tabani: 20.x — daha yeni API KULLANMA)");

// 1) GERCEK kaynak — hepsi yesil olmali.
baslik("== 1) GERCEK shop/src/index.js ==");
const gercekMod = await indexYukle(KAYNAK);
const gercek = await suite(gercekMod, "gercek", ham);
if (gercek.hata.length) {
  kirmizi += 1;
  gercek.hata.forEach((h) => ham.push("    ❌ " + h));
  ham.push("  ❌ KALDI — gercek kaynak");
} else {
  ham.push("  ✅ GECTI — gercek kaynak (a+b+c)");
}

// 2) KAPSAM: her konfigur urunu Worker'da BUNDLE (KONFIGURLAR) VEYA TAHMIN (konfigurBeklenirMi)
// ile yakalaniyor mu; tahmin konfigursuz urune yanlis-pozitif vermiyor mu?
// 🔴 19 Eki 2026 (BaBa 01:1x, KraL 01:0x olcumu): eski olcu "tahmin == konfigur kumesi" idi.
// Kategori-disi dogrusal urunde (Pentakoron: Oyun/Hobi, Ev ...) `fiyatModu` tam da D1 konfigur
// KOLONUNUN ICINDE -> tahmin (yalniz kategori/id gorur) onu YAPISAL olarak goremez. Koruma o
// urunde 2 katmandir (D1 kolonu + bundle). Olcu bu yuzden "bundle VEYA tahmin": bundle'a
// girmemis kategori-disi dogrusal kayit 3 katmanin ikisini kaybetmis demektir -> KIRMIZI.
// Baslikta katalog boyutu CANLI okunur — sabit sayi yazilirsa katalog buyudukce bayatlar.
baslik("== 2) bundle VEYA konfigurBeklenirMi kapsami (" + URUNLER.length + " urunluk katalog) ==");
const KB = await import(pathToFileURL(path.join(SHOP, "src", "konfigur-beklenen.js")).href);
const BUNDLE = (await import(pathToFileURL(path.join(SHOP, "src", "konfigurlar.js")).href)).KONFIGURLAR;
function kapsamOlc(urunler) {
  const konfigurlu = urunler.filter((u) => u && u.konfigur);
  const idler = new Set(konfigurlu.map((u) => u.id));
  return {
    konfigurlu,
    tahminEvet: urunler.filter((u) => KB.konfigurBeklenirMi(u)),
    fazla: urunler.filter((u) => KB.konfigurBeklenirMi(u) && !idler.has(u.id)),
    eksik: konfigurlu.filter((u) => !BUNDLE.has(u.id) && !KB.konfigurBeklenirMi(u)),
    yalnizBundle: konfigurlu.filter((u) => BUNDLE.has(u.id) && !KB.konfigurBeklenirMi(u)),
  };
}
const kp = kapsamOlc(URUNLER);
ham.push("    katalog=" + URUNLER.length + " urun; konfigur alanli=" + kp.konfigurlu.length +
         "; bundle=" + BUNDLE.size + "; tahmin 'konfigur beklenir'=" + kp.tahminEvet.length +
         "; yalniz-bundle(2 katman)=" + kp.yalnizBundle.length +
         "; fazla(yanlis-pozitif)=" + kp.fazla.length + "; eksik(bundle+tahmin YOK)=" + kp.eksik.length);
// OZ-KONTROL (olcunun kendisi kor mu): bundle'a girmemis kategori-disi dogrusal SENTETIK kayit
// eklenince olcu onu EKSIK saymali; saymazsa yukaridaki 0 "kapsam tam" DEMEZ.
const SENTETIK = { id: "x-kategori-disi-dogrusal-bundlesiz", kategori: "Oyun/Hobi",
                   konfigur: { fiyatModu: "dogrusal" } };
const kpS = kapsamOlc(URUNLER.concat([SENTETIK]));
const ozKontrol = kpS.eksik.length === kp.eksik.length + 1 &&
  kpS.eksik.some((u) => u.id === SENTETIK.id);
ham.push("    oz-kontrol: bundle'siz kategori-disi dogrusal sentetik kayit EKSIK sayildi=" +
         (ozKontrol ? "EVET" : "HAYIR"));
if (kp.fazla.length || kp.eksik.length || !ozKontrol) {
  kirmizi += 1;
  ham.push("    ❌ fazla: " + kp.fazla.map((u) => u.id).join(",") +
           " | eksik: " + kp.eksik.map((u) => u.id).join(",") +
           (ozKontrol ? "" : " | OZ-KONTROL DUSTU (olcu kor)"));
  ham.push("  ❌ KALDI — bundle VEYA tahmin kapsami");
} else {
  ham.push("  ✅ GECTI — " + kp.konfigurlu.length + "/" + kp.konfigurlu.length +
           " konfigur urunu bundle VEYA tahminle yakalaniyor, 0 yanlis-pozitif, oz-kontrol KIRMIZI yakti");
}

// 2b) FIGUR TASIMASI (9 Ara 2026, Okan): "Figür" ana kategorisi SILINDI, 50 dogrusal konfigurlu
// urun Dekorasyon › "Heykel ve Figür"e tasindi -> kategori sinyali onlari artik YAKALAMAZ. Yerine
// gelen sinyal (DOGRUSAL_KONFIGUR_IDLERI, id tasimada degismez) BAGIMSIZ olculur — §2 "bundle
// VEYA tahmin" dedigi icin bundle bu urunleri tasidikca id sinyalinin silinmesini GORMEZ.
// Iddia: (i) altkategorideki HER dogrusal konfigur urunu tahminle yakalanir, (ii) ayni
// altkategorideki konfigursuz urunlerin HICBIRI yakalanmaz (yanlis-pozitif = siparis kaybi),
// (iii) kumedeki her id katalogda VAR ve konfigurlu (bayat id = olu sinyal).
// MUTANT: konfigur-beklenen.js'ten id terimi silinince (i) KIRMIZI yanmali; yanmazsa olu nobetci.
baslik("== 2b) Figür tasimasi — Dekorasyon › Heykel ve Figür id sinyali (+ mutant) ==");
function figurOlc(kb, urunler) {
  const alt = urunler.filter((u) => u && u.kategori === "Dekorasyon" && u.altkategori === "Heykel ve Figür");
  const dogrusal = alt.filter((u) => u.konfigur && u.konfigur.fiyatModu === "dogrusal");
  const konfigursuz = alt.filter((u) => !u.konfigur);
  const katalog = new Map(urunler.map((u) => [u.id, u]));
  return {
    alt, dogrusal, konfigursuz,
    kacan: dogrusal.filter((u) => !kb.konfigurBeklenirMi(u)),
    yp: konfigursuz.filter((u) => kb.konfigurBeklenirMi(u)),
    bayat: kb.DOGRUSAL_KONFIGUR_IDLERI
      ? [...kb.DOGRUSAL_KONFIGUR_IDLERI].filter((id) => !(katalog.get(id) || {}).konfigur) : [],
  };
}
const f2 = figurOlc(KB, URUNLER);
ham.push("    Heykel ve Figür=" + f2.alt.length + " (dogrusal konfigurlu=" + f2.dogrusal.length +
         ", konfigursuz=" + f2.konfigursuz.length + "); kacan=" + f2.kacan.length +
         "; yanlis-pozitif=" + f2.yp.length + "; bayat id=" + f2.bayat.length +
         "; Figür kategorili urun=" + URUNLER.filter((u) => u && u.kategori === "Figür").length);
const f2Hata = [];
if (!f2.dogrusal.length) f2Hata.push("altkategoride dogrusal konfigur urunu YOK (olcu bos — tasima kayboldu mu?)");
if (f2.kacan.length) f2Hata.push("tahminin KACIRDIGI: " + f2.kacan.map((u) => u.id).join(","));
if (f2.yp.length) f2Hata.push("konfigursuz urune yanlis-pozitif: " + f2.yp.map((u) => u.id).join(","));
if (f2.bayat.length) f2Hata.push("kumede katalogda olmayan/konfigursuz id: " + f2.bayat.join(","));
// MUTANT: id terimini kaynaktan sil, modulu diske yazmadan (data: URL) yukle, ayni olcuyu kos.
const KB_KAYNAK = fs.readFileSync(path.join(SHOP, "src", "konfigur-beklenen.js"), "utf8");
const ID_DESEN = / \|\| DOGRUSAL_KONFIGUR_IDLERI\.has\(id\)/;
if (!ID_DESEN.test(KB_KAYNAK)) {
  f2Hata.push("MUTASYON UYGULANAMADI — id terimi konfigur-beklenen.js'te bulunamadi (desen guncellenmeli)");
} else {
  const kbMutant = await import("data:text/javascript;charset=utf-8," +
                                encodeURIComponent(KB_KAYNAK.replace(ID_DESEN, "")));
  const fm = figurOlc(kbMutant, URUNLER);
  ham.push("    mutant (id terimi silindi): kacan=" + fm.kacan.length + " (>0 olmali), yanlis-pozitif=" +
           fm.yp.length);
  if (!fm.kacan.length) f2Hata.push("VAKUM: id sinyali silindi ama tasinan urunler HALA yakalaniyor (OLU NOBETCI)");
}
// MUTANT-2 (kume bosaltildi) + MUTANT-3 (TEK id silindi): id terimi yerinde dururken kumenin
// ICERIGI eksilirse de KIRMIZI yanmali. Tek-id mutanti, baska sinyalin (id soneki) YEDEKLEMEDIGI
// ilk id'yi siler — soneki yakalanan id'yi silmek vakum olurdu (olcu bir sey gostermezdi).
const KUME_DESEN = /(DOGRUSAL_KONFIGUR_IDLERI = Object\.freeze\(new Set\(\[)([\s\S]*?)(\]\)\);)/;
const kmEsle = KB_KAYNAK.match(KUME_DESEN);
const yedeksiz = kmEsle ? [...KB.DOGRUSAL_KONFIGUR_IDLERI].sort().find((id) =>
  !id.endsWith(KB.KONFIGUR_ID_SONEKI)) : undefined;
const tekSatir = yedeksiz ? new RegExp("\\n\\s*\"" + yedeksiz.replace(/[-]/g, "\\-") + "\",?") : null;
if (!kmEsle || !yedeksiz || !tekSatir.test(kmEsle[2])) {
  f2Hata.push("MUTASYON UYGULANAMADI — kume govdesi / yedeksiz id bulunamadi (desen guncellenmeli)");
} else {
  for (const [ad, kaynak, beklenen] of [
    ["kume bosaltildi", KB_KAYNAK.replace(KUME_DESEN, "$1$3"), null],
    ["tek id silindi (" + yedeksiz + ")",
     KB_KAYNAK.replace(KUME_DESEN, (_t, a, g, c) => a + g.replace(tekSatir, "") + c), yedeksiz],
  ]) {
    const kbM = await import("data:text/javascript;charset=utf-8," + encodeURIComponent(kaynak));
    const m = figurOlc(kbM, URUNLER);
    ham.push("    mutant (" + ad + "): kume=" + kbM.DOGRUSAL_KONFIGUR_IDLERI.size + " kacan=" +
             m.kacan.length + " (>0 olmali)");
    if (!m.kacan.length || (beklenen && !m.kacan.some((u) => u.id === beklenen))) {
      f2Hata.push("VAKUM: mutant (" + ad + ") tasinan figurlerin kacisini GOSTERMEDI (OLU NOBETCI)");
    }
  }
}
if (f2Hata.length) {
  kirmizi += 1;
  f2Hata.forEach((h) => ham.push("    ❌ " + h));
  ham.push("  ❌ KALDI — Figür tasimasi id sinyali");
} else {
  ham.push("  ✅ GECTI — " + f2.dogrusal.length + "/" + f2.dogrusal.length + " tasinan figur tahminle yakalaniyor, " +
           f2.konfigursuz.length + " konfigursuz 0 yanlis-pozitif, mutant KIRMIZI yakti");
}

// 2c) FIDGET TASIMASI (13 Ara 2026, Okan): "Fidget" ana kategorisi SILINDI, 41 dogrusal konfigurlu
// urun ALTKATEGORISIZ "Oyun/Hobi"ye tasindi -> kategori sinyali onlari artik YAKALAMAZ ve
// "Oyun/Hobi" sinyal OLAMAZ (orada konfigursuz yuzlerce urun var). Yerine gelen sinyal
// (ESKI_FIDGET_KONFIGUR_IDLERI, id tasimada degismez) BAGIMSIZ olculur — §2 "bundle VEYA tahmin"
// dedigi icin bundle bu urunleri tasidikca id sinyalinin silinmesini GORMEZ.
// Iddia: (i) kumedeki HER id katalogda kategori=Oyun/Hobi + dogrusal konfigurlu (bayat/yanlis yer
// = olu sinyal), (ii) HER biri tahminle yakalanir, (iii) Oyun/Hobi'deki konfigursuz urunlerin
// HICBIRI yakalanmaz (yanlis-pozitif = siparis kaybi), (iv) katalogda "Fidget" kategorili urun 0,
// (v) kume tam 41 id.
// MUTANT: id terimi silinince / kume bosaltilinca / TEK id silinince (i-ii) KIRMIZI yanmali.
baslik("== 2c) Fidget tasimasi — Oyun/Hobi id sinyali (+ mutant) ==");
const FIDGET_TASINAN_N = 41;
function fidgetOlc(kb, urunler) {
  const katalog = new Map(urunler.map((u) => [u && u.id, u]));
  const kume = kb.ESKI_FIDGET_KONFIGUR_IDLERI ? [...kb.ESKI_FIDGET_KONFIGUR_IDLERI] : [];
  const kayitlar = kume.map((id) => katalog.get(id)).filter(Boolean);
  const oyun = urunler.filter((u) => u && u.kategori === "Oyun/Hobi");
  return {
    kume, kayitlar,
    yanlisYer: kume.filter((id) => {
      const u = katalog.get(id);
      return !u || u.kategori !== "Oyun/Hobi" || !u.konfigur || u.konfigur.fiyatModu !== "dogrusal";
    }),
    kacan: kayitlar.filter((u) => !kb.konfigurBeklenirMi(u)),
    yp: oyun.filter((u) => !u.konfigur && kb.konfigurBeklenirMi(u)),
    konfigursuzN: oyun.filter((u) => !u.konfigur).length,
    fidgetKalan: urunler.filter((u) => u && u.kategori === "Fidget").length,
  };
}
const f3 = fidgetOlc(KB, URUNLER);
ham.push("    kume=" + f3.kume.length + " (beklenen " + FIDGET_TASINAN_N + "); katalogda Oyun/Hobi+dogrusal=" +
         (f3.kume.length - f3.yanlisYer.length) + "; kacan=" + f3.kacan.length + "; Oyun/Hobi konfigursuz=" +
         f3.konfigursuzN + " yanlis-pozitif=" + f3.yp.length + "; Fidget kategorili urun=" + f3.fidgetKalan);
const f3Hata = [];
if (f3.kume.length !== FIDGET_TASINAN_N) f3Hata.push("kume boyu " + f3.kume.length + " != " + FIDGET_TASINAN_N);
if (f3.yanlisYer.length) f3Hata.push("kumede katalogda Oyun/Hobi+dogrusal OLMAYAN id: " + f3.yanlisYer.join(","));
if (f3.kacan.length) f3Hata.push("tahminin KACIRDIGI: " + f3.kacan.map((u) => u.id).join(","));
if (f3.yp.length) f3Hata.push("Oyun/Hobi konfigursuz urune yanlis-pozitif: " + f3.yp.map((u) => u.id).join(","));
if (!f3.konfigursuzN) f3Hata.push("Oyun/Hobi konfigursuz urun YOK (yanlis-pozitif olcusu bos)");
if (f3.fidgetKalan) f3Hata.push("katalogda hala 'Fidget' kategorili " + f3.fidgetKalan + " urun var");
const FID_ID_DESEN = / \|\|\n\s*ESKI_FIDGET_KONFIGUR_IDLERI\.has\(id\)/;
const FID_KUME_DESEN = /(ESKI_FIDGET_KONFIGUR_IDLERI = Object\.freeze\(new Set\(\[)([\s\S]*?)(\]\)\);)/;
const fkEsle = KB_KAYNAK.match(FID_KUME_DESEN);
const fidYedeksiz = (fkEsle && KB.ESKI_FIDGET_KONFIGUR_IDLERI)
  ? [...KB.ESKI_FIDGET_KONFIGUR_IDLERI].sort().find((id) => {
      const u = URUNLER.find((x) => x && x.id === id);
      return u && !id.endsWith(KB.KONFIGUR_ID_SONEKI) && !KB.DOGRUSAL_KONFIGUR_IDLERI.has(id) &&
        !KB.DOGRUSAL_KONFIGUR_KATEGORILERI.includes(u.kategori) && u.kategori !== KB.KONFIGUR_KATEGORI;
    }) : undefined;
const fidTek = fidYedeksiz ? new RegExp("\\n\\s*\"" + fidYedeksiz.replace(/[-]/g, "\\-") + "\",?") : null;
if (!FID_ID_DESEN.test(KB_KAYNAK) || !fkEsle || !fidYedeksiz || !fidTek.test(fkEsle[2])) {
  f3Hata.push("MUTASYON UYGULANAMADI — id terimi / kume govdesi / yedeksiz id bulunamadi (desen guncellenmeli)");
} else {
  for (const [ad, kaynak, beklenen] of [
    ["id terimi silindi", KB_KAYNAK.replace(FID_ID_DESEN, ""), null],
    ["kume bosaltildi", KB_KAYNAK.replace(FID_KUME_DESEN, "$1$3"), null],
    ["tek id silindi (" + fidYedeksiz + ")",
     KB_KAYNAK.replace(FID_KUME_DESEN, (_t, a, g, c) => a + g.replace(fidTek, "") + c), fidYedeksiz],
  ]) {
    const kbM = await import("data:text/javascript;charset=utf-8," + encodeURIComponent(kaynak));
    // Mutantta kume kuculdugu icin olcu ASIL kumenin kayitlari uzerinde kosar (kacis gorunsun).
    const kacan = f3.kayitlar.filter((u) => !kbM.konfigurBeklenirMi(u));
    ham.push("    mutant (" + ad + "): kacan=" + kacan.length + " (>0 olmali)");
    if (!kacan.length || (beklenen && !kacan.some((u) => u.id === beklenen))) {
      f3Hata.push("VAKUM: mutant (" + ad + ") tasinan fidget urunlerinin kacisini GOSTERMEDI (OLU NOBETCI)");
    }
  }
}
if (f3Hata.length) {
  kirmizi += 1;
  f3Hata.forEach((h) => ham.push("    ❌ " + h));
  ham.push("  ❌ KALDI — Fidget tasimasi id sinyali");
} else {
  ham.push("  ✅ GECTI — " + f3.kayitlar.length + "/" + FIDGET_TASINAN_N + " tasinan fidget urunu tahminle yakalaniyor, " +
           f3.konfigursuzN + " Oyun/Hobi konfigursuz 0 yanlis-pozitif, 3 mutant KIRMIZI yakti");
}

// 3) ESKI KOD (git HEAD) — kapatilan delik SAYIYLA belgelenir (bilgi amacli; (b) kirmizi OLMALI).
baslik("== 3) ESKI kod (git HEAD:shop/src/index.js) — kapatilan delik ==");
let eskiKaynak = null;
try {
  eskiKaynak = execFileSync("git", ["-C", KOK, "show", "HEAD:shop/src/index.js"],
                            { encoding: "utf8" });
} catch (e) { ham.push("    ÖLÇÜLEMEDİ: git show basarisiz (" + e.message + ")"); }
if (eskiKaynak && !/konfigurBeklenirMi/.test(eskiKaynak)) {
  const eskiMod = await indexYukle(eskiKaynak);
  const eski = await suite(eskiMod, "eski", ham);
  const bHata = eski.hata.filter((h) => h.startsWith("(b)"));
  const aHata = eski.hata.filter((h) => h.startsWith("(a)"));
  ham.push("    eski kodda (a) regresyon hatasi=" + aHata.length +
           " (0 olmali: fiyat DEGISMEDI), (b) hatasi=" + bHata.length + " (>0 olmali: delik)");
  if (aHata.length) {
    kirmizi += 1;
    aHata.forEach((h) => ham.push("    ❌ ESKI==YENI DEGIL: " + h));
    ham.push("  ❌ KALDI — regresyon (eski != yeni)");
  } else if (!bHata.length) {
    kirmizi += 1;
    ham.push("  ❌ KALDI — eski kodda delik GORULMEDI (test (b)'yi kilitlemiyor)");
  } else {
    ham.push("  ✅ GECTI — eski kod (a) AYNI fiyati uretti, (b)'de sessiz sabit fiyata dustu");
  }
} else if (eskiKaynak) {
  ham.push("    ÖLÇÜLEMEDİ: HEAD zaten kapiyi iceriyor (dal merge edilmis olabilir)");
}

// 4) VAKUM (mutasyon): kapi SILINIRSE (b) KIRMIZI yanmali.
baslik("== 4) VAKUM TESTI — kapi silindiginde test KIRMIZI yanmali ==");
// FAZ 4'ten beri kapi bir `else if` DALI degil, `konfigurluMu` sinyalinin BIR TERIMI:
// terim silinirse D1'de konfiguru olmayan + bundle'in tanimadigi seri urunu SABIT FIYAT
// koluna duser (tam olarak (b)'nin olctugu sessiz eksik tahsilat).
const DESEN = / \|\| konfigurBeklenirMi\(u\)/;
if (!DESEN.test(KAYNAK)) {
  kirmizi += 1;
  ham.push("    ❌ MUTASYON UYGULANAMADI — kapi deseni index.js'te bulunamadi.");
  ham.push("       (Kapi yeniden yazildiysa bu desen guncellenmeli; mutasyon testi OLU kalamaz.)");
} else {
  const mutant = KAYNAK.replace(DESEN, "");
  if (/konfigurBeklenirMi\(u\)/.test(mutant)) {
    kirmizi += 1;
    ham.push("    ❌ mutant hala kapiyi iceriyor (desen eksik kesti)");
  } else {
    const mutantMod = await indexYukle(mutant);
    const m = await suite(mutantMod, "mutant", ham);
    const bHata = m.hata.filter((h) => h.startsWith("(b)"));
    const digerHata = m.hata.filter((h) => !h.startsWith("(b)"));
    ham.push("    mutant sonucu: (b) hatasi=" + bHata.length + " (>0 olmali), " +
             "(a)+(c) hatasi=" + digerHata.length + " (0 olmali)");
    bHata.forEach((h) => ham.push("    · mutantta yakalanan: " + h));
    if (!bHata.length) {
      kirmizi += 1;
      ham.push("  ❌ KALDI — VAKUM: kapi silindi ama test YESIL kaldi (OLU NOBETCI)");
    } else if (digerHata.length) {
      kirmizi += 1;
      digerHata.forEach((h) => ham.push("    ❌ " + h));
      ham.push("  ❌ KALDI — VAKUM: mutant (a)/(c)'yi de bozdu (test cok genis)");
    } else {
      ham.push("  ✅ GECTI — VAKUM: kapi silininde YALNIZ (b) kirmizi yandi");
    }
  }
}

// 5) MUSTERI METNI: worker'in DONDURDUGU hata kodu, front'ta jenerik olmayan DOGRU metne
//    dusuyor mu? Kod adi iki taraftan birinde degisirse burasi kirmizi yanar (uctan uca capa).
baslik("== 5) MUSTERI METNI — index.html HATA_METNI (D-1 borcu) ==");
const HTML = fs.readFileSync(path.join(KOK, "index.html"), "utf8");
// Marka kurallari (CLAUDE.md): pazarlama/musteri metninde "3D baski" ailesi ve SEHIR ADI GECMEZ.
const YASAK_MARKA = /bask[ıi]|bas[ıi]m|bas[ıi]lan|bas[ıi]l|3\s*-?\s*[dD]\b|üç boyut|uc boyut/;
const YASAK_SEHIR = /[Ff]ethiye|[GgĞğ]öcek|[Gg]ocek|[Mm]uğla|[Mm]ugla/;

/** index.html'deki GERCEK HATA_METNI sozlugunu (kopya degil, dosyanin kendisi) cozer. */
function hataSozlugu(html) {
  const m = html.match(/var HATA_METNI = \{[\s\S]*?\n  \};/);
  return m ? vm.runInNewContext(m[0] + "\nHATA_METNI;") : null;
}
/** index.html'deki GERCEK jenerik yedek metni (odemeHata cagrisindaki `||` sagi). */
function jenerikMetin(html) {
  const m = html.match(/odemeHata\(HATA_METNI\[veri\.hata\] \|\| "([^"]+)"\)/);
  return m ? m[1] : null;
}

const sozluk = hataSozlugu(HTML);
const jenerik = jenerikMetin(HTML);
if (!sozluk || !jenerik) {
  kirmizi += 1;
  ham.push("    ❌ index.html'de HATA_METNI sozlugu / jenerik yedek ayiklanamadi " +
           "(sozluk=" + Boolean(sozluk) + " jenerik=" + Boolean(jenerik) + ")");
} else {
  // Hata kodu UYDURULMAZ: gercek worker kodundan (b) senaryosuyla alinir.
  const wr = await baslat(gercekMod, [YENI_KONFIGUR],
    { id: YENI_KONFIGUR.id, malzeme: "PLA", renk: "Siyah", adet: 1,
      parametreler: { boy_mm: 300 } });
  const kod = wr.govde.hata;
  const gosterilen = sozluk[kod] || jenerik;
  ham.push("    worker kodu: " + kod + " (HTTP " + wr.kod + ")");
  ham.push("    jenerik yedek: \"" + jenerik + "\"");
  ham.push("    musteriye gosterilen: \"" + gosterilen + "\"");
  const m5 = [];
  if (!Object.prototype.hasOwnProperty.call(sozluk, kod)) {
    m5.push("HATA_METNI'nde '" + kod + "' anahtari YOK");
  }
  if (gosterilen === jenerik) { m5.push("jenerik metne dusuyor (yanlis: 'odeme basarisiz' izlenimi)"); }
  if (!/WhatsApp/.test(gosterilen)) { m5.push("metin musteriye ne yapacagini soylemiyor (WhatsApp yok)"); }
  if (YASAK_MARKA.test(gosterilen)) { m5.push("MARKA IHLALI: baski/basim/3D ailesinden kelime var"); }
  if (YASAK_SEHIR.test(gosterilen)) { m5.push("MARKA IHLALI: sehir adi geciyor"); }
  ham.push("    marka taramasi: baski/basim/3D=" + (YASAK_MARKA.test(gosterilen) ? "VAR" : "YOK") +
           ", sehir=" + (YASAK_SEHIR.test(gosterilen) ? "VAR" : "YOK") +
           ", WhatsApp yonlendirmesi=" + (/WhatsApp/.test(gosterilen) ? "VAR" : "YOK"));

  // VAKUM: girdiyi index.html kaynagindan SIL -> jenerik metne dusmeli (iddia KIRMIZI).
  const mutantHtml = HTML.replace(/\n\s*"konfigur-urun": "[^"]*",/, "");
  const mutantSozluk = hataSozlugu(mutantHtml);
  const mutantGosterilen = (mutantSozluk && mutantSozluk[kod]) || jenerik;
  const mutasyonOldu = mutantHtml !== HTML && mutantSozluk &&
                       !Object.prototype.hasOwnProperty.call(mutantSozluk, kod);
  ham.push("    VAKUM (girdi silindi): \"" + mutantGosterilen + "\"");
  if (!mutasyonOldu) { m5.push("VAKUM uygulanamadi (girdi deseni tutmadi)"); }
  else if (mutantGosterilen !== jenerik) { m5.push("VAKUM: girdi silindi ama metin degismedi (OLU IDDIA)"); }

  if (m5.length) {
    kirmizi += 1;
    m5.forEach((h) => ham.push("    ❌ " + h));
    ham.push("  ❌ KALDI — musteri metni");
  } else {
    ham.push("  ✅ GECTI — musteri metni dogru + marka-temiz; girdi silinince VAKUM kirmizi yaniyor");
  }
}

// 6) KARGO = EKRANDAKI GENEL TOPLAM (V6, Okan 9 Eki — sepet "ucretsiz gonderim" notu).
// Sepet paneli (shop/test/sepet-panel.js test 18) ara 690,00 / 2.499,99 / 2.500,00 icin
// genel toplami 940,00 / 2.749,99 / 2.500,00 gosterir; Worker'in /baslat'ta D1'e YAZDIGI
// urun + kargo toplami kurusu kurusuna AYNI olmali (beklenenler BILEREK elle yazili).
// MUTANT M3 (kaynak kopyasi, gecici aynada): /baslat'ta SECENEK.kargoKurus yerine sabit
// 25000 -> 2.500,00 sepeti 2.750,00 tahsil eder -> V6 KIRMIZI yanmali (yanmazsa OLU nobetci).
{
  baslik("== 6) KARGO: sunucu siparis toplami = sepet ekranindaki genel toplam (V6 + M3) ==");
  const kargoUrun = (id, fiyat) => ({ id, baslik: "Kargo " + fiyat, kategori: "Ev", fiyat,
                                      parametrik: 0, gorsel: "", konfigur: "" });
  const D1_KARGO = [kargoUrun("k690", "690 TL"), kargoUrun("k2346", "2.346 TL"),
                    kargoUrun("k103", "103 TL"), kargoUrun("k2500", "2.500 TL")];
  const pla = (id) => ({ id, malzeme: "PLA", renk: "Siyah", adet: 1 });
  // Okan karari (22 Ara): kargo her tutarda 0 -> ekran toplami = urun toplami.
  const VAKALAR = [
    ["ara 690,00", [pla("k690")], 69000],
    ["ara 2.499,99", [pla("k2346"), { id: "k103", malzeme: "PETG", renk: "Diğer",
                                      renk_ozel: "mor", adet: 1 }], 249999],
    ["ara 2.500,00", [pla("k2500")], 250000],
  ];
  async function siparisToplami(mod, sepet) {
    const kayitlar = [];
    const env = Object.assign({}, ENV, { KATALOG: d1Sahte(D1_KARGO, kayitlar) });
    const cevap = await mod.default.fetch(new Request("https://pruvo3d.com/api/shop/baslat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sozlesme_onay: true, odeme: "kart",
        musteri: { ad: "Test Musteri", tel: "05321112233", eposta: "test@pruvo3d.com",
                   adres: "Test mahallesi test sokak no 1", sehir: "Mugla" },
        sepet,
      }),
    }), env, { waitUntil() {} });
    const insert = kayitlar.find((k) => /INSERT INTO siparisler/.test(k.sql));
    // siparisler INSERT'i: (..., tutar_kurus, kargo_kurus, ...) — ilk iki sayi.
    const sayilar = insert ? insert.arg.filter((x) => typeof x === "number") : [];
    return { kod: cevap.status, urun: sayilar[0], kargo: sayilar[1],
             toplam: insert ? sayilar[0] + sayilar[1] : null };
  }
  async function v6(mod, etiket) {
    const hata = [];
    for (const [ad, sepet, beklenen] of VAKALAR) {
      const r = await siparisToplami(mod, sepet);
      ham.push("    [" + etiket + "] " + ad + ": kod=" + r.kod + " urun=" + r.urun +
               " kargo=" + r.kargo + " toplam=" + r.toplam + " (ekran " + beklenen + ")");
      if (r.toplam !== beklenen) { hata.push(ad + ": " + r.toplam + " != " + beklenen); }
    }
    return hata;
  }
  const v6Hata = await v6(gercekMod, "gercek");
  const M3_CAPA = "  const kargoKurus = SECENEK.kargoKurus(toplamKurus);\n" +
                  "  const tahsilatKurus = toplamKurus + kargoKurus;\n\n  // KDV (kalem 8";
  let m3Hata = null;
  if (KAYNAK.split(M3_CAPA).length - 1 !== 1) {
    ham.push("    ❌ M3 capasi kayip/coklu — mutant uygulanamadi");
  } else {
    const m3Mod = await indexYukle(KAYNAK.replace(M3_CAPA,
      M3_CAPA.replace("SECENEK.kargoKurus(toplamKurus)", "25000")));
    m3Hata = await v6(m3Mod, "M3 sabit 25000");
  }
  const m3Kirmizi = Array.isArray(m3Hata) && m3Hata.length > 0;
  if (v6Hata.length || !m3Kirmizi) {
    kirmizi += 1;
    v6Hata.forEach((h) => ham.push("    ❌ V6 " + h));
    if (!m3Kirmizi) { ham.push("    ❌ M3 SURVIVOR — sabit 25000 mutanti V6'yi kirmizi yakmadi"); }
    ham.push("  ❌ KALDI — kargo/genel toplam paritesi");
  } else {
    ham.push("  ✅ GECTI — V6 3/3 vaka ekranla birebir; M3 KIRMIZI (" + m3Hata.join(" ; ") + ")");
  }
}

console.log(ham.join("\n"));
console.log("");
console.log(kirmizi === 0 ? "✅ HEPSI GECTI (" + setSayisi + "/" + setSayisi + " set)"
                          : "❌ " + kirmizi + "/" + setSayisi + " set KALDI");
process.exit(kirmizi === 0 ? 0 : 1);
