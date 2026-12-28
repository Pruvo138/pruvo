#!/usr/bin/env node
// CI-ALT-KUME: --sema-paritesi  agsiz/wranglersiz PARA nobeti (sema kapsami 23/23 + sari
// seri fail-closed); deploy.yml'de continue-on-error'SUZ bloklayici kosar.
// CI-ALT-KUME: --yonet-cerez  agsiz/wranglersiz ADMIN GIRIS GUVENLIGI alt kumesi
// (cerez oturumu, sabit-zamanli karsilastirma, hiz siniri, enjeksiyon). deploy.yml'de
// continue-on-error'SUZ BLOKLAYICI kosar; kapsam kapisinin izin listesinde giris YOKTUR
// (kural 1 ile kapsanir). Cagri bozulursa kapi KIRMIZI yanar — mutasyonla olculdu.
// 🔴 IDDIA SAYISI BURAYA YAZILMAZ: sayiyi betik son satirda kendisi basar. Bu satirda
// "63 iddia" YAZIYORDU ve iddia ikiye bolununce SESSIZCE bayatladi (olculdu: gercek 65).
/**
 * PRUVO shop KABUL TESTLERI (tools/paket-shop-odeme.md 7 madde + tools/paket-shop-kargo.md:
 * 10 kargo, 11 retrieve-incele, 12 siparis numarasi, 13 havale/eft, 14 kdv, 15 sozlesme onayi).
 *
 *   node shop/test/kabul.js             # 1,2,3,4m,5,6,7 — mock iyzico + YEREL D1 + gercek worker
 *   node shop/test/kabul.js --sandbox   # 4  — GERCEK iyzico sandbox'i (shop/.dev.vars anahtarlari)
 *   node shop/test/kabul.js --paritesiz # 7'yi (parite regresyonlari) atla — hizli gelistirme turu
 *   node shop/test/kabul.js --sema-paritesi   # DETERMINISTIK ALT KUME (CI'da BLOKLAYICI)
 *   node shop/test/kabul.js --yonet-cerez     # DETERMINISTIK: yonetim anahtari/cerez oturumu
 *
 * 🔴 TESTIN IKIYE AYRILMASI (2026-07-31, OLCULDU — bu suite CI'ya bu yuzden BU SEKILDE
 * baglandi). Suite'in tamami CI'ya BLOKLAYICI baglanamaz, cunku iki bagimsiz
 * NON-DETERMINIZM kaynagi tasir:
 *   1) test 7 (parite regresyonlari) CANLI uca (`/ara`, Cloudflare Worker + D1) vurur ve
 *      YEREL urunler.json ile karsilastirir. Katalog dakikalar icinde degisir (baska
 *      oturumlar urun ekler), D1 senkronu push'a baglidir -> sorgu SAYISI bile kosumdan
 *      kosuma kayar (olculdu: 841 vs onceki turda 843). Ayni kod, ayni an, farkli sonuc.
 *   2) test 1..25 `wrangler dev --local` + `npx wrangler@4` indirmesi ister (ag + port +
 *      workerd); CI build job'unda port/ag/ikili garantisi yoktur.
 * Kararsiz bir suite'i bloklayici baglamak TUM mimarlarin yayinini RASTGELE kirar
 * ([[kapi-kapsam-eksen-secimi]]). O yuzden:
 *   * DETERMINISTIK ALT KUME (`--sema-paritesi`): sema kapsami (9a) + sunucu-tarafi sari
 *     fiyat cekirdegi (9b) + sari seri fail-closed nobeti (26). AG YOK · WRANGLER YOK ·
 *     D1 YOK · CANLI UC YOK -> ayni girdide daima ayni sonuc. deploy.yml'de
 *     `continue-on-error`SUZ BLOKLAYICI kosar.
 *   * NON-DETERMINISTIK KUME (bayraksiz tam kosum, test 7 dahil): CI'ya BAGLANMAZ; yerelde
 *     ve merge kapisinda elle kosulur. "Bayat kirmizi" diye SUSTURULMADI — ayri kume
 *     olarak DURUYOR ve tam kosumda hala kirmizi yanabilir.
 *
 * NASIL: worker'in KENDISI (shop/src) `wrangler dev --local`de kosturulur; iyzico ve Telegram
 * bu dosyanin icindeki mock HTTP sunucusuna yonlendirilir (IYZICO_BASE_URL/TELEGRAM_API
 * ortam degiskenleri). Mock, IYZWSv2 imzasini kendi de hesaplayip DOGRULAR — yani HMAC
 * imzalama kodu da sinanir. D1 yerel kopyasina gercek sema (tools/d1-sema.sql) kurulur.
 *
 * Test 4'un iki bicimi var:
 *   4m (varsayilan): ayni akis mock iyzico ile UCTAN UCA (baslat -> token -> callback ->
 *       retrieve -> D1 satiri + Telegram bildirimi). Kod yolunun tamamini kapsar.
 *   4  (--sandbox):  gercek sandbox. Script odeme sayfasi URL'ini basar; iyzico test karti
 *       elle girilir (5528790000000008 12/30 123), donuste worker retrieve ile dogrular;
 *       script D1'de 'odendi' satirini gorunce KANIT (odeme id + satir) basar.
 */

"use strict";

const { spawn, spawnSync } = require("node:child_process");
const crypto = require("node:crypto");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const vm = require("node:vm");
// Yerel testin GERCEK Meta pikseline/GA4 mulkune basmasini onleyen fail-closed kapi.
const { olcumKapisi } = require("./olcum-kapisi.cjs");

const SHOP = path.dirname(__dirname);            // .../shop
const KOK = path.dirname(SHOP);                  // repo koku
// Portlar env ile ezilebilir: ayni makinede ESZAMANLI iki oturum/worktree kabul testi
// kosarsa (16 Tem'de yasandi) varsayilan portlar cakisir — EADDRINUSE.
const WORKER_PORT = Number(process.env.KABUL_WORKER_PORT || 8799);
const MOCK_PORT = Number(process.env.KABUL_MOCK_PORT || 8798);
const WORKER_UC = "http://127.0.0.1:" + WORKER_PORT + "/api/shop";
const TEST_API_KEY = "test-api-key";
const TEST_SECRET = "test-secret-key";
// Havale/EFT (paket-shop-kargo.md kalem 6): IBAN+unvan TEK yerden (worker env/secret).
// Gercek degerler deploy'da girilir; testte sahte degerler --var ile verilir.
const TEST_IBAN = "TR000000000000000000000001";
const TEST_UNVAN = "TEST UNVAN LTD. STI.";
// Siparis yonetimi paketi (tools/paket-siparis-yonetimi.md) test anahtarlari.
const TEST_YONET = "test-yonet-anahtar-abc123";
const TEST_RESEND_KEY = "test-resend-key";
const TEST_IC = "test-ic-derle-anahtar";
const TEST_BILDIRIM = "info@pruvo3d.com";
// KDV (kalem 8, Okan KESIN %20): beklentiler SPEC'ten SABIT — oran yanlis degistirilirse
// test yakalasin. net = brut/(1+oran) kurusta; net+KDV=brut BIREBIR (fark KDV'ye yedirilir).
const KDV_YUZDE_SPEC = 20;
function specKdv(brutKurus) {
  const net = Math.round(brutKurus * 100 / (100 + KDV_YUZDE_SPEC));
  return { net: net, kdv: brutKurus - net };
}

const SANDBOX = process.argv.includes("--sandbox");
const PARITESIZ = process.argv.includes("--paritesiz");
// DETERMINISTIK ALT KUME (CI'da bloklayici) — gerekce dosya basindaki "TESTIN IKIYE
// AYRILMASI" blogunda. Bu kolda worker/mock/D1/ag HIC baslatilmaz.
const SEMA_PARITESI = process.argv.includes("--sema-paritesi");
// YONETIM ANAHTARI / CEREZ OTURUMU alt kumesi — ayni sekilde DETERMINISTIK (ag/wrangler/D1
// YOK): shop/src/yonet.js dogrudan import edilip sahte Request/env ile cagrilir.
const YONET_CEREZ = process.argv.includes("--yonet-cerez");

const AYAR = JSON.parse(fs.readFileSync(path.join(SHOP, "config.json"), "utf8"));
// Test 1'in beklentisi TEK KAYNAKTAN (/secenekler.js) turetilir: worker'in fiyat kurali
// degisirse test onunla birlikte kayar ama iyzico'ya giden tutar/D1 zinciri yine sinanir.
// Test 8 ise beklenen degerleri SPEC'ten SABIT tutar (asagida) — kaymayi orasi yakalar.
require(path.join(KOK, "secenekler.js"));
const SECENEK = globalThis.PRUVO_SECENEK;
if (!SECENEK) { throw new Error("secenekler.js yuklenemedi"); }

function beklenenKurus(fiyatMetni, malzeme, renk, adet, kategori) {
  return SECENEK.satirOzeti(
    { kategori: kategori || "Otomobil", fiyat: fiyatMetni, parametrik: false, boy_secenekleri: [] },
    { id: "x", malzeme: malzeme, renk: renk || "Siyah", renk_ozel: renk === "Diğer" ? "mor" : "",
      boy_etiket: null, adet: adet || 1 }).kurus;
}
function kurusMetin(kurus) {
  return Math.floor(kurus / 100) + "." + String(kurus % 100).padStart(2, "0");
}

// ---------------------------------------------------------------- ufak yardimcilar

let gecen = 0, kalan = 0;
const sonuclar = [];
function rapor(ad, ok, detay) {
  sonuclar.push({ ad, ok, detay });
  if (ok) { gecen++; } else { kalan++; }
  console.log((ok ? "  ✅ GECTI " : "  ❌ KALDI ") + ad + (detay ? " — " + detay : ""));
}
function bekle(ms) { return new Promise((r) => setTimeout(r, ms)); }

// fetch DEGIL node:http, keep-alive KAPALI (agent:false): undici'nin soket geri kullanimi,
// workerd bagantiyi kapatinca ECONNRESET yarisi uretiyordu (ilk kosuda olculdu).
function istekHam(yontem, url, basliklar, govde) {
  return new Promise((coz, reddet) => {
    const u = new URL(url);
    const istek = http.request({
      hostname: u.hostname, port: u.port, path: u.pathname + u.search,
      method: yontem, headers: basliklar || {}, agent: false,
    }, (cevap) => {
      let veri = "";
      cevap.on("data", (c) => { veri += c; });
      cevap.on("end", () => coz({
        kod: cevap.statusCode,
        yer: cevap.headers["location"] || "",
        bas: cevap.headers,
        metin: veri,
      }));
    });
    istek.on("error", reddet);
    if (govde) { istek.write(govde); }
    istek.end();
  });
}
async function istekJson(yontem, url, govdeObj) {
  const c = await istekHam(yontem, url,
    govdeObj ? { "Content-Type": "application/json" } : {},
    govdeObj ? JSON.stringify(govdeObj) : null);
  let j = {};
  try { j = JSON.parse(c.metin); } catch (e) { /* JSON olmayan cevap */ }
  return { kod: c.kod, yer: c.yer, govde: j };
}

function wranglerD1(sql) {
  // Yerel D1'e SQL — wrangler.toml'daki binding uzerinden (cwd=shop). JSON cikti parse edilir.
  const p = spawnSync("npx", ["--yes", "wrangler@4", "d1", "execute", "pruvo-katalog",
    "--local", "--json", "--command", sql], { cwd: SHOP, encoding: "utf8" });
  const ham = (p.stdout || "") + (p.stderr || "");
  const i = (p.stdout || "").indexOf("[");
  if (p.status !== 0 || i === -1) {
    throw new Error("wrangler d1 execute basarisiz:\n" + ham.slice(-1500));
  }
  return JSON.parse(p.stdout.slice(i));
}
function d1Sorgu(sql) {
  const r = wranglerD1(sql);
  return (r[0] && r[0].results) || [];
}

// ---------------------------------------------------------------- mock iyzico + telegram

const mockDurum = {
  initler: [],          // initialize istek govdeleri (dogrulanan)
  tokenlar: new Map(),  // token -> {paidPrice, price, conversationId, basketId}
  telegram: [],         // sendMessage govdeleri
  imzaHatasi: 0,
  detayZorlaHata: false, // true -> retrieve ALTYAPI hatasi doner (1001 senaryosu, test 11)
  epostalar: [],        // Resend /emails govdeleri {to, subject, html, from} (siparis yonetimi)
  icDerle: [],          // /api/onizleme/ic-derle istekleri {anahtar, aile} (parametrik STL)
};

function mockBaslat() {
  const sunucu = http.createServer((req, res) => {
    let govde = "";
    req.on("data", (c) => { govde += c; });
    req.on("end", () => {
      res.setHeader("Content-Type", "application/json");

      if (req.url === "/_detayhata/ac" || req.url === "/_detayhata/kapat") { // test yardimcisi
        mockDurum.detayZorlaHata = req.url.endsWith("/ac");
        res.end(JSON.stringify({ detayZorlaHata: mockDurum.detayZorlaHata }));
        return;
      }
      if (req.url === "/_durum") {   // test yardimcisi
        res.end(JSON.stringify({
          initSayisi: mockDurum.initler.length,
          sonInit: mockDurum.initler[mockDurum.initler.length - 1] || null,
          sonToken: [...mockDurum.tokenlar.keys()].pop() || null,
          telegramSayisi: mockDurum.telegram.length,
          sonTelegram: mockDurum.telegram[mockDurum.telegram.length - 1] || null,
          telegramlar: mockDurum.telegram,
          imzaHatasi: mockDurum.imzaHatasi,
          epostaSayisi: mockDurum.epostalar.length,
          epostalar: mockDurum.epostalar,
          sonEposta: mockDurum.epostalar[mockDurum.epostalar.length - 1] || null,
          icDerleSayisi: mockDurum.icDerle.length,
          sonIcDerle: mockDurum.icDerle[mockDurum.icDerle.length - 1] || null,
        }));
        return;
      }
      if (/^\/bot/.test(req.url) && req.url.endsWith("/sendMessage")) {
        mockDurum.telegram.push(JSON.parse(govde || "{}"));
        res.end(JSON.stringify({ ok: true }));
        return;
      }
      // Resend mock (siparis yonetimi Faz 2) — worker RESEND_URL bunu gosterir.
      if (req.url === "/emails") {
        let g = {};
        try { g = JSON.parse(govde || "{}"); } catch (e) { /* bos */ }
        mockDurum.epostalar.push({
          to: g.to, subject: g.subject, html: g.html, from: g.from,
          auth: req.headers["authorization"] || "",
        });
        res.end(JSON.stringify({ id: "mock-email-" + mockDurum.epostalar.length }));
        return;
      }
      // onizleme ic-derle mock (parametrik STL) — worker ONIZLEME_TABAN bunu gosterir.
      // Ham (gzip'siz) binary STL doner; shop yonetim /stl bunu stream eder.
      if (req.url === "/api/onizleme/ic-derle") {
        let g = {};
        try { g = JSON.parse(govde || "{}"); } catch (e) { /* bos */ }
        mockDurum.icDerle.push({ anahtar: req.headers["x-ic-anahtar"] || "", aile: g.aile });
        const stl = Buffer.concat([Buffer.alloc(84, 0), Buffer.from("MOCKSTL-" + (g.aile || ""))]);
        res.setHeader("Content-Type", "application/octet-stream");
        res.end(stl);
        return;
      }
      if (req.url === "/payment/iyzipos/checkoutform/initialize/auth/ecom") {
        // IYZWSv2 imzasini BIZ de hesaplayip dogrula (worker'in HMAC kodunun testi)
        if (!imzaGecerli(req, govde)) {
          mockDurum.imzaHatasi++;
          res.statusCode = 401;
          res.end(JSON.stringify({ status: "failure", errorMessage: "imza gecersiz" }));
          return;
        }
        const b = JSON.parse(govde);
        const sepetToplam = (b.basketItems || [])
          .reduce((t, k) => t + parseFloat(k.price), 0);
        if (Math.abs(sepetToplam - parseFloat(b.price)) > 0.009) {
          res.statusCode = 400;
          res.end(JSON.stringify({ status: "failure", errorMessage: "basketItems toplami != price" }));
          return;
        }
        const token = "mocktoken-" + (mockDurum.initler.length + 1) + "-" +
          crypto.randomBytes(6).toString("hex");
        mockDurum.initler.push(b);
        mockDurum.tokenlar.set(token, {
          paidPrice: parseFloat(b.paidPrice), price: parseFloat(b.price),
          conversationId: b.conversationId, basketId: b.basketId,
        });
        res.end(JSON.stringify({
          status: "success", token,
          paymentPageUrl: "http://127.0.0.1:" + MOCK_PORT + "/odeme/" + token,
          conversationId: b.conversationId,
        }));
        return;
      }
      if (req.url === "/payment/iyzipos/checkoutform/auth/ecom/detail") {
        if (!imzaGecerli(req, govde)) {
          mockDurum.imzaHatasi++;
          res.statusCode = 401;
          res.end(JSON.stringify({ status: "failure", errorMessage: "imza gecersiz" }));
          return;
        }
        if (mockDurum.detayZorlaHata) {
          // 16 Tem canli bulgusunun birebiri: canli anahtar + sandbox URL -> 1001.
          res.end(JSON.stringify({ status: "failure", errorCode: "1001",
            errorMessage: "api bilgileri bulunamadi" }));
          return;
        }
        const b = JSON.parse(govde);
        const kayit = mockDurum.tokenlar.get(b.token);
        if (!kayit) {
          res.end(JSON.stringify({ status: "failure", errorCode: "5001",
            errorMessage: "token bulunamadi" }));
          return;
        }
        res.end(JSON.stringify({
          status: "success", paymentStatus: "SUCCESS",
          paymentId: "MOCKPAY-" + b.token.slice(-6),
          paidPrice: kayit.paidPrice, price: kayit.price,
          conversationId: kayit.conversationId, basketId: kayit.basketId,
          fraudStatus: 1,
        }));
        return;
      }
      res.statusCode = 404;
      res.end(JSON.stringify({ hata: "mock bilinmeyen yol: " + req.url }));
    });
  });
  return new Promise((coz) => sunucu.listen(MOCK_PORT, "127.0.0.1", () => coz(sunucu)));
}

function imzaGecerli(req, govde) {
  const yetki = req.headers["authorization"] || "";
  if (!yetki.startsWith("IYZWSv2 ")) { return false; }
  const coz = Buffer.from(yetki.slice(8), "base64").toString("utf8");
  const m = /^apiKey:(.+)&randomKey:(.+)&signature:([0-9a-f]+)$/.exec(coz);
  if (!m || m[1] !== TEST_API_KEY) { return false; }
  const beklenen = crypto.createHmac("sha256", TEST_SECRET)
    .update(m[2] + req.url + govde).digest("hex");
  return m[3] === beklenen;
}

// ---------------------------------------------------------------- yerel D1 kurulum

function d1Kur() {
  // Deterministik test: eski yerel durum silinir, gercek sema + test urunleri kurulur.
  fs.rmSync(path.join(SHOP, ".wrangler"), { recursive: true, force: true });
  const semaYol = path.join(KOK, "tools", "d1-sema.sql");
  const p = spawnSync("npx", ["--yes", "wrangler@4", "d1", "execute", "pruvo-katalog",
    "--local", "--file", semaYol], { cwd: SHOP, encoding: "utf8" });
  if (p.status !== 0) {
    throw new Error("sema kurulamadi:\n" + ((p.stdout || "") + (p.stderr || "")).slice(-1500));
  }
  wranglerD1(
    "INSERT INTO urunler (id,hash,seq,baslik,kategori,marka,fiyat,parametrik,hs) VALUES " +
    "('test-urun-a','h1',1,'Test Urun A (kalici)','Marin','[]','850 TL',0,''), " +
    "('test-urun-b','h2',2,'Test Urun B (binlik)','Otomobil','[]','1.250 TL',0,''), " +
    "('test-parametrik','h3',3,'Test Olcuye Ozel','Tamirat','[]','',1,''), " +
    "('test-fiyatsiz','h4',4,'Test Fiyatsiz','Ev','[]','',0,''), " +
    // test 8 icin: 100 TL (katsayi tablosu birebir) ve 333 TL (spec'teki kusurat ornegi)
    "('test-urun-100','h5',5,'Test Urun 100 TL','Ev','[]','100 TL',0,''), " +
    "('test-urun-333','h6',6,'Test Urun 333 TL','Ev','[]','333 TL',0,''), " +
    // test 10 (kargo) icin kurusu tutturan fiyatlar: 103 PETG+'Diger' = 15398,5 -> 15399 kurus
    // (…,99 biten tek dogal yol: tamsayi TL fiyatlar 100'un, katsayilar 5'in katinda kurus
    // uretir), 99 PETG+'Diger' = 14800,5 -> 14801 kurus (…,01 icin ayni oyun).
    "('test-kargo-103','h7',7,'Test Kargo 103 TL','Ev','[]','103 TL',0,''), " +
    "('test-kargo-2346','h8',8,'Test Kargo 2346 TL','Ev','[]','2.346 TL',0,''), " +
    "('test-kargo-2500','h9',9,'Test Kargo 2500 TL','Ev','[]','2.500 TL',0,''), " +
    "('test-kargo-99','h10',10,'Test Kargo 99 TL','Ev','[]','99 TL',0,''), " +
    "('test-kargo-2352','h11',11,'Test Kargo 2352 TL','Ev','[]','2.352 TL',0,''), " +
    // test 14 (KDV) spec ornegi: 75 PLA + kargo 250 = brut 325,00 -> net 270,83 + KDV 54,17
    "('test-kdv-75','h12',12,'Test KDV 75 TL','Ev','[]','75 TL',0,''), " +
    // test 5 (parametrik kanal ACIK): id'si GERCEK semayla eslesen sari urun — sunucu
    // SEMALAR.get(id) ile bulur, fiyati kendisi hesaplar (taban fiyat semadan, 150 TL kutu).
    "('olcuye-ozel-kutu-organizer','h13',13,'Test Kutu (semali sari)','Jeneratör','[]','',1,''), " +
    // test konfigur (dekor konfiguratoru): kurt heykeli D1'de parametrik=0 + sabit '150 TL'
    // gorunur; konfigur SEMASI asagida `konfigur` KOLONUNA yazilir (FAZ 4: fiyat kaynagi
    // artik bu kolon; kolon bos kalirsa kalem fail-closed 400 alir, sabit 150 TL'ye DUSMEZ).
    "('kurt-heykeli-serit-dekoratif-figur','h14',14,'Test Kurt (konfigur)','Skan Art','[]','150 TL',0,'');"
  );
  // konfigur semasi GERCEK katalogdan (urunler.json) — d1-sync.py'nin canliya yazdiginin ayni.
  const kurtKayit = JSON.parse(fs.readFileSync(path.join(KOK, "urunler.json"), "utf8"))
    .find((u) => u.id === "kurt-heykeli-serit-dekoratif-figur");
  if (!kurtKayit || !kurtKayit.konfigur) {
    throw new Error("kurt-heykeli konfiguru urunler.json'da bulunamadi (fikstur bayat)");
  }
  wranglerD1("UPDATE urunler SET konfigur = '" + JSON.stringify(kurtKayit.konfigur) +
             "' WHERE id = 'kurt-heykeli-serit-dekoratif-figur';");
  // test 24 (e-posta link + kapak resmi): gorsel kolonu DOLU / BOS(NULL) / enjekte-baslik.
  // Ayri INSERT (gorsel kolonu ile) — ustteki buyuk INSERT'e dokunmadan. XSS urununde baslikta
  // <script> + tirnak var: e-postada KACISLI cikmali. XSS urunun gorseli YOK (img sayisi 1 kalsin).
  wranglerD1(
    "INSERT INTO urunler (id,hash,seq,baslik,kategori,marka,fiyat,parametrik,hs,gorsel) VALUES " +
    "('test-resim-var','h20',20,'Test Resimli Urun','Ev','[]','100 TL',0,''," +
      "'https://media.pruvo3d.com/urunler/test-resim-var-1.jpg'), " +
    "('test-resim-yok','h21',21,'Test Resimsiz Urun','Ev','[]','100 TL',0,'',NULL), " +
    "('test-eposta-xss','h22',22,'Zararlı <script>alert(''x'')</script> \"Baslik\"'," +
      "'Ev','[]','100 TL',0,'',NULL);"
  );
}

// Yerel R2 taklidi (siparis yonetimi /stl ucu): wrangler dev --local, r2 binding'ini
// .wrangler/state altinda simule eder; ayni state'e --local put ile fixture konur.
// d1Kur() .wrangler'i sildigi icin ONDAN SONRA cagrilir.
// COK-PARCA duzeni (mimar duzeltme turu): anahtar stl/<urun-id>/<parca>.stl —
// test-urun-a TEK parca (normalize klasor), test-urun-b IKI parca, test-urun-100 dosyasiz.
const R2_PARCALAR = [
  ["stl/test-urun-a/test-urun-a.stl", "R2TESTSTL test-urun-a uretim dosyasi"],
  ["stl/test-urun-b/govde.stl", "R2TESTSTL b govde parcasi"],
  ["stl/test-urun-b/kapak.stl", "R2TESTSTL b kapak parcasi"],
];
function r2Kur() {
  const dosya = path.join(SHOP, ".test-stl-fixture.stl");
  for (const [anahtar, icerik] of R2_PARCALAR) {
    fs.writeFileSync(dosya, icerik);
    const p = spawnSync("npx", ["--yes", "wrangler@4", "r2", "object", "put",
      "pruvo-ozel/" + anahtar, "--file", dosya, "--local"],
      { cwd: SHOP, encoding: "utf8" });
    if (p.status !== 0) {
      fs.unlinkSync(dosya);
      throw new Error("yerel R2 fixture kurulamadi (" + anahtar + "):\n" +
        ((p.stdout || "") + (p.stderr || "")).slice(-1000));
    }
  }
  fs.unlinkSync(dosya);
}

// ---------------------------------------------------------------- worker'i kostur

let workerSurec = null;
let workerLog = "";

/**
 * 🔴 OLCUM KAPISI — bu dosyada worker'i baslatan tum yollar (main, test23, --sandbox)
 * `workerBaslat()` uzerinden gectigi icin kapi da hepsinde uygulanir.
 *
 * Neyi onler: `wrangler.toml`'daki [vars] GERCEK Meta piksel ID'si + GERCEK GA4 mulk
 * ID'si `wrangler dev`e oldugu gibi yuklenir. Bir CAPI token'i/GA4 secret'i sizarsa kabul
 * testi TEK KOSUDA gercek piksele duzinelerce SAHTE Purchase basar (reklam optimizasyonu
 * bozulur, geri alinamaz).
 *
 * KAPSAM (tam liste — fazlasini iddia etme): process.env + shop/.dev.vars + shop/.env +
 * shop/.env.local. `.env`/`.env.local` DAHIL cunku wrangler 4.112'de `.dev.vars` yoksa
 * bunlari SECRET olarak yukluyor ("Using secrets defined in .env").
 * KAPSAM DISI: uzak worker'a `wrangler secret put` ile basilmis secret'lar, shop/ disindaki
 * .env dosyalari, wrangler'in ileride ekleyebilecegi yeni kaynaklar (surum yukseltmesinde
 * shop/test/olcum-kapisi.cjs'teki liste GOZDEN GECIRILMELI).
 *
 * Davranis: anahtar bulunursa test SESSIZCE ATLAMAZ — gurultuyle patlar. Anahtar yoksa
 * da kimlikler yine sahte degerlerle EZILIR (ikinci katman).
 */
function olcumKapisiUygula(ekstraVar) {
  const { TARANAN_DOSYALAR } = require("./olcum-kapisi.cjs");
  const dosyalar = {};
  for (const ad of TARANAN_DOSYALAR) {
    const yol = path.join(SHOP, ad);
    dosyalar[ad] = fs.existsSync(yol) ? fs.readFileSync(yol, "utf8") : null;
  }
  const kapi = olcumKapisi({
    wranglerToml: fs.readFileSync(path.join(SHOP, "wrangler.toml"), "utf8"),
    dosyalar: dosyalar,
    ortam: process.env,
  });
  if (!kapi.ok) {
    console.error("\n🔴 OLCUM KAPISI — KABUL TESTI BASLATILMADI (fail-closed):");
    for (const s of kapi.sebepler) { console.error("   • " + s); }
    console.error("\n   Sebep: yerel test GERCEK Meta pikseline/GA4 mulkune SAHTE Purchase");
    console.error("   basabilirdi; bu reklam optimizasyonunu kalici bicimde bozar.");
    console.error("   Ayrinti: shop/test/olcum-kapisi.cjs\n");
    throw new Error("olcum kapisi: gercek olcum anahtari algilandi — test kosmayi reddetti");
  }
  // Ikinci katman: kimlikleri EZ (kullanicinin verdigi degerlerden SONRA -> kapi kazanir).
  return { ...ekstraVar, ...kapi.degiskenler };
}

// 🔴 YEREL TEST YAPILANDIRMASI (22 Ara 2026, OLCULDU): 17 Eyl'de eklenen BASLAT_RATE_LIMIT
// (IP basina 10 siparis baslatma / 60 sn) yerel `wrangler dev`de de UYGULANIR. Bu takim tek
// IP'den dakikada 10'dan cok /baslat cagirir -> 11. cagridan sonrasi 429 alir ve takimin cogu
// (kargo, havale, KDV, konfigur odemesi ...) sessizce OLCULEMEZ kaliyordu (12 gecti / 18 kaldi).
// Cozum: YALNIZ bu takimin yerel sunucusu icin, wrangler.toml'un bayt kopyasinda o TEK blogun
// tavani yukseltilir. Uretim yapilandirmasi (shop/wrangler.toml) DEGISMEZ; tavanin kendisini
// shop/test/baslat-hiz-siniri.mjs olcer. Blok kaynakta TAM 1 kez bulunamazsa takim BASLAMAZ
// (fail-closed: bayat varsayimla "olctum" denmez).
const KABUL_TOML = path.join(SHOP, ".wrangler-kabul-test.toml");
const BASLAT_TAVAN_BLOGU = 'name = "BASLAT_RATE_LIMIT"\ntype = "ratelimit"\nnamespace_id = "1003"\n' +
  "simple = { limit = 10, period = 60 }";
function kabulTomlYaz() {
  const kaynak = fs.readFileSync(path.join(SHOP, "wrangler.toml"), "utf8");
  if (kaynak.split(BASLAT_TAVAN_BLOGU).length !== 2) {
    throw new Error("kabul: wrangler.toml'da BASLAT_RATE_LIMIT blogu (10/60) TAM 1 kez bulunamadi — " +
      "yerel test yapilandirmasi uretilemedi; blok degistiyse bu sabiti de guncelle");
  }
  fs.writeFileSync(KABUL_TOML, kaynak.replace(BASLAT_TAVAN_BLOGU,
    BASLAT_TAVAN_BLOGU.replace("limit = 10,", "limit = 100000,")));
}
function kabulTomlSil() {
  try { fs.unlinkSync(KABUL_TOML); } catch (e) { /* yoksa is yok */ }
}
process.on("exit", kabulTomlSil);

async function workerBaslat(ekstraVar) {
  const guvenliVar = olcumKapisiUygula(ekstraVar || {});
  kabulTomlYaz();
  const args = ["--yes", "wrangler@4", "dev", "--local", "--config", KABUL_TOML,
                "--port", String(WORKER_PORT)];
  for (const [k, v] of Object.entries(guvenliVar)) { args.push("--var", k + ":" + v); }
  workerSurec = spawn("npx", args, { cwd: SHOP, stdio: ["ignore", "pipe", "pipe"] });
  workerSurec.stdout.on("data", (c) => { workerLog += c; });
  workerSurec.stderr.on("data", (c) => { workerLog += c; });
  // Saglik yoklamasi: bilinmeyen uc -> 404 JSON. Worker AYAKTA ama secenekler.js import'u
  // patlamissa fetch() 500 doner (modul yuklenemez) — o yuzden 404 bekleniyor, "cevap veriyor"
  // degil: bozuk bundle'i ayakta sanip testleri anlamsiz hatalarla dusurmesin.
  // 404 govdesi de dogrulanir ("bulunamadi"): port BASKA bir surecte kaldiysa (16 Tem'de
  // yasandi — ayni portta yabanci bir python sunucusu vardi) onun 404'u worker sanilip
  // tum testler anlamsiz 404'le dusuyordu; simdi erken ve anlasilir patlar.
  for (let i = 0; i < 120; i++) {
    await bekle(1000);
    try {
      const r = await istekHam("GET", WORKER_UC + "/_saglik");
      if (r.kod === 404 && r.metin.includes("bulunamadi")) { return; }
      if (r.kod === 404) {
        throw new Error("port " + WORKER_PORT + " BASKA bir surecte (404 govdesi worker'in " +
          "degil: " + r.metin.slice(0, 120) + ") — KABUL_WORKER_PORT ile bos port sec");
      }
      if (r.kod === 500) {
        throw new Error("worker ayakta ama modul yuklenemiyor (secenekler.js import?):\n" +
          workerLog.slice(-2000));
      }
    } catch (e) {
      if (String(e.message).includes("modul yuklenemiyor") ||
          String(e.message).includes("BASKA bir surecte")) { throw e; }
    }
    if (workerSurec.exitCode !== null) { break; }
  }
  throw new Error("wrangler dev ayaga kalkmadi:\n" + workerLog.slice(-2000));
}
function workerDurdur() {
  if (workerSurec && workerSurec.exitCode === null) { workerSurec.kill("SIGTERM"); }
  kabulTomlSil();
}

// ---------------------------------------------------------------- ortak istekler

const MUSTERI = { ad: "Test Musteri", tel: "05321234567", eposta: "test@pruvo3d.com",
  adres: "Test Mah. Deneme Sok. No:1 D:2", sehir: "Mugla", tckn: "" };

async function baslatIstek(sepet, ekstra) {
  // sozlesme_onay varsayilan TRUE (kalem 9 sunucu zorunlulugu — tum eski testler onayli
  // musteri gibi davranir); onaysiz senaryo icin ekstra={sozlesme_onay: undefined} gecilir
  // (JSON.stringify undefined alani atar -> alan hic gitmez).
  return istekJson("POST", WORKER_UC + "/baslat",
    Object.assign({ musteri: MUSTERI, sepet, sozlesme_onay: true }, ekstra || {}));
}
async function donusIstek(token) {
  return istekHam("POST", WORKER_UC + "/donus",
    { "Content-Type": "application/x-www-form-urlencoded" },
    new URLSearchParams({ token }).toString());
}
async function mockOku() {
  return (await istekJson("GET", "http://127.0.0.1:" + MOCK_PORT + "/_durum")).govde;
}

// ---------------------------------------------------------------- TESTLER (mock)

async function test1FiyatButunlugu() {
  // Istemci 1 TL'lik sahte tutar(lar) gonderir -> worker D1 fiyati x katsayi x adet hesaplar.
  // TPU = ASA (29 Ara): 850 x 1.60 = 1360,00. Kusurat korunumu test 8'de (333 x 1.30).
  const toplamKurus = beklenenKurus("850 TL", "PETG", "Siyah", 2) +
    beklenenKurus("1.250 TL", "PLA", "Siyah", 1) +
    beklenenKurus("850 TL", "TPU", "Siyah", 1);
  const beklenen = kurusMetin(toplamKurus);
  const c = await baslatIstek(
    [{ id: "test-urun-a", malzeme: "PETG", renk: "Siyah", adet: 2, tutar: 1, fiyat: 1 },
     { id: "test-urun-b", malzeme: "PLA", renk: "Siyah", adet: 1, tutar: 1 },
     { id: "test-urun-a", malzeme: "TPU", renk: "Siyah", adet: 1, tutar: 1 }],
    { tutar: 1, toplam: 1, paidPrice: 1 });
  if (c.kod !== 200 || !c.govde.url || !c.govde.no) {
    return rapor("1 fiyat butunlugu", false, "baslat cevabi: " + c.kod + " " + JSON.stringify(c.govde));
  }
  const m = await mockOku();
  const init = m.sonInit;
  // Tutar METIN olarak da dogrulanir ("1317.5" degil "1317.50" gitmeli) — iyzico kurus bekler.
  const satirlar = d1Sorgu("SELECT tutar_kurus, durum FROM siparisler WHERE siparis_no = '" +
    c.govde.no + "'");
  // basketItems price toplami = price (iyzico kurali; tutmazsa oturum canlida reddedilir)
  const kalemToplam = (init.basketItems || [])
    .reduce((t, b) => t + Math.round(parseFloat(b.price) * 100), 0);
  const ok = init.price === beklenen && init.paidPrice === beklenen &&
    init.price !== "1" && satirlar.length === 1 &&
    satirlar[0].tutar_kurus === toplamKurus && satirlar[0].durum === "bekliyor" &&
    kalemToplam === toplamKurus && m.imzaHatasi === 0;
  rapor("1 fiyat butunlugu", ok,
    "iyzico oturum tutari=" + init.price + " (beklenen " + beklenen +
    ", istemcinin yolladigi sahte tutar=1 YOK SAYILDI); kalem toplami=" +
    kurusMetin(kalemToplam) + "; D1 satiri=" + JSON.stringify(satirlar[0] || null));
  return c.govde.no;
}

async function test2SahteCallback() {
  const once = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  const c = await donusIstek("uydurma-token-deneme-123");
  const sonra = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  const odendi = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler WHERE durum='odendi'")[0].n;
  const ok = c.kod === 404 && once === sonra && odendi === 0;
  rapor("2 sahte callback reddi", ok,
    "HTTP " + c.kod + " (beklenen 404); siparis sayisi " + once + "->" + sonra +
    "; odendi=" + odendi);
}

async function test4mUctanUcaMock(siparisNo) {
  const m = await mockOku();
  const token = m.sonToken;
  const c = await donusIstek(token);
  const satir = d1Sorgu("SELECT durum, iyzico_odeme_id, tutar_kurus FROM siparisler " +
    "WHERE siparis_no = '" + siparisNo + "'")[0] || {};
  const m2 = await mockOku();
  const ok = c.kod === 303 && c.yer.includes("siparis=ok") && c.yer.includes(siparisNo) &&
    satir.durum === "odendi" && String(satir.iyzico_odeme_id || "").startsWith("MOCKPAY-") &&
    m2.telegramSayisi === 1 &&
    String((m2.sonTelegram || {}).text || "").includes(siparisNo);
  rapor("4m uctan uca (mock iyzico)", ok,
    "callback 303->" + c.yer + "; D1: " + JSON.stringify(satir) +
    "; telegram bildirimi=" + m2.telegramSayisi);
  return token;
}

async function test3Idempotens(siparisNo, token) {
  const c = await donusIstek(token);          // AYNI token IKINCI kez
  const sayi = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler WHERE token = '" + token + "'")[0].n;
  const m = await mockOku();
  const ok = c.kod === 303 && sayi === 1 && m.telegramSayisi === 1;
  rapor("3 idempotens", ok,
    "ayni token 2. kez islendi: siparis kaydi=" + sayi + " (beklenen 1), " +
    "telegram bildirimi=" + m.telegramSayisi + " (beklenen 1, tekrarlanmadi)");
}

/** MUSTERI NOTU — iki site INSERT yolu, 500 siniri, bos not ve HTML kacislamasi. */
async function testMusteriNotu() {
  const hatalar = [];
  const kalem = [{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }];
  const kotuNot = "<img src=x onerror=alert(1)>\nTeslimden önce arayın";

  const epostaOnce = (await mockOku()).epostaSayisi;
  const kart = await baslatIstek(kalem, { musteri_notu: kotuNot });
  const kartToken = (await mockOku()).sonToken;
  const kartSatir = kart.govde.no ? d1Sorgu(
    "SELECT musteri_notu FROM siparisler WHERE siparis_no = '" + kart.govde.no + "'")[0] : null;
  if (kart.kod !== 200 || !kartSatir || kartSatir.musteri_notu !== kotuNot) {
    hatalar.push("kart D1 notu=" + JSON.stringify(kartSatir) + " HTTP=" + kart.kod);
  }
  const donus = kartToken ? await donusIstek(kartToken) : { kod: 0 };
  await bekle(250);
  const kartMock = await mockOku();
  const kartTelegram = String((kartMock.sonTelegram || {}).text || "");
  if (donus.kod !== 303 || !kartTelegram.includes("Not: " + kotuNot)) {
    hatalar.push("kart Telegram notu eksik: " + kartTelegram.slice(-120));
  }
  const yeniEpostalar = (kartMock.epostalar || []).slice(epostaOnce);
  const musteriE = yeniEpostalar.find((e) => (e.to || []).includes(MUSTERI.eposta));
  const saticiE = yeniEpostalar.find((e) => (e.to || []).includes(TEST_BILDIRIM));
  if (!saticiE || String(saticiE.html || "").includes("<img src=x") ||
      !String(saticiE.html || "").includes("&lt;img src=x onerror=alert(1)&gt;")) {
    hatalar.push("satıcı e-postasında not kacisi yok");
  }
  if (musteriE && String(musteriE.html || "").includes("Teslimden önce arayın")) {
    hatalar.push("musteri kopyasina musteri_notu sizdi");
  }

  const havaleNot = "Havale notu\nikinci satır";
  const havale = await baslatIstek(kalem, { odeme: "havale", musteri_notu: havaleNot });
  await bekle(150);
  const havaleSatir = havale.govde.no ? d1Sorgu(
    "SELECT musteri_notu FROM siparisler WHERE siparis_no = '" + havale.govde.no + "'")[0] : null;
  const havaleTelegram = String(((await mockOku()).sonTelegram || {}).text || "");
  if (havale.kod !== 200 || !havaleSatir || havaleSatir.musteri_notu !== havaleNot ||
      !havaleTelegram.includes("Not: " + havaleNot)) {
    hatalar.push("havale D1/Telegram notu eksik: " + JSON.stringify(havaleSatir));
  }

  const sayiOnce = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  const uzun = await baslatIstek(kalem, { musteri_notu: "x".repeat(501) });
  const sayiSonra = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  if (uzun.kod !== 400 || uzun.govde.hata !== "not-uzun" || sayiOnce !== sayiSonra) {
    hatalar.push("501 siniri=" + uzun.kod + "/" + uzun.govde.hata + " satir=" + sayiOnce + "->" + sayiSonra);
  }

  const tamNot = "y".repeat(499) + "\n";
  const tam = await baslatIstek(kalem, { musteri_notu: tamNot });
  const tamSatir = tam.govde.no ? d1Sorgu(
    "SELECT musteri_notu FROM siparisler WHERE siparis_no = '" + tam.govde.no + "'")[0] : null;
  if (tam.kod !== 200 || !tamSatir || tamSatir.musteri_notu !== "y".repeat(499)) {
    hatalar.push("500 karakter gecmedi/temizlenmedi: " + tam.kod + " " + JSON.stringify(tamSatir));
  }

  const bos = await baslatIstek(kalem, { odeme: "havale", musteri_notu: "" });
  const bosSatir = bos.govde.no ? d1Sorgu(
    "SELECT musteri_notu FROM siparisler WHERE siparis_no = '" + bos.govde.no + "'")[0] : null;
  if (bos.kod !== 200 || !bosSatir || bosSatir.musteri_notu !== "") {
    hatalar.push("bos not siparisi dustu: " + bos.kod + " " + JSON.stringify(bosSatir));
  }

  const liste = await yonetIstek("GET", "/liste", null, undefined);
  const panelSiparis = (liste.govde.siparisler || []).find((s) => s.siparis_no === kart.govde.no);
  const panel = await istekHam("GET", WORKER_UC + "/yonet", { "X-Yonet-Anahtar": TEST_YONET });
  const scriptBas = panel.metin.lastIndexOf("<script>");
  const scriptSon = panel.metin.lastIndexOf("</script>");
  let panelHtml = "";
  if (panelSiparis && scriptBas >= 0 && scriptSon > scriptBas) {
    const elemanlar = {};
    const belge = { getElementById: (id) => {
      if (!elemanlar[id]) elemanlar[id] = { value: "", innerHTML: "", style: {},
        querySelectorAll: () => [] };
      return elemanlar[id];
    } };
    const baglam = { document: belge, fetch: async () => ({ status: 200,
      json: async () => ({ siparisler: [] }) }), navigator: {}, alert: () => {},
      confirm: () => true, console: console, encodeURIComponent: encodeURIComponent };
    vm.runInNewContext(panel.metin.slice(scriptBas + 8, scriptSon) +
      "\n;globalThis.__kartHtml=kartHtml;", baglam);
    panelHtml = baglam.__kartHtml({ ...panelSiparis, kalemler: [], izinli_gecisler: [] });
  }
  if (!panelSiparis || panelSiparis.musteri_notu !== kotuNot || panelHtml.includes("<img src=x") ||
      !panelHtml.includes("&lt;img src=x onerror=alert(1)&gt;")) {
    hatalar.push("panel notu/kaçışı eksik: " + panelHtml.slice(0, 160));
  }

  rapor("MUSTERI NOTU uctan-uca + sinir + kacislama", hatalar.length === 0,
    "kart+havale D1; 501=400 not-uzun; 500/bos gecti; panel+satici e-posta kacisli" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 8 — KATSAYI DOGRULUGU (Okan uyarisi: baska oturumlar yanlis hesapladi).
 *  Beklenen degerler SPEC'ten SABIT yazilir (secenekler.js'ten TURETILMEZ): katsayi tablosu
 *  yanlis degistirilirse test bunu yakalamali, sessizce yeni degeri onaylamamali. */
async function test8KatsayiDogrulugu() {
  // Spec: 100 TL'lik urun -> PLA 100 / PETG 130 / TPU 160 / ASA 160 (TPU = ASA, 29 Ara).
  // Karbon Katkili KALDIRILDI (Okan, 16 Tem — 1ca4aab): muhendislik malzemesi, WhatsApp
  // kanalindan gider; asagida REDDEDILDIGI ayrica sinanir.
  // 🔴 ABS (Okan, 14 Agu) GERI ACILDI ve fiyati ASA ile BIREBIR — ama KATEGORIYE BAGLI:
  // test-urun-100 "Ev" kategorisindedir ve ABS orada SUNULMAZ. Bu yuzden ABS bu SPEC
  // tablosuna GIRMEZ; asagida IKI eksende ayri ayri sinanir (haric kategoride RED,
  // dahil kategoride KABUL + ASA ile ayni tutar).
  const SPEC = { "PLA": "100.00", "PETG": "130.00", "TPU": "160.00", "ASA": "160.00" };
  const hatalar = [];
  const olculen = {};
  // NOT: katsayi URUN KALEMININ fiyatinda sinanir (basketItems[0].price) — init.price artik
  // TAHSILAT (urun + varsa kargo; 2.500 TL alti sepette +250,00). Kargonun kendisi test 10'da.
  const urunKalemi = (init) => ((init || {}).basketItems || [])
    .filter((b) => b.id !== "gonderim")[0] || {};
  for (const malzeme of Object.keys(SPEC)) {
    const c = await baslatIstek([{ id: "test-urun-100", malzeme: malzeme, renk: "Siyah", adet: 1 }]);
    const init = (await mockOku()).sonInit;
    const p = c.kod === 200 && init ? urunKalemi(init).price : "HATA/" + c.kod;
    olculen[malzeme] = p;
    if (p !== SPEC[malzeme]) {
      hatalar.push(malzeme + ": " + p + " (olmasi gereken " + SPEC[malzeme] + ")");
    }
  }

  // Kusurat + ADET: 333 x 1.30 = 432,90 (yuvarlama YOK); x3 = 1.298,70 (ara yuvarlama da yok —
  // yuvarlansaydi 1.299,00 olurdu).
  const ck = await baslatIstek([{ id: "test-urun-333", malzeme: "PETG", renk: "Siyah", adet: 3 }]);
  const kusurat = ck.kod === 200 ? urunKalemi((await mockOku()).sonInit).price : "HATA/" + ck.kod;
  if (kusurat !== "1298.70") { hatalar.push("333x1.30x3: " + kusurat + " (olmasi gereken 1298.70)"); }
  const sK = d1Sorgu("SELECT tutar_kurus FROM siparisler WHERE siparis_no = '" +
    (ck.govde || {}).no + "'")[0];
  if (!sK || sK.tutar_kurus !== 129870) {
    hatalar.push("D1 tutar_kurus: " + JSON.stringify(sK) + " (olmasi gereken 129870)");
  }

  // "Diger" renk +%15 katsayidan SONRA (Okan, 16 Tem): 333 -> PETG 432,90 -> x1.15 = 497,835
  // -> 497,84 (yarim kurus tahsil edilemez). Sira ters olsaydi 333x1.15=382,95 -> x1.30 = ayni
  // sonuc verir; bu yuzden sira testi ADET'le birlestirilmez, D1 kurusu birebir sinanir.
  const cd = await baslatIstek([{ id: "test-urun-333", malzeme: "PETG", renk: "Diğer",
                                  renk_ozel: "mor", adet: 1 }]);
  const digerFiyat = cd.kod === 200 ? urunKalemi((await mockOku()).sonInit).price : "HATA/" + cd.kod;
  if (digerFiyat !== "497.84") {
    hatalar.push("333 PETG 'Diger': " + digerFiyat + " (olmasi gereken 497.84)");
  }
  // "Diger" secilip renk metni bos gelirse REDDEDILIR (uretim ne basacagini bilemez)
  const cbos = await baslatIstek([{ id: "test-urun-333", malzeme: "PETG", renk: "Diğer", adet: 1 }]);
  if (cbos.kod !== 400) { hatalar.push("'Diger' + bos renk metni: " + cbos.kod + " (400 olmali)"); }

  // KALDIRILAN MALZEME (Okan, 16 Tem): Karbon Katkili secenek DEGIL -> istemci elle
  // gonderse bile Worker REDDETMELI (malzeme listesi secenekler.js'ten okunur, ikinci
  // kopya yok). Sessizce PLA fiyatina dusup baska malzeme tahsil etmek OLMAZ.
  const kaldirilan = [];
  for (const m of ["Karbon Katkılı"]) {
    const r = await baslatIstek([{ id: "test-urun-100", malzeme: m, renk: "Siyah", adet: 1 }]);
    kaldirilan.push(m + "->" + r.kod + "/" + (r.govde.hata || "?"));
    if (r.kod !== 400 || r.govde.hata !== "gecersiz-malzeme") {
      hatalar.push("kaldirilan malzeme " + m + " reddedilmedi: " + r.kod + " " +
                   JSON.stringify(r.govde));
    }
  }

  // 🔴 ABS x KATEGORI (Okan, 14 Agu) — UI'dan gizlemek odeme yolunu KAPATMAZ; istemci
  // dogrudan istek gonderse bile karar SUNUCUDA verilir (secenekler.js
  // FILAMENT_KATEGORI_HARIC tek kaynagi). Iki yon de olculur, yoksa "hepsini reddet"
  // ya da "hepsini kabul et" mutantlarindan biri sessizce gecerdi.
  const rAbsHaric = await baslatIstek([{ id: "test-urun-100", malzeme: "ABS", renk: "Siyah",
                                         adet: 1 }]);
  kaldirilan.push("ABS@Ev->" + rAbsHaric.kod + "/" + (rAbsHaric.govde.hata || "?"));
  if (rAbsHaric.kod !== 400 || rAbsHaric.govde.hata !== "malzeme-kategori") {
    hatalar.push("haric kategoride (Ev) ABS reddedilmedi: " + rAbsHaric.kod + " " +
                 JSON.stringify(rAbsHaric.govde));
  }
  // Dahil kategori: test-urun-a "Marin" / 850 TL -> ABS = ASA = 850 x 1,60 = 1360,00.
  // SABIT beklenen (SPEC'ten), secenekler.js'ten TURETILMEZ.
  const rAbsDahil = await baslatIstek([{ id: "test-urun-a", malzeme: "ABS", renk: "Siyah",
                                         adet: 1 }]);
  const absFiyat = rAbsDahil.kod === 200
    ? urunKalemi((await mockOku()).sonInit).price : "HATA/" + rAbsDahil.kod;
  kaldirilan.push("ABS@Marin->" + rAbsDahil.kod + "/" + absFiyat);
  if (absFiyat !== "1360.00") {
    hatalar.push("dahil kategoride (Marin) ABS fiyati: " + absFiyat + " (olmasi gereken " +
                 "1360.00 = ASA ile ayni)");
  }
  const rAsaDahil = await baslatIstek([{ id: "test-urun-a", malzeme: "ASA", renk: "Siyah",
                                         adet: 1 }]);
  const asaFiyat = rAsaDahil.kod === 200
    ? urunKalemi((await mockOku()).sonInit).price : "HATA/" + rAsaDahil.kod;
  if (absFiyat !== asaFiyat) {
    hatalar.push("ABS (" + absFiyat + ") ile ASA (" + asaFiyat + ") tutari AYRISTI");
  }

  // ADET ARALIGI (1-99): aralik disi SESSIZCE kirpilmaz, REDDEDILIR
  const cAdet = [];
  for (const a of [0, 100, 2.5, -3]) {
    const r = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: a }]);
    cAdet.push(a + "->" + r.kod);
    if (r.kod !== 400) { hatalar.push("adet " + a + ": " + r.kod + " (400 olmali)"); }
  }
  // 99 gecerli sinir — kabul edilmeli
  const c99 = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 99 }]);
  const p99 = c99.kod === 200 ? urunKalemi((await mockOku()).sonInit).price : "HATA/" + c99.kod;
  if (p99 !== "9900.00") { hatalar.push("adet 99: " + p99 + " (olmasi gereken 9900.00)"); }

  rapor("8 katsayi dogrulugu", hatalar.length === 0,
    "100 TL urun -> " + Object.keys(olculen).map((k) => k + " " + olculen[k]).join(" / ") +
    "; 333x1.30x3 = " + kusurat + " (D1 kurus=" + (sK ? sK.tutar_kurus : "?") + ")" +
    "; 'Diger' renk = " + digerFiyat + "; kaldirilan: " + kaldirilan.join(" ") +
    "; adet reddi: " + cAdet.join(" ") + "; adet 99 = " + p99 +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 9 — PARAMETRIK ALTYAPI (sari seri sunucu-tarafi yeniden hesabi).
 *  Kanal bugun KAPALI (SECENEK.PARAMETRIK_ODEME_ACIK=false; taban fiyatlar 18/18 null) — o
 *  yuzden test 5 HTTP'de "reddedildi"yi sinar; bu test ise ACILDIGINDA calisacak KODU sinar:
 *   a) semalar.js <-> jenerator/urunler/ birebir (yeni sema eklenip liste guncellenmezse
 *      sessizce "sema yok -> red"e dusmesin),
 *   b) sunucu hesabi istemcinin gonderdigi hacim/fiyati YOK SAYAR ve konfiguratorun
 *      fiyatiyla birebir ayni cikar; aralik/bilinmeyen parametre reddedilir,
 *   c) worker bundle'i JSON semalar + hacim.js + konfigurator.js ile GERCEKTEN kurulabiliyor
 *      (dry-run deploy) — import zinciri ancak canliya cikarken patlamasin. */
async function test9ParametrikAltyapi(secenekler) {
  const hatalar = [];
  // (c) `npx wrangler@4 deploy --dry-run` AG + IKILI INDIRME ister -> deterministik alt
  // kumede ATLANIR (bkz. dosya basi "TESTIN IKIYE AYRILMASI"). Tam kosumda hep koşar.
  const bundleDeneme = !(secenekler && secenekler.bundlesiz);

  // (a) sema kapsami — semalar.js'teki import yollari ile dizin birebir mi?
  const semaKaynak = fs.readFileSync(path.join(SHOP, "src", "semalar.js"), "utf8");
  const listelenen = new Set(
    [...semaKaynak.matchAll(/jenerator\/urunler\/([a-z0-9-]+)\.json/g)].map((m) => m[1]));
  const dizin = new Set(fs.readdirSync(path.join(KOK, "jenerator", "urunler"))
    .filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)));
  const eksik = [...dizin].filter((x) => !listelenen.has(x));
  const fazla = [...listelenen].filter((x) => !dizin.has(x));
  if (eksik.length) { hatalar.push("semalar.js'te EKSIK: " + eksik.join(",")); }
  if (fazla.length) { hatalar.push("semalar.js'te FAZLA (dosya yok): " + fazla.join(",")); }

  // (b) sunucu yeniden hesabi — shop/src/parametrik.js'i DOGRUDAN yukle (shippen dosya).
  const PAR = await import("file://" + path.join(SHOP, "src", "parametrik.js"));
  // FIKSTUR: hacim dogrulama kapisindan GECMIS bir aile olmali. kutu secildi cunku
  // sapmasi %0,00 VE varsayilanlarda hacim == tabanHacimMm3 (carpan 1 -> 18400 kurus
  // sabiti gecerli kalir). (Tarihce: eskiden oring kullaniliyordu; oring 2026-07-31'de
  // kapiya takilinca kutu'ya gecildi. oring 2026-08-02'de yeniden ACILDI — o sapma
  // referans arizasiydi — ama fikstur kutu'da BIRAKILDI: 18400 sabiti kutu'ya bagli.)
  const sema = JSON.parse(fs.readFileSync(
    path.join(KOK, "jenerator", "urunler", "olcuye-ozel-kutu-organizer.json"), "utf8"));
  const KONF = require(path.join(KOK, "jenerator", "konfigurator.js"));
  const HACIM = require(path.join(KOK, "jenerator", "hacim.js"));
  const vd = KONF.varsayilanDegerler(sema);
  // Taban fiyat semadan bagimsiz sabitlenir (100 TL): gercek deger degisse de
  // testin bekledigi 18400 kurus sabiti gecerli kalsin.
  const denemeSema = Object.assign({}, sema, { tabanFiyatTL: 100 });

  // Istemci SAHTE hacim + SAHTE fiyat gonderir -> sunucu ikisini de yok saymali.
  const sonuc = PAR.parametrikHesapla(
    { id: sema.id, malzeme: "ASA", renk: "Diğer", renk_ozel: "mor", adet: 2,
      parametreler: vd, hacim_mm3: 1, parametrik_fiyat_kurus: 1 },
    SECENEK, denemeSema);
  const beklenenBirim = KONF.fiyatKurus(denemeSema, vd, "ASA", "Diğer",
    { secenek: SECENEK, hacim: HACIM });
  if (sonuc.hata) { hatalar.push("gecerli set reddedildi: " + sonuc.hata); }
  else {
    if (sonuc.birimKurus !== beklenenBirim) {
      hatalar.push("sunucu birim " + sonuc.birimKurus + " != konfigurator " + beklenenBirim);
    }
    if (sonuc.birimKurus === 1 || sonuc.hacimMm3 === 1) {
      hatalar.push("istemcinin sahte hacim/fiyati KULLANILDI");
    }
    // varsayilanlarda hacim = tabanHacim -> ASA(1.60) x Diger(1.15) x 100 TL = 184,00 TL
    if (sonuc.birimKurus !== 18400) {
      hatalar.push("beklenen 18400 kurus (100x1.60x1.15), gelen " + sonuc.birimKurus);
    }
  }
  // Aralik disi / bilinmeyen parametre / taban fiyatsiz -> RED
  const p1 = Object.keys(vd)[0];
  const araliksiz = Object.assign({}, vd); araliksiz[p1] = 99999;
  const r1 = PAR.parametrikHesapla({ id: sema.id, malzeme: "PLA", renk: "Siyah",
    parametreler: araliksiz, adet: 1 }, SECENEK, denemeSema);
  if (r1.hata !== "parametre-araligi") { hatalar.push("aralik disi: " + JSON.stringify(r1)); }
  const bilinmeyen = Object.assign({ sinsi_alan: 5 }, vd);
  const r2 = PAR.parametrikHesapla({ id: sema.id, malzeme: "PLA", renk: "Siyah",
    parametreler: bilinmeyen, adet: 1 }, SECENEK, denemeSema);
  if (r2.hata !== "bilinmeyen-parametre") { hatalar.push("bilinmeyen param: " + JSON.stringify(r2)); }
  // Taban fiyati NULL sema (sari fiyat paketiyle gercek semalar doldu; red yolu
  // sentetik null ile sinanir — vida da dolarsa test bozulmasin).
  const r3 = PAR.parametrikHesapla({ id: sema.id, malzeme: "PLA", renk: "Siyah",
    parametreler: vd, adet: 1 }, SECENEK, Object.assign({}, sema, { tabanFiyatTL: null }));
  if (r3.hata !== "taban-fiyat-yok") { hatalar.push("taban fiyatsiz: " + JSON.stringify(r3)); }
  const r4 = PAR.parametrikHesapla({ id: sema.id, malzeme: "PLA", renk: "Siyah",
    parametreler: null, adet: 1 }, SECENEK, denemeSema);
  if (r4.hata !== "parametre-yok") { hatalar.push("parametresiz: " + JSON.stringify(r4)); }

  // (c) bundle gercekten kuruluyor mu? (JSON import + konfigurator/hacim zinciri)
  let dryOk = null;
  if (bundleDeneme) {
    const dry = spawnSync("npx", ["--yes", "wrangler@4", "deploy", "--dry-run",
      "--outdir", path.join(SHOP, ".wrangler", "dry")], { cwd: SHOP, encoding: "utf8" });
    dryOk = dry.status === 0;
    if (!dryOk) {
      hatalar.push("wrangler dry-run BASARISIZ: " + ((dry.stderr || "") + (dry.stdout || "")).slice(-400));
    }
  }

  rapor("9 parametrik altyapi (kanal ACIK; hesap tek kaynak sunucuda)", hatalar.length === 0,
    "sema kapsami " + listelenen.size + "/" + dizin.size + "; sunucu yeniden hesap=" +
    (sonuc.hata ? "HATA" : kurusMetin(sonuc.birimKurus) + " (istemcinin sahte hacim=1/fiyat=1 " +
     "YOK SAYILDI, konfiguratorle birebir)") + "; red yollari: aralik/bilinmeyen/taban-yok/" +
    "parametresiz OK; bundle dry-run=" +
    (dryOk === null ? "ATLANDI (ag/npx — non-deterministik kume)"
                    : (dryOk ? "kuruldu" : "PATLADI")) +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 26 — SARI SERI FAIL-CLOSED NOBETI (para ekseni, DETERMINISTIK — ag/wrangler YOK).
 *
 *  IDDIA: sema ya da kaydi EKSIK/BOZUK olan bir sari (parametrik) urun ASLA sessiz
 *  varsayilana ya da 0 TL'ye DUSMEZ — her yol acik bir `hata` kodu dondurur ve
 *  shop/src/index.js o kodu 400 + "WhatsApp'tan teklif alin" kanalina cevirir.
 *
 *  NEDEN AYRI TEST: test 9 "gecerli sema dogru fiyati uretiyor mu" (POZITIF) sorusunu
 *  olcer. Tek yon = olu nobetci: hepsini reddeden bir kod da, hicbir seyi reddetmeyen bir
 *  kod da 9'u gecebilirdi. Bu test NEGATIF yonu ayri ayri olcer ve her vakada iki sey
 *  birden iddia eder: (1) `hata` alani DOLU, (2) `birimKurus` YOK (0 dahil hicbir sayi).
 *
 *  OLCULEN MEVCUT DAVRANIS (2026-07-31): 1..6 zaten fail-closed'di; 7/8 ise TypeError
 *  FIRLATIYORDU (Worker'da siniflandirilmamis 500; para riski yok ama musteri fail-closed
 *  400/WhatsApp mesajini gormuyordu) -> parametrik.js'e `sema-bozuk` kolu eklendi. */
async function test26SariFailClosed() {
  const hatalar = [];
  const PAR = await import("file://" + path.join(SHOP, "src", "parametrik.js"));
  const KONF = require(path.join(KOK, "jenerator", "konfigurator.js"));
  // FIKSTUR doğrulanmis aile olmali (bkz. test 9 notu): kapali bir aile secilirse TUM
  // negatif vakalar "hacim-dogrulanmamis" doner ve test kendi eksenini olcmez olurdu.
  const sema = JSON.parse(fs.readFileSync(
    path.join(KOK, "jenerator", "urunler", "olcuye-ozel-kutu-organizer.json"), "utf8"));
  const vd = KONF.varsayilanDegerler(sema);
  const kalem = () => ({ id: sema.id, malzeme: "PLA", renk: "Siyah",
                         parametreler: JSON.parse(JSON.stringify(vd)), adet: 1 });

  // Her vaka: [ad, sema, kalem-degisikligi, beklenen hata kodu]
  const vakalar = [
    ["N1 sema YOK (semalar.js listesi bayat/eksik)", undefined, null, "sema-yok"],
    ["N2 sema null", null, null, "sema-yok"],
    ["N3 tabanFiyatTL null (kayit eksik)", Object.assign({}, sema, { tabanFiyatTL: null }),
     null, "taban-fiyat-yok"],
    ["N4 tabanFiyatTL 0 (0 TL'ye DUSMEZ)", Object.assign({}, sema, { tabanFiyatTL: 0 }),
     null, "taban-fiyat-yok"],
    ["N5 tabanHacimMm3 yok", Object.assign({}, sema, { tabanHacimMm3: undefined }),
     null, "taban-fiyat-yok"],
    ["N6 tabanHacimMm3 0 (sifira bolme/NaN yok)", Object.assign({}, sema, { tabanHacimMm3: 0 }),
     null, "taban-fiyat-yok"],
    ["N7 sema.parametreler alani YOK (bozuk kayit)",
     Object.assign({}, sema, { parametreler: undefined }), null, "sema-bozuk"],
    ["N8 sema.parametreler dizi degil", Object.assign({}, sema, { parametreler: {} }),
     null, "sema-bozuk"],
    ["N9 sema tumuyle bos obje", {}, null, "sema-bozuk"],
    ["N10 kalem.parametreler yok", sema, { parametreler: null }, "parametre-yok"],
    ["N11 semada TANIMSIZ parametre gonderildi", sema,
     { parametreler: Object.assign({ sinsi_alan: 5 }, vd) }, "bilinmeyen-parametre"],
  ];
  // Aralik disi vakasi ayri kurulur (ilk parametrenin adi semadan gelir).
  const p1 = Object.keys(vd)[0];
  const araliksiz = Object.assign({}, vd); araliksiz[p1] = 99999;
  vakalar.push(["N12 aralik DISI olcu", sema, { parametreler: araliksiz }, "parametre-araligi"]);

  /* HACIM DOGRULAMA KAPISI (para, 2026-07-31 + 2026-08-02). hacim.js kapali-form hacmi
     GERCEK geometriden %3'ten fazla sapan ya da HIC olculmemis ailede tutar URETILMEZ.
     Kapi ALLOWLIST'tir: listede olmayan her aile (yeni/olculmemis/kirmizi) KAPALI.
     2026-08-02: izgara/pervane/petek/huni/kasnak/kayis/oring bagimsiz olcumle ACILDI
     (eski kirmizilari REFERANS ARIZASI uretmisti — bkz. secenekler.js DUZELTME blogu).
     `rulman` ACILMADI: hacmi yesil ama SEMA ARALIGI uretilemez kombinasyon veriyor.
     2026-08-03: ayni kusur petek/cetvel/kase'de de OLCULDU (sema kapisi 'gecerli'
     derken uretim ucu ayni seti 400/422 ile reddediyor: petek %50,0 mod="kabartma" ·
     cetvel %66,7 secim-tanimsiz:tip · kase %83,3 sap+bicim) -> ucu de KAPATILDI.
     2026-08-03 (ayni gun, ikinci tur): `rampa` ACILDI ve fikstur listesinden CIKARILDI.
     Uretilebilirlik olculdu (jenerator/test/rampa-uretilebilirlik-olcum.py): 944.559
     noktalik ilan edilmis izgarada sema kapisi 0 nokta reddediyor, render edilen
     1.686 GERCEK render'da uretilemez 0 (%0,0000), hacim kapali formunun en kotu
     sapmasi %0,0000079. Acilan aile artik POZITIF yonde olculur (fiyat-test.js:
     "ACILAN ailede fiyat ucu taban uretir (rampa)"), burada NEGATIF fiksturde
     kalamaz — kalsaydi bu vaka 'hacim-hesaplanamadi' ile kirmizi yanardi.
     2026-08-04 (ucuncu tur): `rulman` ACILDI ve ayni gerekcelerle fikstur listesinden
     CIKARILDI. Oncul degisti: "semada `kisitlar` var" tek basina kapatmiyor, kapatan
     "kisit var VE yesil+taze parite kaydi YOK". Kayit uretildi (sema kapisi <-> uretim
     motoru dort kova): "sema KABUL + motor RET" kovasi 16.000 olculen noktada 0,
     cozulmeyen 0, kontrol mutantlari 4/4 beyanina uydu; hacim ekseninde en kotu sapma
     %1,2848. Surucu: jenerator/test/rulman-uretilebilirlik-olcum.py --parite.
     Rampa'da oldugu gibi NEGATIF vakadan cikan aile POZITIF kanaryayla olculur (asagida).
     Fikstur bu yuzden KAPALI kalan DORT aile: cetvel + kase + petek + vida
     (acik 19 / kapali 4).
     Semanin geri kalani GECERLI oldugu icin bu vakalar yalniz kapiyi olcer.
     ⚠️ hacimFormulu degistirilince hacim fonksiyonu da degisir; sema.parametreler kutu'nun
     kaldigi icin hacim hesabi yine calisir ya da null doner — iki halde de tutar CIKMAMALI,
     iddia zaten "hata dolu + birimKurus YOK". */
  for (const kirmiziAile of ["cetvel", "kase", "petek", "vida"]) {
    vakalar.push(["N13-" + kirmiziAile + " hacim formulu dogrulanmamis aile",
                  Object.assign({}, sema, { hacimFormulu: kirmiziAile }),
                  null, "hacim-dogrulanmamis"]);
  }
  vakalar.push(["N14 hic taninmayan yeni aile (denylist olsaydi ACIK olurdu)",
                Object.assign({}, sema, { hacimFormulu: "yepyeni-aile-2027" }),
                null, "hacim-dogrulanmamis"]);
  vakalar.push(["N15 hacimFormulu YOK (bozuk/eksik sema alani)",
                Object.assign({}, sema, { hacimFormulu: undefined }),
                null, "hacim-dogrulanmamis"]);

  for (const [ad, s, ek, beklenen] of vakalar) {
    let r;
    try { r = PAR.parametrikHesapla(Object.assign(kalem(), ek || {}), SECENEK, s); }
    catch (e) { r = { FIRLATTI: String(e && e.message) }; }
    if (!r || r.FIRLATTI) {
      hatalar.push(ad + ": FIRLATTI (siniflandirilmamis cokme) " + (r && r.FIRLATTI));
      continue;
    }
    if (r.hata !== beklenen) {
      hatalar.push(ad + ": hata='" + r.hata + "' beklenen '" + beklenen + "'");
    }
    // 🔴 ASIL IDDIA: hicbir red yolundan FIYAT cikmamali (0 dahil).
    if ("birimKurus" in r) {
      hatalar.push(ad + ": red yolundan FIYAT dondu (birimKurus=" + r.birimKurus + ")");
    }
  }

  // POZITIF KANARYA: nobetin "her seyi reddet" ile yesil yanmadigini kanitlar.
  const pozitif = PAR.parametrikHesapla(kalem(), SECENEK,
    Object.assign({}, sema, { tabanFiyatTL: 100 }));
  if (pozitif.hata) { hatalar.push("POZITIF KANARYA reddedildi: " + pozitif.hata); }
  else if (!(pozitif.birimKurus > 0)) {
    hatalar.push("POZITIF KANARYA fiyat uretmedi: " + JSON.stringify(pozitif));
  }

  /* 🔴 ACILAN AILE POZITIF KANARYASI (2026-08-03) — kapsam KAYBOLMASIN: `rampa` bu
     testin NEGATIF listesinden cikarildi; yerine WORKER fiyat yolundan GERCEK taban
     fiyatiyla ne tahsil edilecegi olculur. Negatif bir vakayi silip yerine hicbir sey
     koymamak, kapsami sessizce daraltirdi. Beklenen 16000 kurus SABIT yazilir:
     kapi acikken bile yanlis bir tutar (ornegin olcek/tavan regresyonu) kirmizi yansin. */
  const rampaSema = JSON.parse(fs.readFileSync(
    path.join(KOK, "jenerator", "urunler", "olcuye-ozel-ramp-sim-takoz.json"), "utf8"));
  const rampaVd = KONF.varsayilanDegerler(rampaSema);
  const rampaSonuc = PAR.parametrikHesapla(
    { id: rampaSema.id, malzeme: "PLA", renk: "Siyah",
      parametreler: JSON.parse(JSON.stringify(rampaVd)), adet: 1 },
    SECENEK, rampaSema);
  if (rampaSonuc.hata) {
    hatalar.push("ACILAN AILE (rampa) reddedildi: " + rampaSonuc.hata);
  } else if (rampaSonuc.birimKurus !== 16000) {
    hatalar.push("ACILAN AILE (rampa) varsayilan tutar=" + rampaSonuc.birimKurus +
                 " beklenen 16000");
  }

  /* 🔴 ACILAN AILE POZITIF KANARYASI (2026-08-04) — ayni gerekce, `rulman`: NEGATIF
     listesinden cikarilan aile POZITIF yonde olculur, yoksa kapsam sessizce daralir.
     Beklenen tutar SABIT yazilir — kapi acikken bile yanlis bir tutar (olcek/tavan/
     kisit regresyonu) kirmizi yansin.
     🔴 2026-08-04 (ayni gun, ikinci tur): `rulman` CAP CAPALI fiyata gecti — tutar
     artik hacim oranindan degil DIS CAPTAN turer (10,00 TL/mm). Sema varsayilani
     dis cap 30 mm oldugu icin beklenen 20000 -> 30000 kurus. Bu SUNUCU tarafindan
     (parametrikHesapla, Worker'in kendi yolu) olculur: capa baglami Worker kolunda
     kurulmazsa fiyat null doner ve bu kanarya "REDDEDILDI" ile kirmizi yanar. */
  const rulmanSema = JSON.parse(fs.readFileSync(
    path.join(KOK, "jenerator", "urunler", "olcuye-ozel-rulman.json"), "utf8"));
  const rulmanVd = KONF.varsayilanDegerler(rulmanSema);
  const rulmanSonuc = PAR.parametrikHesapla(
    { id: rulmanSema.id, malzeme: "PLA", renk: "Siyah",
      parametreler: JSON.parse(JSON.stringify(rulmanVd)), adet: 1 },
    SECENEK, rulmanSema);
  if (rulmanSonuc.hata) {
    hatalar.push("ACILAN AILE (rulman) reddedildi: " + rulmanSonuc.hata);
  } else if (rulmanSonuc.birimKurus !== 30000) {
    hatalar.push("ACILAN AILE (rulman) varsayilan tutar=" + rulmanSonuc.birimKurus +
                 " beklenen 30000 (cap capasi: 10,00 TL x 30 mm)");
  }

  rapor("26 sari seri fail-closed (eksik/bozuk sema -> 0 TL YOK, sessiz varsayilan YOK)",
    hatalar.length === 0,
    vakalar.length + " negatif vaka + 1 pozitif kanarya (" +
    (pozitif.hata ? "REDDEDILDI" : kurusMetin(pozitif.birimKurus)) + ")" +
    " + acilan aile kanaryasi rampa (" +
    (rampaSonuc.hata ? "REDDEDILDI" : kurusMetin(rampaSonuc.birimKurus)) + ")" +
    " + acilan aile kanaryasi rulman (" +
    (rulmanSonuc.hata ? "REDDEDILDI" : kurusMetin(rulmanSonuc.birimKurus)) + ")" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** DETERMINISTIK ALT KUME AKISI — `--sema-paritesi`. worker/mock/D1/ag baslatmaz. */
async function semaParitesiAkisi() {
  console.log("PRUVO shop — SEMA PARITESI (deterministik alt kume; ag/wrangler/D1 YOK)\n");
  await test9ParametrikAltyapi({ bundlesiz: true });
  await test26SariFailClosed();
  console.log("\nSONUC: " + gecen + " gecti, " + kalan + " kaldi" +
    (kalan ? "" : " — HEPSI YESIL ✅"));
  process.exit(kalan ? 1 : 0);
}

/** 25 — KONFIGUR KART ODEMESI (dekor konfiguratoru sunucu-tarafi yeniden hesabi).
 *  Kanal ACIK (SECENEK.KONFIGUR_ODEME_ACIK=true). Konfigur urunu (kurt heykeli) D1'de
 *  parametrik=0 + sabit '150 TL' gorunur; Worker konfigur oldugunu SADECE bundled KONFIGURLAR
 *  haritasindan bilir -> fiyati boy+malzeme'den SUNUCUDA yeniden hesaplar. Kanit:
 *   (a) konfigurHesapla birebir fiyat (150/286/371/457 TL zemin+kademe),
 *   (b) istemcinin sahte parametrik_fiyat_kurus/hacim_mm3 YOK SAYILIR (HTTP + birim),
 *   (c) boy manipulasyonu (100000/-5/NaN/adim-disi) boyDuzelt ile KIRPILIR; ham boy fiyata GIRMEZ,
 *   (d) malzeme manipulasyonu: bilinmeyen REDDEDILIR; istemci katsayi=0,01 yollasa katsayi LISTEDEN,
 *   (e) KONFIGUR_ODEME_ACIK=false -> Worker whatsapp-fallback (kaynak nobetcisi + tek kaynak bayrak),
 *   (f) konfigurlar.js bundle == urunler.json "konfigur" alanlari (guard) + front/Worker DRIFT nobeti. */
async function test25KonfigurOdeme() {
  const hatalar = [];
  const KURT_ID = "kurt-heykeli-serit-dekoratif-figur";

  // Worker modulu (shippen dosya) + front cekirdegi (bagimsiz hesap, drift nobeti icin).
  const KM = await import("file://" + path.join(SHOP, "src", "konfigur.js"));
  const KL = await import("file://" + path.join(SHOP, "src", "konfigurlar.js"));
  const FRONT = require(path.join(KOK, "konfigur.js"));
  const urunler = JSON.parse(fs.readFileSync(path.join(KOK, "urunler.json"), "utf8"));
  const kurt = urunler.find((u) => u.id === KURT_ID);
  const kf = kurt.konfigur;
  const kat = (ad) => (kf.malzemeler.find((m) => m.ad === ad) || {}).katsayi;
  const wh = (boy, mal, extra) => KM.konfigurHesapla(
    Object.assign({ malzeme: mal, parametreler: { boy_mm: boy } }, extra), SECENEK, kf);

  // (a) BIREBIR fiyat: SPEC'ten SABIT (kaydirma yakalansin). 22 Ara 2026: dogrusal, capalar 60 mm 900 TL .. 250 mm 2.500 TL (150 mm = 900 + 1.600 x 90/190 = 1.658), malzeme carpani.
  const bekle = { "60/PLA": 90000, "150/PLA": 165800, "150/PETG": 215500, "150/ASA": 265300 };
  const olculen = {};
  for (const [k, v] of Object.entries(bekle)) {
    const [b, m] = k.split("/");
    const r = wh(Number(b), m);
    olculen[k] = r.hata ? ("HATA:" + r.hata) : r.birimKurus;
    if (r.birimKurus !== v) { hatalar.push("(a) " + k + " = " + olculen[k] + " != " + v); }
  }

  // (b) GUVENLIK (birim): istemci sahte parametrik_fiyat_kurus=1 + hacim_mm3=1 -> YOK SAYILIR.
  const gr = wh(150, "PLA", { parametrik_fiyat_kurus: 1, hacim_mm3: 1 });
  if (gr.birimKurus !== 165800 || gr.hacimMm3 === 1) {
    hatalar.push("(b) sahte fiyat/hacim kullanildi: " + JSON.stringify(gr));
  }

  // (c) BOY manipulasyonu: boyDuzelt kirpar; ham boy fiyata girmez.
  const boyVaka = [[100000, 250, 250000], [-5, 60, 90000], ["xyz", 150, 165800], [155, 160, 174200]];
  for (const [ham, kirp, fiyat] of boyVaka) {
    const r = KM.konfigurHesapla({ malzeme: "PLA", parametreler: { boy_mm: ham } }, SECENEK, kf);
    if (r.hata || r.parametreler.boy_mm !== kirp || r.birimKurus !== fiyat) {
      hatalar.push("(c) boy " + ham + " -> " + JSON.stringify(r) + " (kirp " + kirp + "/" + fiyat + ")");
    }
  }

  // (d) MALZEME manipulasyonu: bilinmeyen (konfigur listesinde yok) REDDEDILIR; istemci katsayi YOK SAYILIR.
  const mBilinmeyen = wh(150, "TPU");   // TPU FILAMENT listesinde var ama konfigur.malzemeler'de YOK
  if (mBilinmeyen.hata !== "gecersiz-malzeme") { hatalar.push("(d) bilinmeyen malzeme: " + JSON.stringify(mBilinmeyen)); }
  const mKatsayi = KM.konfigurHesapla(
    { malzeme: "ASA", katsayi: 0.01, parametreler: { boy_mm: 150, katsayi: 0.01 } }, SECENEK, kf);
  if (mKatsayi.hata || mKatsayi.birimKurus !== 265300) {
    hatalar.push("(d) istemci katsayi=0,01 kullanildi (ASA 1,6 olmali): " + JSON.stringify(mKatsayi));
  }

  // (f) GUARD: konfigurlar.js bundle == urunler.json "konfigur" alanlari (kapsam + BIREBIR).
  function sirala(o) {
    if (Array.isArray(o)) { return o.map(sirala); }
    if (o && typeof o === "object") {
      const s = {};
      for (const k of Object.keys(o).sort()) { s[k] = sirala(o[k]); }
      return s;
    }
    return o;
  }
  const beklenenKonf = new Map(
    urunler.filter((u) => u.konfigur).map((u) => [u.id, u.konfigur]));
  const bundleAnahtar = new Set(KL.KONFIGURLAR.keys());
  const eksik = [...beklenenKonf.keys()].filter((id) => !bundleAnahtar.has(id));
  const fazla = [...bundleAnahtar].filter((id) => !beklenenKonf.has(id));
  if (eksik.length) { hatalar.push("(f) konfigurlar.js'te EKSIK: " + eksik.join(",")); }
  if (fazla.length) { hatalar.push("(f) konfigurlar.js'te FAZLA (urun yok): " + fazla.join(",")); }
  for (const [id, obj] of beklenenKonf) {
    const b = KL.KONFIGURLAR.get(id);
    if (b && JSON.stringify(sirala(b)) !== JSON.stringify(sirala(obj))) {
      hatalar.push("(f) konfigur DRIFT (" + id + "): bundle != urunler.json");
    }
  }

  // (f) DRIFT nobeti: Worker konfigurHesapla birimKurus == front /konfigur.js fiyatKurus (bagimsiz).
  let driftOk = true;
  for (const b of [60, 90, 150, 210, 300]) {
    for (const m of ["PLA", "PETG", "ASA"]) {
      const w = KM.konfigurHesapla({ malzeme: m, parametreler: { boy_mm: b } }, SECENEK, kf).birimKurus;
      const f = FRONT.fiyatKurus(kf, FRONT.boyDuzelt(kf, b), kat(m));
      if (w !== f) { driftOk = false; hatalar.push("(f) drift " + b + "/" + m + ": worker " + w + " != front " + f); }
    }
  }

  // (e) KONFIGUR_ODEME_ACIK=false -> whatsapp-fallback. Bugun calisan Worker'da bayrak TRUE
  //     (deploy'suz runtime'da cevrilemez) -> kaynak nobetcisi: index.js'te bayrak-kapisi + whatsapp
  //     donusu DURUYOR mu (mutasyon: kapi silinirse KIRMIZI) + bayrak TEK KAYNAK (front+Worker ayni sabit).
  const indexKaynak = fs.readFileSync(path.join(SHOP, "src", "index.js"), "utf8");
  const kapiVar = /KONFIGURLAR\.has\(k\.id\)/.test(indexKaynak) &&
    /!SECENEK\.KONFIGUR_ODEME_ACIK/.test(indexKaynak) &&
    /"konfigur-urun"/.test(indexKaynak);
  if (!kapiVar) { hatalar.push("(e) index.js konfigur bayrak-kapisi/whatsapp fallback YOK (mutasyon?)"); }
  if (SECENEK.KONFIGUR_ODEME_ACIK !== true) { hatalar.push("(e) SECENEK.KONFIGUR_ODEME_ACIK true degil"); }

  // ---- HTTP uctan uca (gercek Worker + yerel D1) ----
  const onceInit = (await mockOku()).initSayisi;
  // (b-HTTP) sahte fiyat/hacim -> KABUL + D1 tutar SUNUCU hesabi (165800), sahte 1 DEGIL.
  const kalem = { id: KURT_ID, malzeme: "PLA", renk: "Siyah", adet: 1,
    parametreler: { boy_mm: 150 }, parametrik_fiyat_kurus: 1, hacim_mm3: 1 };
  const cPos = await baslatIstek([kalem]);
  let d1Pos = null;
  if (cPos.kod !== 200) { hatalar.push("(b-HTTP) konfigur baslat: " + cPos.kod + " " + JSON.stringify(cPos.govde)); }
  else {
    d1Pos = d1Sorgu("SELECT tutar_kurus FROM siparisler WHERE siparis_no = '" + cPos.govde.no + "'")[0];
    if (!d1Pos || d1Pos.tutar_kurus !== 165800) {
      hatalar.push("(b-HTTP) D1 tutar " + (d1Pos && d1Pos.tutar_kurus) + " != 165800 (sahte 1 sizdi?)");
    }
  }
  // (c-HTTP) boy 100000 -> clip 250 -> 250000 (istemcinin devasa boyu fiyata GIRMEZ; dogrusal, en buyuk boy).
  const cBoy = await baslatIstek([{ id: KURT_ID, malzeme: "PLA", renk: "Siyah", adet: 1,
    parametreler: { boy_mm: 100000 } }]);
  if (cBoy.kod !== 200) { hatalar.push("(c-HTTP) boy-clip baslat: " + cBoy.kod); }
  else {
    const d = d1Sorgu("SELECT tutar_kurus FROM siparisler WHERE siparis_no = '" + cBoy.govde.no + "'")[0];
    if (!d || d.tutar_kurus !== 250000) { hatalar.push("(c-HTTP) D1 tutar " + (d && d.tutar_kurus) + " != 250000"); }
  }
  // (d-HTTP) malzeme TPU (konfigur listesinde yok) -> 400 gecersiz-malzeme, iyzico oturumu ACILMAZ.
  const araInit = (await mockOku()).initSayisi;
  const cMal = await baslatIstek([{ id: KURT_ID, malzeme: "TPU", renk: "Siyah", adet: 1,
    parametreler: { boy_mm: 150 } }]);
  const sonInit = (await mockOku()).initSayisi;
  if (cMal.kod !== 400 || cMal.govde.hata !== "gecersiz-malzeme") {
    hatalar.push("(d-HTTP) TPU: " + cMal.kod + "/" + (cMal.govde || {}).hata + " (400 gecersiz-malzeme olmali)");
  }
  if (sonInit !== araInit) { hatalar.push("(d-HTTP) red kaleminde iyzico oturumu ACILDI"); }

  rapor("25 konfigur kart odemesi (sunucu yeniden hesap; manipulasyon imkansiz)", hatalar.length === 0,
    "birim: " + Object.entries(olculen).map(([k, v]) => k + "=" + v).join(" ") +
    "; sahte-fiyat YOK SAYILDI (birim=" + gr.birimKurus + ", D1=" + (d1Pos ? d1Pos.tutar_kurus : "?") +
    "); boy-clip 100000->250->250000 OK; malzeme bilinmeyen RED + istemci-katsayi YOK SAYILDI;" +
    " guard kapsam " + bundleAnahtar.size + "/" + beklenenKonf.size + " birebir; drift front==worker=" +
    (driftOk ? "OK" : "KIRIK") + "; (e) bayrak-kapisi " + (kapiVar ? "DURUYOR" : "YOK") +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 10 — KARGO KURALI (Okan karari, 22 Ara: tum urunlerde ucretsiz kargo).
 *  Beklenen degerler SABIT (secenekler.js'ten TURETILMEZ — kural yanlis degistirilirse test
 *  yakalasin): kargo HER tutarda 0; tahsilat = urun toplami; iyzico sepetine gonderim kalemi
 *  GIRMEZ, D1'e kargo_kurus = 0; istemcinin yolladigi kargo/tutar alanlari YOK SAYILIR. */
async function test10Kargo() {
  const hatalar = [];

  // (a) 2.499,99 TL urun toplami -> kargo 0, tahsilat 2.499,99 (kurus birebir).
  //     Istemci sahte kargo/tutar da yollar (spec d) -> yok sayilmali.
  //     2346 PLA (234600) + 103 PETG 'Diger' (15398,5 -> 15399) = 249999 kurus.
  const ca = await baslatIstek(
    [{ id: "test-kargo-2346", malzeme: "PLA", renk: "Siyah", adet: 1, kargo: 0, tutar: 1 },
     { id: "test-kargo-103", malzeme: "PETG", renk: "Diğer", renk_ozel: "mor", adet: 1 }],
    { kargo: 0, kargo_kurus: 0, tutar: 1, toplam: 1 });
  const ia = ca.kod === 200 ? (await mockOku()).sonInit : null;
  const aFiyat = ia ? ia.price : "HATA/" + ca.kod;
  const aPaid = ia ? ia.paidPrice : "?";
  if (aFiyat !== "2499.99" || aPaid !== "2499.99") {
    hatalar.push("2.499,99'luk sepet tahsilati: " + aFiyat + "/" + aPaid +
      " (olmasi gereken 2499.99 — kargo eklenmemeli)");
  }
  // Kargo ucretsiz: iyzico sepetine gonderim kalemi GIRMEZ.
  const aKargoKalem = ia ? (ia.basketItems || []).filter((b) => b.id === "gonderim") : [];
  if (aKargoKalem.length !== 0) {
    hatalar.push("iyzico sepetine gonderim kalemi girdi: " + JSON.stringify(aKargoKalem));
  }
  // (e) D1: urun toplami ve kargo AYRI kolonlarda, kurusuyla.
  const aSatir = d1Sorgu("SELECT tutar_kurus, kargo_kurus FROM siparisler WHERE siparis_no = '" +
    ((ca.govde || {}).no || "-") + "'")[0] || {};
  if (aSatir.tutar_kurus !== 249999 || aSatir.kargo_kurus !== 0) {
    hatalar.push("D1 (a): " + JSON.stringify(aSatir) +
      " (olmasi gereken tutar_kurus=249999, kargo_kurus=0)");
  }

  // (b) TAM 2.500,00 TL -> kargo 0 (eski esik; artik her tutarda 0).
  const cb = await baslatIstek([{ id: "test-kargo-2500", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const ib = cb.kod === 200 ? (await mockOku()).sonInit : null;
  const bFiyat = ib ? ib.price : "HATA/" + cb.kod;
  if (bFiyat !== "2500.00") {
    hatalar.push("tam 2.500 sepeti: " + bFiyat + " (olmasi gereken 2500.00 — sinir DAHIL bedava)");
  }
  if (ib && (ib.basketItems || []).some((b) => b.id === "gonderim")) {
    hatalar.push("tam 2.500'de iyzico sepetine kargo kalemi girdi");
  }
  const bSatir = d1Sorgu("SELECT tutar_kurus, kargo_kurus FROM siparisler WHERE siparis_no = '" +
    ((cb.govde || {}).no || "-") + "'")[0] || {};
  if (bSatir.tutar_kurus !== 250000 || bSatir.kargo_kurus !== 0) {
    hatalar.push("D1 (b): " + JSON.stringify(bSatir) +
      " (olmasi gereken tutar_kurus=250000, kargo_kurus=0)");
  }

  // (c) 2.500,01 TL -> kargo 0. 2352 PLA (235200) + 99 PETG 'Diger' (14800,5 -> 14801) = 250001.
  const cc = await baslatIstek(
    [{ id: "test-kargo-2352", malzeme: "PLA", renk: "Siyah", adet: 1 },
     { id: "test-kargo-99", malzeme: "PETG", renk: "Diğer", renk_ozel: "mor", adet: 1 }]);
  const ic = cc.kod === 200 ? (await mockOku()).sonInit : null;
  const cFiyat = ic ? ic.price : "HATA/" + cc.kod;
  if (cFiyat !== "2500.01") {
    hatalar.push("2.500,01'lik sepet: " + cFiyat + " (olmasi gereken 2500.01, kargosuz)");
  }

  // (d-devam) 2.500 ALTI sepette istemci "kargom bedava/tutarim yuksek" der -> sunucu kazanir.
  const cd = await baslatIstek(
    [{ id: "test-urun-333", malzeme: "PETG", renk: "Siyah", adet: 1, kargo_kurus: 0 }],
    { kargo: "bedava", kargo_kurus: 0, tutar: 999999 });
  const idd = cd.kod === 200 ? (await mockOku()).sonInit : null;
  const dFiyat = idd ? idd.price : "HATA/" + cd.kod;
  // 333 x 1.30 = 432,90; kargo 0 (istemcinin "tutar: 999999" alani yok sayilir)
  if (dFiyat !== "432.90") {
    hatalar.push("kucuk sepette istemci kargo alanlari: " + dFiyat +
      " (olmasi gereken 432.90 — sunucu degeri kazanmali)");
  }

  rapor("10 kargo kurali", hatalar.length === 0,
    "2.499,99 -> tahsilat " + aFiyat + " (kargo kalemi " +
    ((aKargoKalem[0] || {}).price || "YOK") + ", D1 " + JSON.stringify(aSatir) +
    "); tam 2.500 -> " + bFiyat + " (D1 " + JSON.stringify(bSatir) +
    "); 2.500,01 -> " + cFiyat + "; sahte istemci kargo/tutar -> " + dFiyat +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 11 — RETRIEVE ALTYAPI HATASI (DEVAM.md bulgusu, 16 Tem; mimar atadi).
 *  /donus'ta retrieve CEVAP VEREMEZSE (status:failure — or. 1001 anahtar/URL uyusmazligi)
 *  odemenin gercek durumu BILINMEZ: siparis 'basarisiz' DEGIL 'incele' olmali + Telegram
 *  uyarisi gitmeli (parasi cekilmis musteri sessizce dusmesin). Retrieve duzelince ayni
 *  token 'odendi'ye ilerleyebilmeli. */
async function test11RetrieveHatasi() {
  const hatalar = [];
  const c = await baslatIstek([{ id: "test-urun-a", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  if (c.kod !== 200) {
    return rapor("11 retrieve altyapi hatasi", false, "baslat: " + c.kod);
  }
  const token = (await mockOku()).sonToken;
  const tgOnce = (await mockOku()).telegramSayisi;

  await istekJson("GET", "http://127.0.0.1:" + MOCK_PORT + "/_detayhata/ac");
  const d1c = await donusIstek(token);
  const s1 = d1Sorgu("SELECT durum FROM siparisler WHERE token = '" + token + "'")[0] || {};
  const m1 = await mockOku();
  if (s1.durum !== "incele") {
    hatalar.push("retrieve hatasinda durum '" + s1.durum + "' (olmasi gereken 'incele')");
  }
  if (d1c.kod !== 303 || !d1c.yer.includes("siparis=hata")) {
    hatalar.push("musteri yonlendirmesi: " + d1c.kod + " " + d1c.yer);
  }
  const uyari = m1.telegramSayisi === tgOnce + 1 &&
    String((m1.sonTelegram || {}).text || "").includes("RETRIEVE HATASI");
  if (!uyari) {
    hatalar.push("Telegram uyarisi gitmedi/yanlis (sayi " + tgOnce + "->" + m1.telegramSayisi + ")");
  }

  // Duzelme: retrieve tekrar cevap verirse ayni token 'odendi'ye ILERLEYEBILMELI.
  await istekJson("GET", "http://127.0.0.1:" + MOCK_PORT + "/_detayhata/kapat");
  await donusIstek(token);
  const s2 = d1Sorgu("SELECT durum FROM siparisler WHERE token = '" + token + "'")[0] || {};
  if (s2.durum !== "odendi") {
    hatalar.push("duzelen retrieve sonrasi durum '" + s2.durum + "' (olmasi gereken 'odendi')");
  }

  rapor("11 retrieve altyapi hatasi", hatalar.length === 0,
    "1001 -> durum=" + s1.durum + ", yonlendirme=" + d1c.yer.split("?")[1] +
    ", Telegram uyarisi=" + (uyari ? "gitti" : "YOK") +
    "; retrieve duzelince -> " + s2.durum +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 12 — SIPARIS NUMARASI (kalem 5, zorunlu tum siparislerde): Ege/Sheet ailesiyle ayni
 *  desen PR-yyMMdd-HHmmss + ayni-saniye carpismasina karsi kisa sonek; sunucuda uretilir,
 *  iyzico conversationId/basketId ile eslesir, musteri donusunde ve Telegram'da gorunur. */
async function test12SiparisNo() {
  const hatalar = [];
  const FORMAT = /^PR-[0-9]{6}-[0-9]{6}-[A-Z0-9]{3,6}$/;

  // Ayni saniyede iki siparis -> iki FARKLI numara (carpisma testi)
  const [c1, c2] = await Promise.all([
    baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }]),
    baslatIstek([{ id: "test-urun-100", malzeme: "PETG", renk: "Siyah", adet: 1 }]),
  ]);
  const n1 = (c1.govde || {}).no || "", n2 = (c2.govde || {}).no || "";
  if (!FORMAT.test(n1) || !FORMAT.test(n2)) {
    hatalar.push("format: '" + n1 + "' / '" + n2 + "' (beklenen PR-yyMMdd-HHmmss-SONEK)");
  }
  if (!n1 || n1 === n2) { hatalar.push("ayni saniyede AYNI numara: " + n1); }

  // conversationId + basketId eslesmesi — sirali tek istek (sonInit kesin bu siparisin)
  const c3 = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const n3 = (c3.govde || {}).no || "";
  const i3 = (await mockOku()).sonInit || {};
  if (!n3 || i3.conversationId !== n3 || i3.basketId !== n3) {
    hatalar.push("conversationId/basketId eslesmesi: no=" + n3 + " conv=" + i3.conversationId +
      " basket=" + i3.basketId);
  }

  // Musteri donus sayfasi (siparis=ok&no=...) + Telegram bildiriminde numara
  const t3 = (await mockOku()).sonToken;
  const d3 = await donusIstek(t3);
  await bekle(300);   // telegram ctx.waitUntil ile gider
  const m3 = await mockOku();
  const tgMetin = String((m3.sonTelegram || {}).text || "");
  if (d3.kod !== 303 || d3.yer.indexOf("no=" + encodeURIComponent(n3)) === -1) {
    hatalar.push("donus sayfasinda numara yok: " + d3.kod + " -> " + d3.yer);
  }
  if (tgMetin.indexOf(n3) === -1) {
    hatalar.push("telegram bildiriminde numara yok: " + tgMetin.slice(0, 100));
  }

  rapor("12 siparis numarasi", hatalar.length === 0,
    "ayni saniye: " + n1 + " / " + n2 + "; conversationId eslesti (" + n3 +
    "); donus=" + d3.yer +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 13 — HAVALE/EFT (kalem 6): siparis D1'e 'havale-bekliyor' + dogru kargo + dogru toplam;
 *  musteri ekranindaki TAM tutar = D1'deki tahsilat (tutar_kurus + kargo_kurus) BIREBIR;
 *  iyzico oturumu ACILMAZ; Telegram'a "HAVALE BEKLENIYOR" duser ama 'odeme geldi' DEMEZ;
 *  durum istemciden DEGISTIRILEMEZ (negatif); onay = KURULUM.md'deki wrangler komutu. */
async function test13Havale() {
  const hatalar = [];
  const once = await mockOku();

  // urun 100,00 TL -> kargo kurali havalede de AYNEN: kargo 0 -> odenecek TAM tutar 100,00
  const c = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1,
    tutar: 1 }], { odeme: "havale", tutar: 1, toplam: 1 });
  const g = c.govde || {};
  if (c.kod !== 200 || g.havale !== true || g.url) {
    hatalar.push("havale cevabi: " + c.kod + " " + JSON.stringify(g).slice(0, 160) +
      " (havale:true beklenir, iyzico url'i BEKLENMEZ)");
  }
  if (g.iban !== TEST_IBAN || g.unvan !== TEST_UNVAN) {
    hatalar.push("iban/unvan tek kaynaktan gelmedi: " + g.iban + " / " + g.unvan);
  }
  if (g.tutar_kurus !== 10000 || g.tutar !== "100,00 TL") {
    hatalar.push("musteri ekrani tutari: " + g.tutar_kurus + " / " + g.tutar +
      " (olmasi gereken 10000 / 100,00 TL — kargo 0, TAM tutar)");
  }

  const satir = g.no ? d1Sorgu("SELECT durum, tutar_kurus, kargo_kurus, odeme_yontemi, token " +
    "FROM siparisler WHERE siparis_no = '" + g.no + "'")[0] : null;
  if (!satir || satir.durum !== "havale-bekliyor" || satir.odeme_yontemi !== "havale") {
    hatalar.push("D1 durumu: " + JSON.stringify(satir || null) + " (havale-bekliyor olmali)");
  }
  // Konvansiyon (devir notu): tutar_kurus = URUN toplami, kargo ayri; tahsilat = toplam.
  if (satir && (satir.tutar_kurus !== 10000 || satir.kargo_kurus !== 0)) {
    hatalar.push("D1 tutar/kargo: " + JSON.stringify(satir) + " (10000/0 olmali)");
  }
  if (satir && g.tutar_kurus !== satir.tutar_kurus + satir.kargo_kurus) {
    hatalar.push("EKRAN != D1 tahsilati: " + g.tutar_kurus + " != " +
      (satir.tutar_kurus + satir.kargo_kurus));
  }

  await bekle(300);
  const m = await mockOku();
  if (m.initSayisi !== once.initSayisi) {
    hatalar.push("havalede iyzico oturumu ACILDI (" + once.initSayisi + "->" + m.initSayisi + ")");
  }
  const tg = String((m.sonTelegram || {}).text || "");
  if (m.telegramSayisi === once.telegramSayisi || tg.indexOf("HAVALE BEKLENIYOR") === -1 ||
      tg.indexOf(g.no || "YOK") === -1 || tg.indexOf("100,00 TL") === -1) {
    hatalar.push("telegram HAVALE bildirimi eksik/yanlis: " + tg.slice(0, 140));
  }
  if (/odendi|YENI SIPARIS/i.test(tg)) {
    hatalar.push("para gorulmeden 'odeme geldi' tonunda bildirim atildi: " + tg.slice(0, 100));
  }

  // NEGATIF: istemcinin erisebildigi hicbir uc havale siparisini 'odendi' YAPAMAZ.
  // (Havale satirinin token'i NULL -> /donus onu hicbir token'la bulamaz; uydurma token 404.)
  const neg = await donusIstek("uydurma-havale-onay-denemesi");
  const s2 = g.no ? d1Sorgu("SELECT durum FROM siparisler WHERE siparis_no = '" + g.no + "'")[0]
    : null;
  const m2 = await mockOku();
  if (neg.kod !== 404 || !s2 || s2.durum !== "havale-bekliyor") {
    hatalar.push("negatif test: donus=" + neg.kod + " durum=" + JSON.stringify(s2) +
      " (404 / havale-bekliyor kalmali)");
  }
  if (m2.telegramSayisi !== m.telegramSayisi) { hatalar.push("negatif test: ek bildirim atildi"); }

  // ONAY YOLU: shop/KURULUM.md'de belgelenen wrangler d1 komutunun SQL'i (Okan dekontu
  // gorunce) — durum ancak BU yoldan 'odendi' olur.
  wranglerD1("UPDATE siparisler SET durum='odendi' " +
    "WHERE siparis_no='" + g.no + "' AND durum='havale-bekliyor'");
  const s3 = g.no ? d1Sorgu("SELECT durum FROM siparisler WHERE siparis_no = '" + g.no + "'")[0]
    : null;
  if (!s3 || s3.durum !== "odendi") {
    hatalar.push("onay komutu calismadi: " + JSON.stringify(s3));
  }

  rapor("13 havale/eft", hatalar.length === 0,
    "no=" + (g.no || "?") + " ekran=" + g.tutar + " D1=" + JSON.stringify(satir || null) +
    "; iyzico oturumu acilmadi; telegram=HAVALE BEKLENIYOR; negatif=degistirilemedi; " +
    "onay komutu -> odendi" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 14 — KDV AYRISTIRMASI (kalem 8; Okan KESIN %20). Tahsilat DEGISMEZ — yalniz dokum +
 *  kayit. net = brut/(1+oran) kurusta; net + KDV = brut BIREBIR (fark KDV'ye yedirilir);
 *  dokum KARGO DAHIL genel toplam uzerinden. D1'e kdv_kurus; donus sayfasina dokum. */
async function test14Kdv() {
  const hatalar = [];

  // (a) SPEC ornegi: 75 PLA (7500) + kargo 0 = brut 7500 -> net 6250 + KDV 1250.
  const bek = specKdv(7500);
  if (bek.net !== 6250 || bek.kdv !== 1250) {
    hatalar.push("spec ornegi hesap: " + JSON.stringify(bek) + " (6250/1250 olmali)");
  }
  const ca = await baslatIstek([{ id: "test-kdv-75", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const ia = ca.kod === 200 ? (await mockOku()).sonInit : null;
  if (!ia || ia.price !== "75.00") {
    hatalar.push("tahsilat degisti: " + (ia ? ia.price : "HATA/" + ca.kod) +
      " (75.00 kalmali — KDV yalniz dokum)");
  }
  const da = (ca.govde || {}).no ? d1Sorgu("SELECT tutar_kurus, kargo_kurus, kdv_kurus " +
    "FROM siparisler WHERE siparis_no = '" + ca.govde.no + "'")[0] : null;
  if (!da || da.kdv_kurus !== 1250) {
    hatalar.push("D1 kdv_kurus: " + JSON.stringify(da || null) + " (1250 olmali)");
  }
  if (da && da.tutar_kurus + da.kargo_kurus !== 7500) {
    hatalar.push("D1 brut bozuldu: " + JSON.stringify(da));
  }

  // Donus sayfasi dokumu: yonlendirmede tutar+kdv paramlari (istemci dokumu bunlardan basar).
  const ta = (await mockOku()).sonToken;
  const dn = await donusIstek(ta);
  if (dn.kod !== 303 || dn.yer.indexOf("t=7500") === -1 || dn.yer.indexOf("kdv=1250") === -1) {
    hatalar.push("donus dokum paramlari yok: " + dn.yer);
  }

  // (b) kargosuz senaryo: 2.500,00 (tam esik, kargo 0) -> net 208333 + KDV 41667 = 250000.
  const cb = await baslatIstek([{ id: "test-kargo-2500", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const db = (cb.govde || {}).no ? d1Sorgu("SELECT tutar_kurus, kargo_kurus, kdv_kurus " +
    "FROM siparisler WHERE siparis_no = '" + cb.govde.no + "'")[0] : null;
  const bekB = specKdv(250000);
  if (!db || db.kdv_kurus !== bekB.kdv || db.tutar_kurus + db.kargo_kurus !== 250000) {
    hatalar.push("kargosuz: " + JSON.stringify(db || null) + " (kdv " + bekB.kdv + " olmali)");
  }

  // (c) havale cevabinda dokum alanlari (musteri ekrani ayni rakamlari gosterir)
  const cc = await baslatIstek([{ id: "test-kdv-75", malzeme: "PLA", renk: "Siyah", adet: 1 }],
    { odeme: "havale" });
  const gc = cc.govde || {};
  if (gc.kdv_kurus !== 1250 || gc.net_kurus !== 6250) {
    hatalar.push("havale cevabi dokum: kdv=" + gc.kdv_kurus + " net=" + gc.net_kurus +
      " (1250/6250 olmali)");
  }

  rapor("14 kdv ayristirmasi", hatalar.length === 0,
    "75,00 brut -> D1 " + JSON.stringify(da || null) + " (net+kdv=brut birebir); " +
    "donus paramlari: " + (dn ? dn.yer.split("?")[1] : "?") + "; kargosuz kdv=" +
    ((db || {}).kdv_kurus) + "; havale dokumu net=" + gc.net_kurus + "/kdv=" + gc.kdv_kurus +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 15 — SOZLESME ONAYI (kalem 9, yasal): /baslat'ta onay alani yoksa 400 (sunucu zorunlu,
 *  istemci kutusu yetmez); onayli istekte D1'e sozlesme_onay ZAMAN DAMGASI (ispat kaydi).
 *  Kart VE havale ayni /baslat'tan gectigi icin denetim ikisini de kapsar. */
async function test15SozlesmeOnayi() {
  const hatalar = [];
  const onceInit = (await mockOku()).initSayisi;
  const onceSiparis = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;

  // Onaysiz (alan hic yok) -> 400; siparis olusmaz, iyzico oturumu acilmaz.
  const c1 = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }],
    { sozlesme_onay: undefined });
  // 'true' disinda her deger de RED (istemci kodu bozulursa sessizce onayli sayilmasin).
  const c2 = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }],
    { sozlesme_onay: "evet" });
  const sonraInit = (await mockOku()).initSayisi;
  const sonraSiparis = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  if (c1.kod !== 400 || c1.govde.hata !== "sozlesme-onay-yok") {
    hatalar.push("onaysiz istek: " + c1.kod + "/" + c1.govde.hata + " (400/sozlesme-onay-yok olmali)");
  }
  if (c2.kod !== 400) { hatalar.push("onay='evet' (true degil): " + c2.kod + " (400 olmali)"); }
  if (sonraInit !== onceInit || sonraSiparis !== onceSiparis) {
    hatalar.push("onaysiz istekte iyzico/siparis olustu (" + onceInit + "->" + sonraInit +
      ", " + onceSiparis + "->" + sonraSiparis + ")");
  }

  // Onayli (kart) -> D1'de ISO zaman damgasi. Havale yolu icin de ayni kolon (test 13 kaydi).
  const c3 = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const s3 = (c3.govde || {}).no ? d1Sorgu("SELECT sozlesme_onay FROM siparisler " +
    "WHERE siparis_no = '" + c3.govde.no + "'")[0] : null;
  const DAMGA = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/;
  if (!s3 || !DAMGA.test(String(s3.sozlesme_onay || ""))) {
    hatalar.push("onayli istekte damga yok: " + JSON.stringify(s3 || null));
  }
  const sHavale = d1Sorgu("SELECT sozlesme_onay FROM siparisler WHERE odeme_yontemi='havale' " +
    "ORDER BY id DESC LIMIT 1")[0];
  if (!sHavale || !DAMGA.test(String(sHavale.sozlesme_onay || ""))) {
    hatalar.push("havale siparisinde damga yok: " + JSON.stringify(sHavale || null));
  }

  rapor("15 sozlesme onayi", hatalar.length === 0,
    "onaysiz=" + c1.kod + "/" + (c1.govde || {}).hata + ", 'evet'=" + c2.kod +
    " (siparis/iyzico olusmadi); onayli damga=" + JSON.stringify((s3 || {}).sozlesme_onay) +
    "; havale damga=" + JSON.stringify((sHavale || {}).sozlesme_onay) +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

async function test5Parametrik() {
  /* KANAL ACIK (mimar karari + Okan onayi, 17 Tem): SEMALI sari urun kartla odenebilir
     (fiyat sunucudan — birim dogrulugunu test 9 kanitlar); SEMASIZ parametrik ve fiyatsiz
     urun WhatsApp'a yonlenmeye devam eder, red yollari iyzico oturumu ACMAZ. */
  const onceInit = (await mockOku()).initSayisi;
  const onceSiparis = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  const c1 = await baslatIstek([{ id: "test-parametrik", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const c2 = await baslatIstek([{ id: "test-fiyatsiz", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const araInit = (await mockOku()).initSayisi;
  const araSiparis = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  // Semali sari urun: gecerli parametre seti (konfigurator varsayilanlari) + istemcinin
  // SAHTE hacim/fiyati -> KABUL edilmeli; sunucu sahte alanlari yok sayar (test 9b).
  const KONF5 = require(path.join(KOK, "jenerator", "konfigurator.js"));
  const kutuSema = JSON.parse(fs.readFileSync(
    path.join(KOK, "jenerator", "urunler", "olcuye-ozel-kutu-organizer.json"), "utf8"));
  const kalem = { id: "olcuye-ozel-kutu-organizer", malzeme: "PLA", renk: "Siyah", adet: 1,
    parametreler: KONF5.varsayilanDegerler(kutuSema), hacim_mm3: 1, parametrik_fiyat_kurus: 1 };
  const c4 = await baslatIstek([kalem]);
  const c3 = await baslatIstek([
    { id: "test-urun-a", malzeme: "PLA", renk: "Siyah", adet: 1 }, kalem]); // karisik sepet de KABUL
  const sonInit = (await mockOku()).initSayisi;
  const sonSiparis = d1Sorgu("SELECT COUNT(*) AS n FROM siparisler")[0].n;
  const ok = c1.kod === 400 && c1.govde.hata === "parametrik-urun" &&
    c2.kod === 400 && c2.govde.hata === "fiyatsiz-urun" &&
    araInit === onceInit && araSiparis === onceSiparis &&
    c4.kod === 200 && c3.kod === 200 &&
    sonInit === araInit + 2 && sonSiparis === araSiparis + 2;
  rapor("5 parametrik kanal (semali KABUL, semasiz/fiyatsiz RED)", ok,
    "semasiz=" + c1.kod + "/" + (c1.govde || {}).hata + ", fiyatsiz=" + c2.kod + "/" +
    (c2.govde || {}).hata + ", semali=" + c4.kod + ", karisik=" + c3.kod +
    "; iyzico oturumu: redlerde ACILMADI (" + onceInit + "->" + araInit +
    "), kabullerde +2 (" + araInit + "->" + sonInit + ")");
}

/** 16 — CALLBACK TUTAR UYUSMAZLIGI: musteri gorunumu (mimar paketi kalem 1).
 *  iyzico'da odeme BASARILI ama tahsilat bizim kayitla uyusmuyor -> siparis 'incele' +
 *  Telegram TUTARSIZLIK (bunlara DOKUNULMADI). ESKI kod musteriye HAM 409 JSON donuyordu;
 *  musteri iyzico'dan donerken TARAYICIDADIR -> artik siteye 303 redirect (siparis=hata),
 *  retrieve-altyapi-hatasi koluyla AYNI desen. */
async function test16CallbackTutarUyusmazligi() {
  const hatalar = [];
  const c = await baslatIstek([{ id: "test-urun-a", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  if (c.kod !== 200) { return rapor("16 callback tutar uyusmazligi", false, "baslat: " + c.kod); }
  const no = c.govde.no;
  const token = (await mockOku()).sonToken;
  const tgOnce = (await mockOku()).telegramSayisi;

  // Kayitli tahsilati bozarak yapay uyusmazlik yarat (iyzico paidPrice degismedi):
  // beklenenTahsilat = tutar_kurus + kargo -> retrieve'in dondugu tutarla artik tutmaz.
  wranglerD1("UPDATE siparisler SET tutar_kurus = tutar_kurus + 100 WHERE siparis_no = '" + no + "'");

  const d = await donusIstek(token);
  const s = d1Sorgu("SELECT durum FROM siparisler WHERE siparis_no = '" + no + "'")[0] || {};
  const m = await mockOku();

  // (a) ESKI KIRMIZI KANIT: eski kod 409 JSON (Location'siz) donerdi; artik 303 + Location
  //     SITEYE (env.SITE_URL — retrieve-hata koluyla ayni; harness'te worker origin'ine coz).
  //     Mutlak URL + siparis=hata + no: ham JSON degil, siteye tam yonlendirme.
  if (d.kod !== 303) { hatalar.push("HTTP " + d.kod + " (303 redirect olmali, 409 JSON DEGIL)"); }
  if (!/^https?:\/\//.test(d.yer) || d.yer.indexOf("siparis=hata") === -1) {
    hatalar.push("Location siteye tam yonlendirme degil: " + d.yer);
  }
  if (d.yer.indexOf("no=" + encodeURIComponent(no)) === -1) {
    hatalar.push("Location'da siparis no yok: " + d.yer);
  }
  // (b) durum/Telegram DAVRANISI KORUNDU (mimar: dokunma) — 'incele' + TUTARSIZLIK uyarisi.
  if (s.durum !== "incele") { hatalar.push("durum '" + s.durum + "' (incele olmali)"); }
  const uyari = m.telegramSayisi === tgOnce + 1 &&
    String((m.sonTelegram || {}).text || "").includes("TUTARSIZLIK");
  if (!uyari) { hatalar.push("Telegram TUTARSIZLIK uyarisi gitmedi (" + tgOnce + "->" +
    m.telegramSayisi + ")"); }

  rapor("16 callback tutar uyusmazligi", hatalar.length === 0,
    "HTTP " + d.kod + " -> " + d.yer + "; durum=" + s.durum + "; Telegram uyarisi=" +
    (uyari ? "gitti" : "YOK") + (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 17 — PARAMETRIK SATIR AYIRT EDILEBILIRLIGI (mimar paketi kalem 2): ayni sari urun FARKLI
 *  olculerle iki satir -> iyzico'ya giden basketItems'ta 2 BENZERSIZ id + adlarda olcu ozeti;
 *  Telegram bildiriminde iki satir birbirinden ayirt edilebilir. */
async function test17ParametrikSatirAyirt() {
  const hatalar = [];
  const KONF = require(path.join(KOK, "jenerator", "konfigurator.js"));
  const sema = JSON.parse(fs.readFileSync(
    path.join(KOK, "jenerator", "urunler", "olcuye-ozel-kutu-organizer.json"), "utf8"));
  const vd = KONF.varsayilanDegerler(sema);
  const set1 = Object.assign({}, vd, { ic_en: 30 });   // farkli ic en -> farkli olcu/fiyat
  const set2 = Object.assign({}, vd, { ic_en: 80 });
  const detay1 = KONF.detayMetni(sema, set1);
  const detay2 = KONF.detayMetni(sema, set2);

  const c = await baslatIstek([
    { id: "olcuye-ozel-kutu-organizer", malzeme: "PLA", renk: "Siyah", adet: 1, parametreler: set1 },
    { id: "olcuye-ozel-kutu-organizer", malzeme: "PLA", renk: "Siyah", adet: 1, parametreler: set2 },
  ]);
  if (c.kod !== 200) {
    return rapor("17 parametrik satir ayirt", false,
      "baslat: " + c.kod + " " + JSON.stringify(c.govde));
  }
  const init = (await mockOku()).sonInit;
  const urunKalem = (init.basketItems || []).filter((b) => b.id !== "gonderim");

  // (a) iki BENZERSIZ id (ayni urun id'si tekrar edince #1/#2 son eki)
  const idler = urunKalem.map((b) => b.id);
  if (idler.length !== 2 || new Set(idler).size !== 2) {
    hatalar.push("basketItems id benzersiz degil: " + JSON.stringify(idler));
  }
  if (!idler.every((x) => x.indexOf("olcuye-ozel-kutu-organizer#") === 0)) {
    hatalar.push("id son eki (#1/#2) yok: " + JSON.stringify(idler));
  }
  // (b) adlarda olcu ozeti + iki ad birbirinden FARKLI
  const ad1 = (urunKalem[0] || {}).name || "", ad2 = (urunKalem[1] || {}).name || "";
  if (!ad1.includes(detay1.slice(0, 60)) || !ad2.includes(detay2.slice(0, 60))) {
    hatalar.push("adlarda olcu ozeti yok: [" + ad1 + "] / [" + ad2 + "]");
  }
  if (ad1 === ad2) { hatalar.push("iki satir adi AYNI: " + ad1); }

  // (c) Telegram bildiriminde iki satir ayirt edilebilir (odeme SUCCESS -> siparisMesaji)
  const token = (await mockOku()).sonToken;
  const d = await donusIstek(token);
  await bekle(300);
  const tg = String(((await mockOku()).sonTelegram || {}).text || "");
  if (d.kod !== 303) { hatalar.push("donus HTTP " + d.kod); }
  if (!tg.includes(detay1) || !tg.includes(detay2)) {
    hatalar.push("Telegram'da iki olcu detayi ayirt edilemiyor: " + tg.slice(0, 200));
  }

  rapor("17 parametrik satir ayirt", hatalar.length === 0,
    "basketItems id=" + JSON.stringify(idler) + "; adlar ayri=" + (ad1 !== ad2) +
    "; Telegram iki detay=" + (tg.includes(detay1) && tg.includes(detay2)) +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

// ---------------------------------------------------------------- SIPARIS YONETIMI
// (tools/paket-siparis-yonetimi.md kabul 1-4 + 7; ONCE-KIRMIZI: bu testler uclar yokken
// 404/eksik-kolon ile kirmizi yanar — kanit icin src'siz kosum muhendis raporunda.)

async function yonetIstek(yontem, altYol, govdeObj, anahtar) {
  const basliklar = {};
  if (anahtar !== null) { basliklar["X-Yonet-Anahtar"] = anahtar === undefined ? TEST_YONET : anahtar; }
  if (govdeObj) { basliklar["Content-Type"] = "application/json"; }
  const c = await istekHam(yontem, WORKER_UC + "/yonet" + altYol, basliklar,
    govdeObj ? JSON.stringify(govdeObj) : null);
  let j = {};
  try { j = JSON.parse(c.metin); } catch (e) { /* HTML/binary yanit */ }
  return { kod: c.kod, govde: j, metin: c.metin, bas: c.bas };
}

/** 18 — YONETIM YETKISI (kabul 1): anahtarsiz/yanlis anahtar -> 404 (varlik sizmasin);
 *  dogru anahtar -> sayfa HTML + liste JSON (onceki testlerin fixture siparisleriyle).
 *  ⚠️ ANAHTAR ARTIK SORGU DIZESINDE TASINMAZ (cerez oturumu; --yonet-cerez alt kumesi
 *  bunun 47 iddiasini ayrica olcer). Burada anahtar YALNIZ X-Yonet-Anahtar basligiyla
 *  gider; anahtarsiz `GET /yonet` artik 404 DEGIL, sifre kutusudur (panel govdesi YOK). */
async function test18YonetimYetkisi() {
  const hatalar = [];
  // anahtarsiz (baslik hic yok) + yanlis anahtar -> 404, gövde jenerik
  const c1 = await yonetIstek("GET", "/liste", null, null);
  const c2 = await yonetIstek("GET", "/liste", null, "yanlis-anahtar");
  for (const [ad, c] of [["anahtarsiz liste", c1], ["yanlis anahtar", c2]]) {
    if (c.kod !== 404) { hatalar.push(ad + ": " + c.kod + " (404 olmali)"); }
    if ((c.metin || "").includes(TEST_YONET)) { hatalar.push(ad + ": anahtar yanita sizdi"); }
  }
  // anahtarsiz sayfa -> giris ekrani (200) ama PANEL DEGIL, anahtar da sizmiyor
  const c3 = await yonetIstek("GET", "/", null, null);
  if (c3.kod !== 200 || !/type="password"/.test(c3.metin) || /Sipariş Yönetimi/.test(c3.metin)) {
    hatalar.push("anahtarsiz sayfa: " + c3.kod + " (200 sifre kutusu olmali, panel DEGIL)");
  }
  if ((c3.metin || "").includes(TEST_YONET)) { hatalar.push("giris ekrani: anahtar yanita sizdi"); }
  // dogru anahtar (query parametresiyle de) -> liste JSON
  const c4 = await yonetIstek("GET", "/liste", null, undefined);
  if (c4.kod !== 200 || !Array.isArray(c4.govde.siparisler) || c4.govde.siparisler.length < 1) {
    hatalar.push("dogru anahtar liste: " + c4.kod + " " + JSON.stringify(c4.govde).slice(0, 120));
  }
  const ilk = (c4.govde.siparisler || [])[0] || {};
  if (!ilk.siparis_no || !ilk.musteri || !Array.isArray(ilk.kalemler)) {
    hatalar.push("liste satiri eksik alan: " + JSON.stringify(ilk).slice(0, 160));
  }
  const ilkKalem = (ilk.kalemler || [])[0];
  if (ilkKalem && !ilkKalem.baski_oneri) {
    hatalar.push("baski fisi onerisi yok: " + JSON.stringify(ilkKalem).slice(0, 160));
  }
  // sayfa HTML (anahtar BASLIKTA — sorgu dizesi yolu kapatildi)
  const c5 = await istekHam("GET", WORKER_UC + "/yonet", { "X-Yonet-Anahtar": TEST_YONET });
  if (c5.kod !== 200 || !/Sipariş Yönetimi/.test(c5.metin)) {
    hatalar.push("yonetim sayfasi: " + c5.kod);
  }
  // durum suzgeci
  const c6 = await yonetIstek("GET", "/liste?durum=havale-bekliyor", null, undefined);
  const hepsiHavale = (c6.govde.siparisler || []).every((s) => s.durum === "havale-bekliyor");
  if (c6.kod !== 200 || !hepsiHavale) { hatalar.push("durum suzgeci calismadi"); }
  rapor("18 yonetim yetkisi", hatalar.length === 0,
    "anahtarsiz/yanlis liste=404, anahtarsiz sayfa=sifre kutusu; dogru anahtar (baslik) liste=" +
    (c4.govde.siparisler || []).length +
    " siparis; sayfa HTML ok; suzgec ok" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** PANEL GRUPLAMA — goruntu katmani sirasi, grup-ici sira, kapsam mutasyonu ve bos grup. */
async function test18bPanelGruplama() {
  const hatalar = [];
  const panel = await istekHam("GET", WORKER_UC + "/yonet", { "X-Yonet-Anahtar": TEST_YONET });
  const scriptBas = panel.metin.lastIndexOf("<script>");
  const scriptSon = panel.metin.lastIndexOf("</script>");
  const elemanlar = {};
  const belge = { getElementById: (id) => {
    if (!elemanlar[id]) elemanlar[id] = { value: "", innerHTML: "", style: {},
      querySelectorAll: () => [] };
    return elemanlar[id];
  } };
  const baglam = { document: belge, fetch: async () => ({ status: 200,
    json: async () => ({ siparisler: [] }) }), navigator: {}, alert: () => {},
    confirm: () => true, console: console, encodeURIComponent: encodeURIComponent, Set: Set };
  if (panel.kod !== 200 || scriptBas < 0 || scriptSon <= scriptBas) {
    return rapor("18b panel gruplama", false, "panel scripti alinamadi: " + panel.kod);
  }
  vm.runInNewContext(panel.metin.slice(scriptBas + 8, scriptSon) +
    "\n;globalThis.__gruplar=siparisGruplariHtml;" +
    "globalThis.__kapsam=durumKapsamiTam;" +
    "globalThis.__tum=PANEL_TUM_DURUMLAR;globalThis.__sira=PANEL_GRUP_SIRASI;", baglam);

  const siparis = (no, durum) => ({ siparis_no: no, durum: durum, tarih: "2026-08-14T10:00",
    kanal: "site", tutar_kurus: 10000, kargo_kurus: 0, kdv_kurus: 1667,
    odeme_yontemi: "kart", musteri: { ad: "A", tel: "T", adres: "D", eposta: "E" },
    musteri_notu: "", kalemler: [], izinli_gecisler: [], durum_gecmisi: [], yazdir_komut: "x" });
  const html = baglam.__gruplar([
    siparis("TAM-9", "tamamlandi"), siparis("URE-8", "uretimde"),
    siparis("ODE-7", "odendi"), siparis("INC-6", "incele"),
    siparis("URE-5", "uretimde"), siparis("KAR-4", "kargolandi"),
    siparis("HAV-3", "havale-bekliyor"), siparis("BAS-2", "basarisiz"),
    siparis("BEK-1", "bekliyor"),
  ]);
  const basliklar = ["incele", "havale-bekliyor", "odendi", "uretimde", "kargolandi",
    "tamamlandi", "bekliyor", "basarisiz"];
  let onceki = -1;
  for (const durum of basliklar) {
    const konum = html.indexOf('data-durum="' + durum + '"');
    if (konum <= onceki) { hatalar.push("sira bozuk: " + durum); }
    onceki = konum;
  }
  if (html.indexOf("URE-8") > html.indexOf("URE-5")) {
    hatalar.push("uretimde grup-ici yeni->eski bozuk");
  }
  if (html.includes('data-durum="iptal"')) { hatalar.push("bos iptal grubu basildi"); }
  const normalKapsam = baglam.__kapsam(baglam.__tum, baglam.__sira);
  const sentetikKapsam = baglam.__kapsam([...baglam.__tum, "sentetik-durum"], baglam.__sira);
  if (!normalKapsam || sentetikKapsam) {
    hatalar.push("TUM_DURUMLAR sentetik mutasyonu kirmizi yanmadi");
  }
  const digerHtml = baglam.__gruplar([
    siparis("ODE-BILINEN", "odendi"), siparis("YENI-DURUM", "sentetik-durum"),
  ]);
  if (!digerHtml.includes('data-durum="diger"') || !digerHtml.includes("YENI-DURUM") ||
      digerHtml.indexOf('data-durum="diger"') < digerHtml.indexOf('data-durum="odendi"')) {
    hatalar.push("bilinmeyen durum en alttaki diger grubunda korunmadi");
  }

  rapor("18b panel gruplama", hatalar.length === 0,
    "sira=incele>havale-bekliyor>odendi>uretimde>kargolandi>tamamlandi>bekliyor>basarisiz; " +
    "grup-ici URE-8>URE-5; kapsam sentetik mutasyon=KIRMIZI+diger; bos iptal=yok" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 19 — DURUM MAKINESI (kabul 2): izinli gecisler yesil; izinsiz 400; 'kargolandi'ya
 *  /durum'dan GECILMEZ (tek yol /kargo); durum_gecmisi ayni satira islenir. */
async function test19DurumMakinesi() {
  const hatalar = [];
  // Taze havale siparisi (havale-bekliyor fixture'i)
  const c = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }],
    { odeme: "havale" });
  const no = (c.govde || {}).no;
  if (!no) { return rapor("19 durum makinesi", false, "havale baslat: " + c.kod); }

  // 🔴 K252 (20 Agu 2026) — BU BLOK YENI KURALA GORE GUNCELLENDI. Onceki hali sirali
  // ilerleme tablosunu (odendi->uretimde->kargolandi->tamamlandi) varsayiyordu; o tablo
  // kalkti. Kurallarin TAM kabul kapisi shop/test/siparis-durum-secici.mjs'tir (CI'da
  // kosar); burasi wrangler dev ucunda UCTAN UCA teyittir.
  // (a) operasyon ekseni SERBEST: 'uretimde' her mevcut durumdan secilir.
  const g1 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "uretimde" });
  if (g1.kod !== 200) {
    hatalar.push("operasyon serbest (->uretimde): " + g1.kod + "/" + g1.govde.hata +
                 " (200 olmali)");
  }
  // (b) GERI ALMA: 'tamamlandi' -> 'uretimde' gecerli; kargosuz tamamlama MUMKUN.
  const g2 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "tamamlandi" });
  const g3 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "uretimde" });
  if (g2.kod !== 200 || g3.kod !== 200) {
    hatalar.push("kargosuz tamamlama + geri alma: tamamlandi=" + g2.kod +
                 " uretimde=" + g3.kod);
  }
  // (c) TAHSILAT YALANI KAPISI: odeme durumu hedefi disaridan atanamaz.
  const g2b = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "incele" });
  if (g2b.kod !== 400 || g2b.govde.hata !== "odeme-durumu-elle-setlenemez") {
    hatalar.push("odeme ekseni (->incele): " + g2b.kod + "/" + g2b.govde.hata);
  }
  // 'kargolandi' /durum'dan REDDEDILIR (takip kodsuz kargolandi olusmasin)
  const g4 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "kargolandi" });
  if (g4.kod !== 400 || g4.govde.hata !== "kargo-ucunu-kullan") {
    hatalar.push("/durum'dan kargolandi: " + g4.kod + "/" + g4.govde.hata);
  }
  // bilinmeyen durum + bilinmeyen siparis
  const g5 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "ucuyor" });
  if (g5.kod !== 400 || g5.govde.hata !== "bilinmeyen-durum") {
    hatalar.push("bilinmeyen durum: " + g5.kod + "/" + g5.govde.hata);
  }
  const g6 = await yonetIstek("POST", "/durum", { siparis_no: "PR-000000-000000-YOK", durum: "iptal" });
  if (g6.kod !== 404) { hatalar.push("bilinmeyen siparis: " + g6.kod + " (404 olmali)"); }
  // 🔴 12 EYL 2026 — BU BLOK BAYATTI ve 23 gun GORUNMEDI (harness BOOT edemiyordu).
  // Eski hali "uretimde -> odendi = 400" bekliyordu; o kural K284 (f0b48630, 24 Agu 2026)
  // ile DEGISTI: `yonet.js::ODENDI_GERI_ALMA = ["uretimde","kargolandi","tamamlandi"]`.
  // Gerekce kaynakta yazili: bu durumlardaki siparis ZATEN odenmisti, 'odendi'ye donmek
  // yalan URETMEZ, yanlis ilerletmeyi geri alir. Test artik SOZLESMEYI olcer.
  // (a) GERI ALMA IZINLI: uretimde -> odendi = 200
  const g7 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "odendi" });
  if (g7.kod !== 200) {
    hatalar.push("geri alma (uretimde->odendi): " + g7.kod + "/" + g7.govde.hata + " (200 olmali)");
  }
  // (b) 🔴 TAHSILAT YALANI CAPASI — geri alma kapisi GENISLEMESIN: 'odendi' YALNIZ
  // ODENDI_GERI_ALMA kumesindeki bir durumdan secilebilir. Taze 'bekliyor' siparis
  // (hic odenmemis) o kumede DEGIL -> elle 'odendi' REDDEDILMELI. Bu satir silinirse
  // ODENDI_GERI_ALMA'ya "bekliyor" eklenmesi hicbir kirmizi yakmaz.
  const cOde = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const noOde = (cOde.govde || {}).no;
  const g7b = await yonetIstek("POST", "/durum", { siparis_no: noOde, durum: "odendi" });
  if (g7b.kod !== 400 || g7b.govde.hata !== "odeme-durumu-elle-setlenemez") {
    hatalar.push("odenmemis bekliyor->odendi: " + g7b.kod + "/" + g7b.govde.hata +
                 " (400/odeme-durumu-elle-setlenemez olmali)");
  }
  // (c) test 20 'uretimde' bir siparis kargolar (kargoGecisiGecerli TEK kaynak) -> geri sar.
  const g7c = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "uretimde" });
  if (g7c.kod !== 200) { hatalar.push("odendi->uretimde geri sarma: " + g7c.kod); }
  // D1 dogrulama + durum_gecmisi izi (5 gecis: uretimde, tamamlandi, uretimde, odendi, uretimde;
  // reddedilen hedefler gecmise YAZILMAZ — bu da ayri bir iddiadir)
  const s = d1Sorgu("SELECT durum, durum_gecmisi FROM siparisler WHERE siparis_no = '" + no + "'")[0] || {};
  let gecmis = [];
  try { gecmis = JSON.parse(s.durum_gecmisi || "[]"); } catch (e) { gecmis = []; }
  const bekGecmis = ["uretimde", "tamamlandi", "uretimde", "odendi", "uretimde"];
  if (s.durum !== "uretimde" || gecmis.length !== bekGecmis.length ||
      gecmis.some((k, i) => k.d !== bekGecmis[i] || !k.z)) {
    hatalar.push("D1/gecmis: " + JSON.stringify(s).slice(0, 200));
  }
  // her durum -> iptal (ikinci taze siparis uzerinde: bekliyor -> iptal).
  // Iptal SEBEP ister (yonet.js IPTAL_SEBEPLERI): sebepsiz ya da kume disi sebep 400 doner
  // ve satir DEGISMEZ; gecerli sebep gecmisin son kaydina "s" olarak yazilir.
  const c2 = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const no2 = (c2.govde || {}).no;
  const g8a = await yonetIstek("POST", "/durum", { siparis_no: no2, durum: "iptal" });
  if (g8a.kod !== 400 || (g8a.govde || {}).hata !== "iptal-sebebi-gerekli") {
    hatalar.push("sebepsiz iptal: " + g8a.kod + "/" + (g8a.govde || {}).hata);
  }
  const g8b = await yonetIstek("POST", "/durum",
    { siparis_no: no2, durum: "iptal", sebep: "kume-disi-sebep" });
  if (g8b.kod !== 400 || (g8b.govde || {}).hata !== "bilinmeyen-iptal-sebebi") {
    hatalar.push("kume disi sebeple iptal: " + g8b.kod + "/" + (g8b.govde || {}).hata);
  }
  const s2a = d1Sorgu("SELECT durum FROM siparisler WHERE siparis_no = '" + no2 + "'")[0] || {};
  if (s2a.durum !== "bekliyor") { hatalar.push("reddedilen iptal satiri degistirdi: " + s2a.durum); }
  const g8 = await yonetIstek("POST", "/durum",
    { siparis_no: no2, durum: "iptal", sebep: "musteri-vazgecti" });
  const s2 = d1Sorgu("SELECT durum, durum_gecmisi FROM siparisler WHERE siparis_no = '" +
    no2 + "'")[0] || {};
  let gecmis2 = [];
  try { gecmis2 = JSON.parse(s2.durum_gecmisi || "[]"); } catch (e) { gecmis2 = []; }
  const sonKayit = gecmis2[gecmis2.length - 1] || {};
  if (g8.kod !== 200 || s2.durum !== "iptal") {
    hatalar.push("bekliyor->iptal: " + g8.kod + "/" + s2.durum);
  }
  if (sonKayit.d !== "iptal" || sonKayit.s !== "musteri-vazgecti") {
    hatalar.push("iptal sebebi gecmise yazilmadi: " + JSON.stringify(sonKayit));
  }
  // iptal -> iptal reddedilir (gecis karari sebep kontrolunden ONCE gelir)
  const g9 = await yonetIstek("POST", "/durum", { siparis_no: no2, durum: "iptal" });
  if (g9.kod !== 400 || (g9.govde || {}).hata !== "gecersiz-gecis") {
    hatalar.push("iptal->iptal: " + g9.kod + "/" + (g9.govde || {}).hata + " (400 gecersiz-gecis olmali)");
  }
  rapor("19 durum makinesi", hatalar.length === 0,
    "izinli zincir havale-bekliyor->odendi->uretimde OK; kargolandi /durum'dan RED; " +
    "izinsiz/bilinmeyen RED; gecmis=" + JSON.stringify(gecmis) +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
  return no; // test 20 bu 'uretimde' siparisi kargolar
}

/** 20 — KARGO UCU (kabul 3): D1'de kargo_kodu/kargo_firma + durum 'kargolandi' + MOCK
 *  Resend'e e-posta (kime=musteri, govdede takip kodu). */
async function test20Kargo(no) {
  const hatalar = [];
  if (!no) { return rapor("20 kargo ucu", false, "test 19 siparis veremedi"); }
  const onceE = (await mockOku()).epostaSayisi;
  // eksik alanlar reddedilir
  const k1 = await yonetIstek("POST", "/kargo", { siparis_no: no, kargo_firma: "", kargo_kodu: "X" });
  if (k1.kod !== 400) { hatalar.push("bos firma: " + k1.kod); }
  // gecerli kargo
  const k2 = await yonetIstek("POST", "/kargo",
    { siparis_no: no, kargo_firma: "Yurtiçi Kargo", kargo_kodu: "YK123456789TR" });
  if (k2.kod !== 200) { hatalar.push("kargo ucu: " + k2.kod + " " + JSON.stringify(k2.govde)); }
  const s = d1Sorgu("SELECT durum, kargo_firma, kargo_kodu FROM siparisler " +
    "WHERE siparis_no = '" + no + "'")[0] || {};
  if (s.durum !== "kargolandi" || s.kargo_firma !== "Yurtiçi Kargo" ||
      s.kargo_kodu !== "YK123456789TR") {
    hatalar.push("D1: " + JSON.stringify(s));
  }
  await bekle(400); // e-posta ctx.waitUntil ile
  const m = await mockOku();
  const yeni = (m.epostalar || []).slice(onceE);
  const musteriE = yeni.find((e) => (e.to || []).includes(MUSTERI.eposta));
  if (!musteriE) { hatalar.push("musteri kargo e-postasi gitmedi (delta=" + yeni.length + ")"); }
  else {
    if (!(musteriE.html || "").includes("YK123456789TR")) { hatalar.push("e-postada takip kodu yok"); }
    if (!(musteriE.html || "").includes("Yurtiçi Kargo")) { hatalar.push("e-postada firma yok"); }
    if (!(musteriE.subject || "").includes(no)) { hatalar.push("e-posta konusunda siparis no yok"); }
    if ((musteriE.auth || "") !== "Bearer " + TEST_RESEND_KEY) { hatalar.push("Resend yetkisi yanlis"); }
  }
  // kargolandi -> tamamlandi (zincirin sonu)
  const g = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "tamamlandi" });
  if (g.kod !== 200) { hatalar.push("kargolandi->tamamlandi: " + g.kod); }
  // 🔴 12 EYL 2026 — eski satir "tamamlandi -> odendi = 400" bekliyordu; K284'ten
  // (f0b48630, 24 Agu) beri 'tamamlandi' de ODENDI_GERI_ALMA kumesinde, yani 200.
  // Kumeyi DARALTAN bir degisiklik bu satiri kirmizi yakar (capa budur); GENISLETEN
  // degisiklik test 19 (b) satirinda yanar.
  const g2 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "odendi" });
  if (g2.kod !== 200) {
    hatalar.push("geri alma (tamamlandi->odendi): " + g2.kod + "/" + g2.govde.hata + " (200 olmali)");
  }
  const s2 = d1Sorgu("SELECT durum FROM siparisler WHERE siparis_no = '" + no + "'")[0] || {};
  if (s2.durum !== "odendi") { hatalar.push("geri alma D1'e yazilmadi: " + JSON.stringify(s2)); }
  rapor("20 kargo ucu", hatalar.length === 0,
    "D1 " + JSON.stringify(s) + "; musteri e-postasi takip koduyla gitti; " +
    "tamamlandi zinciri OK; tamamlandi->odendi GERI ALMA izinli (K284)" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 21 — E-POSTA TETIGI (kabul 4): mock callback 'odendi' akisinda 2 e-posta
 *  (musteri + BILDIRIM_EPOSTA); havale baslatmada da 2; icerik dokum + adres tasir;
 *  idempotens: ayni token 2. kez -> e-posta TEKRARLANMAZ. */
async function test21EpostaTetigi() {
  const hatalar = [];
  // (a) kart akisi: baslat -> callback -> 'odendi' -> 2 e-posta
  const onceE = (await mockOku()).epostaSayisi;
  const c = await baslatIstek([{ id: "test-kdv-75", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const no = (c.govde || {}).no;
  const token = (await mockOku()).sonToken;
  await donusIstek(token);
  await bekle(400);
  const m1 = await mockOku();
  const yeniA = (m1.epostalar || []).slice(onceE);
  const musteriE = yeniA.find((e) => (e.to || []).includes(MUSTERI.eposta));
  const saticiE = yeniA.find((e) => (e.to || []).includes(TEST_BILDIRIM));
  if (yeniA.length !== 2 || !musteriE || !saticiE) {
    hatalar.push("odendi akisi e-posta: " + yeniA.length + " (2 olmali; musteri=" +
      !!musteriE + " satici=" + !!saticiE + ")");
  }
  if (musteriE) {
    const h = musteriE.html || "";
    // dokum: 75 PLA = 75,00; kargo 0 ("Bedava" satiri) -> toplam 75,00; KDV 12,50; adres; siparis no
    for (const bekleP of [no, "75,00 TL", "Bedava", "12,50 TL", MUSTERI.adres]) {
      if (!h.includes(bekleP)) { hatalar.push("onay e-postasinda eksik: " + bekleP); }
    }
    // WhatsApp kapanis satiri e-posta cercevesinden CIKARILDI (eposta.js, 14 Eki karari):
    // geri gelirse KIRMIZI.
    if (/wa\.me\//.test(h)) { hatalar.push("onay e-postasinda wa.me bagi geri geldi"); }
    if (/3D\s*bask/i.test(h)) { hatalar.push("e-postada '3D baski' gecti (yasak ifade)"); }
    if ((musteriE.from || "") !== "PRUVO <siparis@pruvo3d.com>") {
      hatalar.push("gonderen: " + musteriE.from);
    }
  }
  // idempotens: ayni token 2. kez -> yeni e-posta YOK
  await donusIstek(token);
  await bekle(400);
  const m2 = await mockOku();
  if (m2.epostaSayisi !== m1.epostaSayisi) {
    hatalar.push("tekrar callback'te e-posta tekrarlandi (" + m1.epostaSayisi + "->" +
      m2.epostaSayisi + ")");
  }
  // (b) havale baslatmada da onay e-postasi (2 adet, 'havale' tonu)
  const onceH = m2.epostaSayisi;
  await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }],
    { odeme: "havale" });
  await bekle(400);
  const m3 = await mockOku();
  const yeniH = (m3.epostalar || []).slice(onceH);
  const havaleE = yeniH.find((e) => (e.to || []).includes(MUSTERI.eposta));
  if (yeniH.length !== 2 || !havaleE) {
    hatalar.push("havale akisi e-posta: " + yeniH.length + " (2 olmali)");
  }
  if (havaleE && !/[Hh]avale/.test(havaleE.html || "")) {
    hatalar.push("havale e-postasinda havale notu yok");
  }
  if (havaleE && /Ödemeniz alındı/.test(havaleE.html || "")) {
    hatalar.push("havale e-postasi 'odeme alindi' tonunda (para henuz gorulmedi)");
  }
  rapor("21 e-posta tetigi", hatalar.length === 0,
    "odendi: musteri+" + TEST_BILDIRIM + " 2 e-posta (dokum+adres+no); tekrar callback'te " +
    "tekrarlanmadi; havale: 2 e-posta, dogru ton" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 22 — STL INDIRME, COK-PARCA (kabul 7 + mimar duzeltme turu): normal urunde parca
 *  listesi ucu (stl-liste) + tek tek parca indirme (id+dosya; listede olmayan/traversal
 *  404); dosyasiz urunde acik "yok" notu; sari satirda derleyici ciktisi DEGISMEDI;
 *  anahtarsiz -> 404; zip YOK. */
async function test22Stl() {
  const hatalar = [];
  // Fixture siparisi: tek parcali (a) + iki parcali (b) + dosyasiz (100) + sari (kutu)
  const KONF = require(path.join(KOK, "jenerator", "konfigurator.js"));
  const sema = JSON.parse(fs.readFileSync(
    path.join(KOK, "jenerator", "urunler", "olcuye-ozel-kutu-organizer.json"), "utf8"));
  const c = await baslatIstek([
    { id: "test-urun-a", malzeme: "PLA", renk: "Siyah", adet: 1 },
    { id: "test-urun-b", malzeme: "PLA", renk: "Siyah", adet: 1 },
    { id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 },
    { id: "olcuye-ozel-kutu-organizer", malzeme: "PLA", renk: "Siyah", adet: 1,
      parametreler: KONF.varsayilanDegerler(sema) },
  ]);
  const no = (c.govde || {}).no;
  if (!no) { return rapor("22 stl indirme (cok-parca)", false, "baslat: " + c.kod + " " + JSON.stringify(c.govde)); }

  // anahtarsiz -> 404 (iki uc da)
  const s0a = await yonetIstek("GET", "/stl-liste?id=test-urun-b", null, null);
  const s0b = await yonetIstek("GET", "/stl?id=test-urun-b&dosya=govde.stl", null, null);
  if (s0a.kod !== 404 || s0b.kod !== 404) {
    hatalar.push("anahtarsiz stl-liste/stl: " + s0a.kod + "/" + s0b.kod);
  }
  // (a) parca listesi: b -> 2 parca (adlar+boyut), a -> 1 parca, 100 -> bos + "yok" notu
  const l1 = await yonetIstek("GET", "/stl-liste?id=test-urun-b");
  const adlar = ((l1.govde || {}).parcalar || []).map((p) => p.dosya).sort();
  if (l1.kod !== 200 || adlar.join(",") !== "govde.stl,kapak.stl") {
    hatalar.push("b parca listesi: " + l1.kod + " " + JSON.stringify(l1.govde).slice(0, 120));
  }
  if (((l1.govde || {}).parcalar || []).some((p) => !(p.boyut > 0))) {
    hatalar.push("parca boyutlari yok: " + JSON.stringify(l1.govde));
  }
  const l2 = await yonetIstek("GET", "/stl-liste?id=test-urun-a");
  if (l2.kod !== 200 || ((l2.govde || {}).parcalar || []).length !== 1) {
    hatalar.push("a parca listesi: " + JSON.stringify(l2.govde).slice(0, 120));
  }
  const l3 = await yonetIstek("GET", "/stl-liste?id=test-urun-100");
  if (l3.kod !== 200 || ((l3.govde || {}).parcalar || []).length !== 0 ||
      !(l3.govde.not || "").includes("test-urun-100")) {
    hatalar.push("dosyasiz urun listesi/notu: " + JSON.stringify(l3.govde).slice(0, 160));
  }
  // (b) tek parca indirme + Content-Disposition (siparis_no verilirse one eklenir)
  const s1 = await yonetIstek("GET", "/stl?id=test-urun-b&dosya=kapak.stl&siparis_no=" + no);
  const cd1 = ((s1.bas || {})["content-disposition"]) || "";
  if (s1.kod !== 200 || s1.metin !== "R2TESTSTL b kapak parcasi") {
    hatalar.push("parca indirme: " + s1.kod + " icerik=" + JSON.stringify(s1.metin.slice(0, 40)));
  }
  if (!cd1.includes(no + "-kapak.stl")) { hatalar.push("Content-Disposition: " + cd1); }
  const s1b = await yonetIstek("GET", "/stl?id=test-urun-a&dosya=test-urun-a.stl");
  const cd1b = ((s1b.bas || {})["content-disposition"]) || "";
  if (s1b.kod !== 200 || !cd1b.includes("test-urun-a.stl")) {
    hatalar.push("tek parcali indirme: " + s1b.kod + " " + cd1b);
  }
  // (c) dosya adi dogrulamasi: listede olmayan ad + path traversal -> 404 (govde sizmaz)
  const k1 = await yonetIstek("GET", "/stl?id=test-urun-b&dosya=olmayan.stl");
  const k2 = await yonetIstek("GET", "/stl?id=test-urun-b&dosya=..%2Ftest-urun-a%2Ftest-urun-a.stl");
  const k3 = await yonetIstek("GET", "/stl?id=test-urun-b&dosya=" +
    encodeURIComponent("../../urunler/x.jpg"));
  if (k1.kod !== 404 || k2.kod !== 404 || k3.kod !== 404) {
    hatalar.push("dogrulama: olmayan=" + k1.kod + " traversal=" + k2.kod + "/" + k3.kod +
      " (hepsi 404 olmali)");
  }
  if ((k2.metin || "").includes("R2TESTSTL")) { hatalar.push("traversal icerik SIZDI"); }
  // (d) sari satir DEGISMEDI: kalem yolu derleyici ciktisi + IC anahtari
  const onceIc = (await mockOku()).icDerleSayisi;
  const s3 = await yonetIstek("GET", "/stl?siparis_no=" + no + "&kalem=3");
  const cd3 = ((s3.bas || {})["content-disposition"]) || "";
  const mIc = await mockOku();
  if (s3.kod !== 200 || !s3.metin.includes("MOCKSTL-olcuye-ozel-kutu-organizer")) {
    hatalar.push("sari stl: " + s3.kod + " icerik=" + JSON.stringify(s3.metin.slice(84, 130)));
  }
  if (!cd3.includes(no + "-olcuye-ozel-kutu-organizer.stl")) { hatalar.push("sari Content-Disposition: " + cd3); }
  if (mIc.icDerleSayisi !== onceIc + 1 || (mIc.sonIcDerle || {}).anahtar !== TEST_IC) {
    hatalar.push("ic-derle cagrisi/anahtari: " + JSON.stringify(mIc.sonIcDerle));
  }
  // (e) normal kaleme kalem-yolu artik parca listesine yonlendirir (400), bilinmeyen kalem 404
  const s4 = await yonetIstek("GET", "/stl?siparis_no=" + no + "&kalem=0");
  if (s4.kod !== 400 || s4.govde.hata !== "parca-listesi-kullan") {
    hatalar.push("normal kaleme kalem-yolu: " + s4.kod + "/" + (s4.govde || {}).hata +
      " (400/parca-listesi-kullan olmali)");
  }
  const s5 = await yonetIstek("GET", "/stl?siparis_no=" + no + "&kalem=9");
  if (s5.kod !== 404) { hatalar.push("bilinmeyen kalem: " + s5.kod); }
  rapor("22 stl indirme (cok-parca)", hatalar.length === 0,
    "liste b=" + adlar.join("+") + ", a=1 parca, dosyasiz=bos+not; indirme CD=" + cd1 +
    "; olmayan/traversal=404; sari=derleyici (" + cd3 + ", IC anahtarli); anahtarsiz=404" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 24 — URUN KODU + LINK (mimar mikro paketi, kalem basligi urun sayfasina tiklanabilir
 *  link + "Urun kodu" satiri). ONCE-KIRMIZI: eski satirHtml urun_url/"Urun kodu" uretmiyordu
 *  -> asagidaki kontroller kod degismeden kirmizi yanar (kanit: muhendis raporunda).
 *  (a) /liste JSON'da kalemde urun_url = SITE_URL + /urun/<id>/ ;
 *  (b) sayfadan (deploy edilecek GERCEK kaynak, kopya DEGIL) esc()+satirHtml() cekilip
 *      vm'de calistirilir: normal kalemde href+target=_blank+rel=noopener+"Urun kodu: <id>"
 *      var; sahte id/baslik'a <script>/<img> soksan HAM sizmiyor (esc() kaciyor). */
async function test24UrunKoduLinki() {
  const hatalar = [];
  const c = await baslatIstek([{ id: "test-urun-a", malzeme: "PLA", renk: "Siyah", adet: 1 }]);
  const no = (c.govde || {}).no;
  if (!no) { return rapor("24 urun kodu linki", false, "baslat: " + c.kod + " " + JSON.stringify(c.govde)); }

  // (a) /liste JSON: urun_url dogru mu (test kurulumunda SITE_URL "https://pruvo3d.com")
  const l = await yonetIstek("GET", "/liste");
  const siparis = (l.govde.siparisler || []).find((s) => s.siparis_no === no);
  const kalem = siparis && siparis.kalemler && siparis.kalemler[0];
  const beklenenUrl = "https://pruvo3d.com/urun/test-urun-a/";
  if (!kalem || kalem.urun_url !== beklenenUrl) {
    hatalar.push("/liste urun_url: " + JSON.stringify(kalem && kalem.urun_url) +
      " (beklenen " + beklenenUrl + ")");
  }

  // (b) sayfadaki GERCEK esc()/satirHtml() kaynagini cek (kopya yazmiyoruz — deploy
  //     edilen kod sinanir), vm'de calistir.
  const sayfa = await istekHam("GET", WORKER_UC + "/yonet", { "X-Yonet-Anahtar": TEST_YONET });
  // YAPISAL cikarim (metin siniri DEGIL): sayfanin <script> blogu alinir, icinden ihtiyac
  // duyulan fonksiyonlar DENGELI SUSLU PARANTEZLE cekilir. Sonraki fonksiyonun adina/dizisine
  // bagimli olmadigi icin yeni bir yardimci eklenince sinir KAYMAZ (eski dilim "function
  // kaynakHtml" ile "function boyutMetni" arasini kesiyordu; 4b6f16ac araya kaynakLinkHtml
  // ekleyince blok yarim cikti -> vm'de SyntaxError). Yalniz adini bildigimiz fonksiyonlar
  // cikar; olculen yuzey (satirHtml + dogrudan bagimlilari) DEGISMEZ.
  const scriptAl = (html) => {
    const m = /<script>([\s\S]*?)<\/script>/.exec(html);
    return m ? m[1] : null;
  };
  const fonksiyonAl = (kaynak, ad) => {
    const b = kaynak.indexOf("function " + ad + "(");
    if (b < 0) { return null; }
    const ac = kaynak.indexOf("{", b);
    if (ac < 0) { return null; }
    let derinlik = 0;
    for (let i = ac; i < kaynak.length; i++) {
      if (kaynak[i] === "{") { derinlik++; }
      else if (kaynak[i] === "}") { derinlik--; if (derinlik === 0) { return kaynak.slice(b, i + 1); } }
    }
    return null;
  };
  const kaynakScript = scriptAl(sayfa.metin) || "";
  // satirHtml'in dogrudan bagimli oldugu yardimcilar: esc (kacis), kaynakHtml (uretim dosyasi
  // satiri) + kaynakLinkHtml (uretici kaynagi satiri). Hepsi cekilir; satirHtml tek basina
  // vm'de "kaynakHtml is not defined" verirdi.
  const parcaAdlari = ["esc", "kaynakHtml", "kaynakLinkHtml", "satirHtml"];
  const parcalar = parcaAdlari.map((ad) => fonksiyonAl(kaynakScript, ad));
  const kaynakBilesimi = parcalar.every(Boolean) ? parcalar.join("\n") : null;
  if (!kaynakBilesimi) {
    hatalar.push("sayfa kaynaginda esc/satirHtml bulunamadi (sayfa yapisi degisti mi?)");
  } else {
    const baglam = {};
    vm.createContext(baglam);
    vm.runInContext(kaynakBilesimi, baglam, { filename: "yonet-sayfa.js" });
    if (typeof baglam.satirHtml !== "function") {
      hatalar.push("satirHtml vm'de tanimlanamadi");
    } else {
      const normal = baglam.satirHtml("PR-TEST-1", {
        kalem: 0, id: "test-urun-a", baslik: "Test Ürün A", malzeme: "PLA", renk: "Siyah",
        adet: 1, parametrik: false, parametre_detay: "", baski_oneri: "Genel öneri",
        urun_url: beklenenUrl,
      });
      if (!/<a href="https:\/\/pruvo3d\.com\/urun\/test-urun-a\/" target="_blank" rel="noopener">Test Ürün A<\/a>/
          .test(normal)) {
        hatalar.push("normal kalem: href/target=_blank/rel=noopener eksik -> " + normal.slice(0, 220));
      }
      if (!/Ürün kodu: test-urun-a/.test(normal)) {
        hatalar.push("normal kalem: 'Ürün kodu' satiri yok -> " + normal.slice(0, 220));
      }
      // Sahte (zararli) id/baslik: esc() kacirmazsa HAM <script>/<img ...> HTML'e sizar.
      const zararli = baglam.satirHtml("PR-TEST-2", {
        kalem: 1, id: "<script>alert(1)</script>", baslik: "<img src=x onerror=alert(2)>",
        malzeme: "PLA", renk: "Siyah", adet: 1, parametrik: false, parametre_detay: "",
        baski_oneri: "x", urun_url: "https://pruvo3d.com/urun/<script>alert(1)</script>/",
      });
      if (/<script>|<img /i.test(zararli)) {
        hatalar.push("KACIS YOK — HAM HTML SIZDI: " + zararli.slice(0, 220));
      }
      if (!/&lt;script&gt;/.test(zararli)) {
        hatalar.push("sahte id/baslik kacislanmadi (esc() calismiyor olabilir)");
      }
    }
  }
  rapor("24 urun kodu linki", hatalar.length === 0,
    "/liste urun_url=" + beklenenUrl + "; gercek satirHtml -> normal kalemde " +
    "href+target=_blank+rel=noopener+'Ürün kodu:' var; sahte id/baslik kacislaniyor" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 27 — GIRIS CEREZI UCTAN UCA (GERCEK worker + GERCEK HTTP; --yonet-cerez alt kumesi
 *  ayni ekseni modul duzeyinde 47 iddiayla olcer, bu ise workerd'in kendisinden gecirir):
 *  sifre kutusu -> POST -> Set-Cookie -> panel -> /liste -> panelin kurdugu indirme ucu.
 *  Ayrica: sorgu dizesi ARTIK YETKILENDIRMEZ, yanlis sifre ayirt EDILEMEZ. */
async function test27GirisCerezi() {
  const hatalar = [];
  const cerezAl = (bas) => {
    const h = bas && bas["set-cookie"];
    const dize = Array.isArray(h) ? h.join("\n") : (h || "");
    return dize;
  };

  // (a) cerezsiz GET /yonet -> sifre kutusu (panel govdesi/PII YOK)
  const g = await istekHam("GET", WORKER_UC + "/yonet");
  if (g.kod !== 200 || !/type="password"/.test(g.metin) || /Sipariş Yönetimi/.test(g.metin)) {
    hatalar.push("(a) cerezsiz sayfa: " + g.kod + " sifre-alani=" + /type="password"/.test(g.metin));
  }
  if (/siparis_no|musteri_tel|kalemler/.test(g.metin)) { hatalar.push("(a) giris ekraninda siparis verisi"); }

  // (b) DOGRU sifre POST -> 302 + Set-Cookie (bayraklar AYRI AYRI)
  const p = await istekHam("POST", WORKER_UC + "/yonet",
    { "Content-Type": "application/x-www-form-urlencoded" }, "sifre=" + encodeURIComponent(TEST_YONET));
  const cerezBaslik = cerezAl(p.bas);
  if (p.kod !== 302) { hatalar.push("(b) POST kodu: " + p.kod + " (302 olmali)"); }
  if (p.yer !== "/api/shop/yonet") { hatalar.push("(b) Location: " + JSON.stringify(p.yer)); }
  for (const bayrak of ["HttpOnly", "Secure", "SameSite=Strict", "Path=/", "Max-Age=43200"]) {
    if (!cerezBaslik.includes(bayrak)) { hatalar.push("(b) Set-Cookie'de " + bayrak + " YOK"); }
  }
  const cerez = cerezBaslik.split(";")[0];

  // (c) cerezle panel + liste + panelin kurdugu indirme ucu (URL'de anahtar YOK)
  const panel = await istekHam("GET", WORKER_UC + "/yonet", { Cookie: cerez });
  if (panel.kod !== 200 || !/Sipariş Yönetimi/.test(panel.metin)) {
    hatalar.push("(c) cerezli panel: " + panel.kod);
  }
  if (/anahtar=/i.test(panel.metin) || /location\.search/i.test(panel.metin)) {
    hatalar.push("(c) panel HTML'i hala anahtari URL'den okuyor/gomuyor");
  }
  const lst = await istekHam("GET", WORKER_UC + "/yonet/liste", { Cookie: cerez });
  if (lst.kod !== 200 || !/"siparisler"/.test(lst.metin)) { hatalar.push("(c) cerezli liste: " + lst.kod); }
  // Panelin <a href> ile gittigi uc: ANAHTARSIZ URL + cerez -> 200 (gezinme de cerezi tasir)
  const ind = await istekHam("GET", WORKER_UC + "/yonet/stl-liste?id=test-urun-b", { Cookie: cerez });
  if (ind.kod !== 200 || !/"parcalar"/.test(ind.metin)) { hatalar.push("(c) cerezli indirme ucu: " + ind.kod); }

  // (d) SORGU DIZESI ARTIK YETKILENDIRMEZ (isin BAS SEBEBI)
  const q = await istekHam("GET", WORKER_UC + "/yonet/liste?anahtar=" + TEST_YONET);
  if (q.kod !== 404) { hatalar.push("(d) ?anahtar= ile liste: " + q.kod + " (404 olmali)"); }
  const qs = await istekHam("GET", WORKER_UC + "/yonet?anahtar=" + TEST_YONET);
  if (qs.kod !== 200 || /Sipariş Yönetimi/.test(qs.metin)) {
    hatalar.push("(d) ?anahtar= ile sayfa PANELI verdi: " + qs.kod);
  }

  // (e) YANLIS/BOS sifre -> ayirt EDILEMEZ, Set-Cookie YOK
  const y = await istekHam("POST", WORKER_UC + "/yonet",
    { "Content-Type": "application/x-www-form-urlencoded" }, "sifre=tamamen-yanlis");
  const b = await istekHam("POST", WORKER_UC + "/yonet",
    { "Content-Type": "application/x-www-form-urlencoded" }, "");
  for (const [ad, c] of [["yanlis", y], ["bos", b]]) {
    if (cerezAl(c.bas)) { hatalar.push("(e) " + ad + " sifrede Set-Cookie verildi"); }
    if (c.kod !== g.kod || c.metin !== g.metin) {
      hatalar.push("(e) " + ad + " sifre yaniti cerezsiz-GET'ten AYIRT EDILEBILIR (" +
        c.kod + "/" + g.kod + ")");
    }
    if ((c.metin || "").includes(TEST_YONET)) { hatalar.push("(e) " + ad + ": anahtar govdeye sizdi"); }
  }

  rapor("27 giris cerezi uctan uca", hatalar.length === 0,
    "sifre kutusu -> POST 302 + Set-Cookie(HttpOnly/Secure/SameSite=Strict/Path=//12sa) -> " +
    "panel 200 + /liste 200 + anahtarsiz indirme ucu 200; ?anahtar= liste=404 & sayfa=form; " +
    "yanlis/bos sifre ayirt edilemez, Set-Cookie yok" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

/** 23 — ANAHTARSIZ KURULUM (kabul 4b + 1b): worker YONET_ANAHTAR'siz + RESEND_API_KEY'siz
 *  yeniden baslar -> dogru anahtar bile 404 (ozellik kapali); havale siparisi YINE olusur
 *  + Telegram'a "e-posta gonderilemedi (anahtar yok)" duser (SESSIZ ATLAMA YOK). */
async function test24EpostaLinkResim() {
  const hatalar = [];
  const RURL = "https://media.pruvo3d.com/urunler/test-resim-var-1.jpg";
  const onceE = (await mockOku()).epostaSayisi;
  // Sepet: resimli + resimsiz + enjekte-baslikli (hepsi kart akisi)
  const c = await baslatIstek([
    { id: "test-resim-var", malzeme: "PLA", renk: "Siyah", adet: 1 },
    { id: "test-resim-yok", malzeme: "PLA", renk: "Siyah", adet: 1 },
    { id: "test-eposta-xss", malzeme: "PLA", renk: "Siyah", adet: 1 },
  ]);
  const no = (c.govde || {}).no;
  if (c.kod !== 200 || !no) {
    return rapor("24 e-posta link+resim", false, "baslat: " + c.kod + " " + JSON.stringify(c.govde));
  }
  // (index.js CARRY) D1 siparis urunler JSON'unda gorsel tasindi mi? (resimli=URL, resimsiz=bos)
  const row = d1Sorgu("SELECT urunler FROM siparisler WHERE siparis_no = '" + no + "'")[0] || {};
  let db = [];
  try { db = JSON.parse(row.urunler) || []; } catch (e) { /* bos */ }
  const rv = db.find((s) => s.id === "test-resim-var") || {};
  const ry = db.find((s) => s.id === "test-resim-yok") || {};
  if (rv.gorsel !== RURL) { hatalar.push("D1 urunler JSON gorsel tasinmadi: " + JSON.stringify(rv.gorsel)); }
  if (ry.gorsel !== "") { hatalar.push("resimsiz kalemde gorsel bos degil: " + JSON.stringify(ry.gorsel)); }

  // Odeme -> onay e-postasi (musteri + satici kopyasi AYNI sablon)
  const token = (await mockOku()).sonToken;
  await donusIstek(token);
  await bekle(400);
  const m1 = await mockOku();
  const yeni = (m1.epostalar || []).slice(onceE);
  const musteriE = yeni.find((e) => (e.to || []).includes(MUSTERI.eposta));
  const saticiE = yeni.find((e) => (e.to || []).includes(TEST_BILDIRIM));
  if (!musteriE || !saticiE) {
    hatalar.push("onay e-postasi eksik (musteri=" + !!musteriE + " satici=" + !!saticiE + ")");
  }
  for (const [ad, e] of [["musteri", musteriE], ["satici", saticiE]]) {
    if (!e) { continue; }
    const h = e.html || "";
    if (!h.includes("href='https://pruvo3d.com/urun/test-resim-var/'")) { hatalar.push(ad + ": resimli link yok"); }
    if (!h.includes("href='https://pruvo3d.com/urun/test-resim-yok/'")) { hatalar.push(ad + ": resimsiz link yok"); }
    if (!h.includes("<img src='" + RURL + "'")) { hatalar.push(ad + ": resimli kalemde img yok"); }
    // resimsiz + xss kaleminde gorsel yok -> TAM 1 img (yalniz resimli)
    const imgN = (h.match(/<img /g) || []).length;
    if (imgN !== 1) { hatalar.push(ad + ": img sayisi " + imgN + " (1 olmali; resimsiz kalemde img basmamali)"); }
    if (h.includes("<script>")) { hatalar.push(ad + ": ham <script> sizdi (XSS)"); }
    if (!h.includes("&lt;script&gt;")) { hatalar.push(ad + ": kacisli &lt;script&gt; yok"); }
  }

  // Kargo e-postasi da link+resim tasir (odendi -> uretimde -> kargolandi)
  const g1 = await yonetIstek("POST", "/durum", { siparis_no: no, durum: "uretimde" });
  if (g1.kod !== 200) { hatalar.push("odendi->uretimde: " + g1.kod + " " + JSON.stringify(g1.govde)); }
  const onceK = (await mockOku()).epostaSayisi;
  const g2 = await yonetIstek("POST", "/kargo",
    { siparis_no: no, kargo_firma: "Aras Kargo", kargo_kodu: "AR24LINKTR" });
  if (g2.kod !== 200) { hatalar.push("kargo ucu: " + g2.kod + " " + JSON.stringify(g2.govde)); }
  await bekle(400);
  const kargoE = ((await mockOku()).epostalar || []).slice(onceK)
    .find((e) => (e.to || []).includes(MUSTERI.eposta));
  if (!kargoE) { hatalar.push("kargo e-postasi gitmedi"); }
  else {
    const h = kargoE.html || "";
    if (!h.includes("href='https://pruvo3d.com/urun/test-resim-var/'")) { hatalar.push("kargo: resimli link yok"); }
    if (!h.includes("<img src='" + RURL + "'")) { hatalar.push("kargo: img yok"); }
    if (!h.includes("AR24LINKTR")) { hatalar.push("kargo: takip kodu yok"); }
  }
  rapor("24 e-posta link+resim", hatalar.length === 0,
    "D1 gorsel tasindi (resimli=URL, resimsiz=bos); onay musteri+satici link+img (resimsiz kalem img YOK); " +
    "enjekte baslik kacisli; kargo e-postasi link+img" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

async function test23AnahtarsizKurulum() {
  const hatalar = [];
  workerDurdur();
  await bekle(1500);
  await workerBaslat({
    IYZICO_BASE_URL: "http://127.0.0.1:" + MOCK_PORT,
    IYZICO_API_KEY: TEST_API_KEY,
    IYZICO_SECRET_KEY: TEST_SECRET,
    TELEGRAM_API: "http://127.0.0.1:" + MOCK_PORT,
    TELEGRAM_TOKEN: "0000:test",
    SITE_URL: "https://pruvo3d.com",
    HAVALE_IBAN: TEST_IBAN,
    HAVALE_UNVAN: TEST_UNVAN,
    BILDIRIM_EPOSTA: TEST_BILDIRIM,
    // BILEREK YOK: YONET_ANAHTAR (yonetim kapali) + RESEND_API_KEY/RESEND_URL (e-posta yok)
  });
  // (a) yonetim: dogru anahtar bile 404 (secret tanimsiz -> ozellik kapali, varlik sizmasin)
  const y = await yonetIstek("GET", "/liste");
  if (y.kod !== 404) { hatalar.push("secret'siz yonetim: " + y.kod + " (404 olmali)"); }
  // (b) e-posta anahtari yokken siparis akisi BOZULMAZ + Telegram uyarisi
  const onceTg = (await mockOku()).telegramSayisi;
  const onceE = (await mockOku()).epostaSayisi;
  const c = await baslatIstek([{ id: "test-urun-100", malzeme: "PLA", renk: "Siyah", adet: 1 }],
    { odeme: "havale" });
  const no = (c.govde || {}).no;
  const s = no ? d1Sorgu("SELECT durum FROM siparisler WHERE siparis_no = '" + no + "'")[0] : null;
  if (c.kod !== 200 || !s || s.durum !== "havale-bekliyor") {
    hatalar.push("anahtar yokken siparis akisi bozuldu: " + c.kod + " " + JSON.stringify(s));
  }
  await bekle(500);
  const m = await mockOku();
  const tgDelta = m.telegramSayisi - onceTg;
  // havale bildirimi (1) + e-posta uyarisi (1) = 2 telegram; sira deterministik DEGIL
  // (ikisi de ctx.waitUntil) -> yeni mesajlarin HERHANGI birinde uyari aranir.
  const yeniTg = (m.telegramlar || []).slice(onceTg).map((t) => String(t.text || ""));
  const uyariVar = tgDelta >= 2 &&
    yeniTg.some((t) => t.includes("e-posta gönderilemedi (anahtar yok)"));
  if (!uyariVar) {
    hatalar.push("Telegram e-posta uyarisi yok (delta=" + tgDelta + ", yeni=" +
      yeniTg.map((t) => t.slice(0, 40)).join(" || ") + ")");
  }
  if (m.epostaSayisi !== onceE) { hatalar.push("anahtar yokken Resend'e istek gitti"); }
  rapor("23 anahtarsiz kurulum", hatalar.length === 0,
    "YONET_ANAHTAR'siz yonetim=404; RESEND_API_KEY'siz havale siparisi olustu (" +
    (s || {}).durum + ") + Telegram 'anahtar yok' uyarisi; Resend'e istek gitmedi" +
    (hatalar.length ? " | HATA: " + hatalar.join(" ; ") : ""));
}

function test6SirTaramasi() {
  // Repoya GIRECEK her sey taranir (izlenen + ignore-disi yeni dosyalar) — sadece shop/ degil:
  // anahtar yanlislikla DEVAM.md'ye, bir dokumana ya da teste de dusebilir. Repo PUBLIC.
  // git grep kullanilir (C hizinda; 7k urunluk urunler.json'i node'da okumaya gerek yok).
  const desenler = [
    ["sandbox-[A-Za-z0-9]{10,}", "iyzico sandbox anahtari"],
    ["[0-9]{8,10}:[A-Za-z0-9_-]{35}", "telegram bot token'i"],
    ["(api[_-]?key|secret[_-]?key)[\"' ]*[:=][\"' ]*[A-Za-z0-9+/=]{20,}", "gomulu anahtar"],
    ["BEGIN [A-Z ]*PRIVATE KEY", "ozel anahtar"],
    // Siparis yonetimi paketi (kabul 5): yeni secret adlari repoya DEGER olarak yazilmasin.
    // Test dosyasindaki "test-..." on ekli sahte degerler asagida muaf tutulur.
    ["(YONET_ANAHTAR|RESEND_API_KEY|IC_DERLE_ANAHTAR)[\"' ]*[:=][\"' ]*[A-Za-z0-9+/=-]{10,}",
     "yonetim/e-posta anahtari"],
  ];
  const bulunan = [];
  for (const [desen, ad] of desenler) {
    // -I: ikili dosyalari atla, --untracked: ignore'lanmamis yeni dosyalar da dahil.
    const g = spawnSync("git", ["-C", KOK, "grep", "-nIE", "--untracked", desen],
      { encoding: "utf8" });
    // exit 0 = eslesme VAR (sizinti), 1 = yok (temiz), >1 = git hatasi
    if (g.status === 0) {
      for (const satir of g.stdout.split("\n").filter(Boolean)) {
        // Sablon dosyasindaki "sandbox-XXXX" gibi degersiz ornekler sizinti degil;
        // kabul testinin kendi sahte anahtarlari (test-... on eki) de degil.
        if (/\.dev\.vars\.example/.test(satir) || /sandbox-X+/.test(satir)) { continue; }
        if (/(YONET_ANAHTAR|RESEND_API_KEY|IC_DERLE_ANAHTAR)["' ]*[:=]["' ]*test-/.test(satir)) { continue; }
        // Kardes test dosyalarinin sahte degerleri (yonet-test-..., uydurma-...) de sizinti
        // degil. Muafiyet DAR: yalniz shop/test/ altinda ve yalniz bu iki on ekle; ayni
        // dosyaya gercek bir anahtar yazilirsa on ek tutmaz, satir yine KIRMIZI yanar.
        if (/^shop\/test\//.test(satir) &&
            /(YONET_ANAHTAR|RESEND_API_KEY|IC_DERLE_ANAHTAR)["' ]*[:=]["' ]*(yonet-test-|uydurma-)/.test(satir)) {
          continue;
        }
        bulunan.push(ad + ": " + satir.slice(0, 90));
      }
    } else if (g.status > 1) {
      bulunan.push("git grep hatasi: " + (g.stderr || "").slice(0, 120));
    }
  }
  // .dev.vars git'in gordugu listeye HIC girmemeli (ignore'da olmali)
  const p = spawnSync("git", ["-C", KOK, "ls-files", "--cached", "--others",
    "--exclude-standard"], { encoding: "utf8" });
  const dosyalar = p.stdout.split("\n").filter(Boolean);
  const devVars = dosyalar.filter((d) => /\.dev\.vars$/.test(d));
  // Anahtarlar GERCEKTEN diskte mi? (yoksa test "temiz" der ama aslinda hicbir sey aramamistir)
  const anahtarDosyasi = fs.existsSync(path.join(SHOP, ".dev.vars"));
  const ok = bulunan.length === 0 && devVars.length === 0 && dosyalar.length > 0;
  rapor("6 sir taramasi", ok, ok
    ? "repo geneli " + dosyalar.length + " dosya tarandi (" + desenler.length +
      " desen), sizinti yok; .dev.vars " +
      (anahtarDosyasi ? "diskte VAR ama" : "yok;") + " git'e girmiyor"
    : "SIZINTI: " + bulunan.join(" | ") + " " + devVars.join(";"));
}

function test7Parite() {
  if (PARITESIZ) {
    rapor("7 parite regresyonlari", true, "--paritesiz ile ATLANDI (rapor icin tam kostur)");
    return;
  }
  // Arama koduna dokunulmadi ama D1'e sema eklendi -> canli /ara pariteleri yesil kalmali.
  const s1 = spawnSync("node", [path.join(KOK, "tools", "parite-test.js"), "300"],
    { cwd: KOK, encoding: "utf8" });
  const ok = s1.status === 0;
  const kuyruk = (c) => ((c.stdout || "") + (c.stderr || "")).trim().split("\n").slice(-2).join(" | ");
  rapor("7 parite regresyonlari", ok, "site: " + kuyruk(s1));
}

// ---------------------------------------------------------------- TEST 4 (gercek sandbox)

async function testSandbox() {
  const devVars = path.join(SHOP, ".dev.vars");
  if (!fs.existsSync(devVars)) {
    console.log("\nBLOKE: shop/.dev.vars yok. iyzico sandbox anahtarlarini");
    console.log("  https://sandbox-merchant.iyzipay.com > Ayarlar > API Anahtarlari'ndan alip");
    console.log("  shop/.dev.vars.example sablonuyla shop/.dev.vars'a yaz, sonra tekrar kostur.");
    process.exit(2);
  }
  d1Kur();
  // .dev.vars'i wrangler dev kendisi okur; sadece Telegram'i mock'a alalim ki bildirim izlensin
  await mockBaslat();
  await workerBaslat({ TELEGRAM_API: "http://127.0.0.1:" + MOCK_PORT,
                       TELEGRAM_TOKEN: "0000:test" });
  const c = await baslatIstek([{ id: "test-urun-a", malzeme: "PETG", renk: "Siyah", adet: 1 }]);
  if (c.kod !== 200 || !c.govde.url) {
    console.log("SANDBOX baslat HATASI:", c.kod, JSON.stringify(c.govde));
    process.exit(1);
  }
  console.log("\n== SANDBOX UCTAN UCA ==");
  const bek = beklenenKurus("850 TL", "PETG", "Siyah", 1);
  // 1.105,00 < 2.500 -> kargo 250,00; iyzico sayfasinda gorunecek tahsilat = urun + kargo.
  const bekKargo = SECENEK.kargoKurus ? SECENEK.kargoKurus(bek) : 0;
  console.log("Siparis no:", c.govde.no, "— beklenen tutar: " + kurusMetin(bek) +
    " TL (850 x PETG, secenekler.js) + kargo " + kurusMetin(bekKargo) +
    " TL = tahsilat " + kurusMetin(bek + bekKargo) + " TL");
  console.log("1) Su sayfayi acip iyzico TEST kartiyla ode (docs.iyzico.com/ek-bilgiler/test-kartlari):");
  console.log("   " + c.govde.url);
  console.log("2) Odeme sonrasi iyzico seni bu makinedeki callback'e yonlendirir;");
  console.log("   script D1'de 'odendi' satirini gorunce kaniti basar. Bekliyor (en cok 10 dk)...");
  for (let i = 0; i < 300; i++) {
    await bekle(2000);
    const s = d1Sorgu("SELECT siparis_no, durum, tutar_kurus, kargo_kurus, iyzico_odeme_id " +
      "FROM siparisler WHERE siparis_no = '" + c.govde.no + "'")[0];
    if (s && s.durum === "odendi") {
      // 'odendi' gormek YETMEZ: tahsil edilen tutar sunucu hesabiyla birebir mi, odeme id
      // gercekten geldi mi, bildirim atildi mi — hepsi kanit olmali.
      const m = await mockOku();
      const sorunlar = [];
      if (s.tutar_kurus !== bek) {
        sorunlar.push("D1 tutar " + s.tutar_kurus + " != beklenen " + bek);
      }
      if (s.kargo_kurus !== bekKargo) {
        sorunlar.push("D1 kargo " + s.kargo_kurus + " != beklenen " + bekKargo);
      }
      if (!s.iyzico_odeme_id) { sorunlar.push("iyzico odeme id BOS"); }
      if (m.telegramSayisi !== 1) { sorunlar.push("telegram bildirimi=" + m.telegramSayisi); }
      if (sorunlar.length) {
        console.log("\n❌ Odeme 'odendi' ama KANIT EKSIK: " + sorunlar.join("; "));
        console.log("   D1 satiri: " + JSON.stringify(s));
        workerDurdur();
        process.exit(1);
      }
      console.log("\n✅ SANDBOX KANITI — iyzico odeme id: " + s.iyzico_odeme_id);
      console.log("   D1 satiri: " + JSON.stringify(s) + " (tutar sunucu hesabiyla birebir)");
      console.log("   Telegram bildirimi (mock'a dustu): " + m.telegramSayisi);
      workerDurdur();
      process.exit(0);
    }
    if (s && (s.durum === "basarisiz" || s.durum === "incele")) {
      console.log("\n❌ Odeme '" + s.durum + "' durumunda: " + JSON.stringify(s));
      workerDurdur();
      process.exit(1);
    }
  }
  console.log("\n❌ Zaman asimi: odeme tamamlanmadi.");
  workerDurdur();
  process.exit(1);
}

// ------------------------------------------------- YONETIM ANAHTARI / CEREZ OTURUMU

/**
 * DETERMINISTIK ALT KUME — `node shop/test/kabul.js --yonet-cerez`
 * (AG YOK · WRANGLER YOK · D1 YOK · CANLI UC YOK; ayni girdide daima ayni sonuc.)
 *
 * OLCTUGU SEY: yonetim anahtarinin URL sorgu dizesinden CIKARILDIGI, yerine HttpOnly
 * cerez oturumu + sifre kutusu giris kapisi geldigi. Her iddia ayri rapor satiridir —
 * "SONUC: N gecti" dogrudan IDDIA SAYISIDIR.
 *
 * NASIL: shop/src/yonet.js DOGRUDAN (deploy edilen dosya, kopya DEGIL) import edilir ve
 * export'lanan `yonet()` sahte Request/env ile cagrilir. semalar.js JSON'u import
 * attribute'suz aldigi icin (wrangler/esbuild bunu bundle'da cozer, duz node cozmez)
 * node:module register (v20.6+) ile .json yukleyicisi takilir — KAYNAK DEGISTIRILMEZ.
 *
 * FIKSTUR HIJYENI: anahtar UYDURMA; `.yonet-anahtar` dosyasi OKUNMAZ. Musteri PII'si
 * gerekmez (bu eksende siparis verisi yok).
 */
const YONET_CEREZ_ANAHTARI = "test-yonet-cerez-anahtari-4f7a2b";  // UYDURMA — gercek sir DEGIL
const YONET_TABAN = "https://pruvo3d.com/api/shop/yonet";

/** D1 sahtesi: /liste'nin sorgusu bos sonuc doner (yetki eksenini olcuyoruz, veriyi degil). */
function d1Bos() {
  const stmt = { bind() { return stmt; }, all: async () => ({ results: [] }) };
  return { prepare() { return stmt; } };
}

/** Anahtarin TAMAMI + ayri ayri ucte bir dilimleri (kismi sizinti da kirmizi yansin). */
function anahtarParcalari(anahtar) {
  const boy = Math.max(8, Math.floor(anahtar.length / 3));
  const parcalar = [anahtar];
  for (let i = 0; i + boy <= anahtar.length; i += boy) {
    parcalar.push(anahtar.slice(i, i + boy));
  }
  return parcalar;
}
function sizintiVar(metin, anahtar) {
  return anahtarParcalari(anahtar).filter((p) => String(metin || "").includes(p));
}

async function yonetCerezAkisi() {
  console.log("PRUVO shop — YONET ANAHTAR/CEREZ (deterministik alt kume; ag/wrangler/D1 YOK)\n");
  const A = YONET_CEREZ_ANAHTARI;

  // .json import'u duz node'da cozulsun (kaynak dosyalara DOKUNMADAN).
  //
  // ⚠️ SURUM DERSI — TEK KOD YOLU, SURUM DALI YOK (bkz. shop/test/olcum.mjs ~481: AYNI
  // yonet.js'i AYNI desenle yukler, karar 30 Tem'de olculerek verildi). Burada once
  // `module.registerHooks` (senkron, in-thread) vardi; o API v22.15+ ve **CI runner'i
  // Node 20** (deploy.yml setup-node node-version: "20") -> alt kume CI'da yapisal olarak
  // KOSAMIYORDU (olculdu: node v20.20.2'de 0/1 exit 1, node v22.23.2'de 63/0). Dogru cozum
  // runner'i yukseltmek DEGIL, kayitli mimari karara uymak: `module.register` (async/
  // off-thread loader hook) Node **v20.6+**'ta VAR ve ayni attribute enjeksiyonunu yapar.
  // olcum.mjs ayri bir yukleyici DOSYASI kullanmiyor (hook'u data: URL olarak gomuyor) ->
  // burada da AYNI desen gomulu; paylasilacak bir yardimci dosya YOK.
  //
  // FAIL-CLOSED: hook API'si yoksa SUSMAYIZ — C0 KIRMIZI yanar ve process rc=1 doner.
  // "Yuklenemedi" hicbir kosulda "atlandi/yesil" SAYILMAZ.
  const nodeModule = require("node:module");
  if (typeof nodeModule.register !== "function") {
    rapor("C0 modul yukleyici", false,
      "node:module.register YOK (Node >= 20.6 gerekir) — node " + process.version +
      " — bu alt kume kosamaz");
    console.log("\nSONUC: " + gecen + " gecti, " + kalan + " kaldi");
    process.exit(1);
  }
  const JSON_IMPORT_HOOK =
    "export async function resolve(s, c, n) {" +
    "  const r = await n(s, c);" +
    "  return r.url.endsWith('.json')" +
    "    ? { ...r, format: 'json', importAttributes: { type: 'json' } }" +
    "    : r;" +
    "}";
  let YM = null;
  try {
    nodeModule.register("data:text/javascript," + encodeURIComponent(JSON_IMPORT_HOOK));
    YM = await import("file://" + path.join(SHOP, "src", "yonet.js"));
  } catch (e) {
    rapor("C0 modul yukleyici", false,
      "yonet.js import: " + ((e && e.message) || e) + " — node " + process.version);
    console.log("\nSONUC: " + gecen + " gecti, " + kalan + " kaldi");
    process.exit(1);
  }
  rapor("C0 modul yukleyici", typeof YM.yonet === "function",
    "shop/src/yonet.js import edildi; export: " + Object.keys(YM).join(","));

  /**
   * yonet()'i cagirir. basliklar: {baslik, cerez}; `sorgu` URL'e eklenir; `anahtarsizEnv`
   * YONET_ANAHTAR'siz env kurar (ozellik kapali kolu).
   */
  async function cagir(secenek) {
    const s = secenek || {};
    const tamUrl = s.urlUstuneYaz ||
      (YONET_TABAN + (s.altYol && s.altYol !== "/" ? s.altYol : "") + (s.sorgu || ""));
    // `urlNesnesi`: yonlendiriciye HAM bir url nesnesi verilir (gercek URL ayristiricisinin
    // percent-encode ettigi karakterleri de sinamak icin — girisEkrani her pathname'e karsi
    // saglam olmali, bugun rota tam-esitlik dayatiyor olsa bile).
    const u = s.urlNesnesi || new URL(tamUrl);
    const basliklar = {};
    if (s.baslik !== undefined) { basliklar["X-Yonet-Anahtar"] = s.baslik; }
    if (s.cerez !== undefined) { basliklar["Cookie"] = s.cerez; }
    if (s.icerikTur !== undefined) { basliklar["Content-Type"] = s.icerikTur; }
    const istek = new Request(s.urlUstuneYaz || tamUrl, {
      method: s.yontem || "GET", headers: basliklar,
      body: s.govde === undefined ? undefined : s.govde,
    });
    const env = { KATALOG: d1Bos(), SITE_URL: "https://pruvo3d.com" };
    if (!s.anahtarsizEnv) { env.YONET_ANAHTAR = A; }
    const cevap = await YM.yonet(istek, env, u, { waitUntil() {} }, s.altYol || "/", null);
    const basliklarDizi = [];
    cevap.headers.forEach((v, k) => { basliklarDizi.push(k + ": " + v); });
    return { kod: cevap.status, metin: await cevap.text(),
             cerezKur: cevap.headers.get("Set-Cookie") || "",
             yer: cevap.headers.get("Location") || "",
             basMetin: basliklarDizi.join("\n") };
  }
  // KAPI SONDASI = /liste (tam olarak tools/yazdir.py'nin cagirdigi uc). Yetkili -> 200
  // {siparisler:[]}, yetkisiz -> 404. Panel yolu ("/") artik giris formu dondurdugu icin
  // 404 eksenleri BU ucta olculur.
  const liste = (secenek) => cagir(Object.assign({ altYol: "/liste" }, secenek));
  const yetkili = (c) => c.kod === 200 && /"siparisler"/.test(c.metin);

  // ---- 1. SORGU PARAMETRESI KAPANDI (isin BAS SEBEBI; ONCE 200 idi) ----
  const c1 = await liste({ sorgu: "?anahtar=" + encodeURIComponent(A) });
  rapor("C1 yalniz ?anahtar=<dogru> -> 404 (sorgu parametresi yolu KAPALI)",
    c1.kod === 404, "kod=" + c1.kod + " govde=" + c1.metin.slice(0, 60));

  // ---- 2. BASLIK YOLU (tools/yazdir.py regresyonu) ----
  const c2 = await liste({ baslik: A });
  rapor("C2 X-Yonet-Anahtar: <dogru> -> 200 (yazdir.py regresyonu)",
    yetkili(c2), "kod=" + c2.kod + " govde=" + c2.metin.slice(0, 60));

  // ---- 3. CEREZ YOLU ----
  const c3 = await liste({ cerez: "pruvo_yonet=" + A });
  rapor("C3 Cookie: pruvo_yonet=<dogru> -> 200",
    yetkili(c3), "kod=" + c3.kod + " govde=" + c3.metin.slice(0, 60));

  // ---- 4. YANLIS / BOS / TANIMSIZ CEREZ ----
  const c4a = await liste({ cerez: "pruvo_yonet=yanlis-deger-tamamen" });
  rapor("C4a yanlis cerez degeri -> 404", c4a.kod === 404, "kod=" + c4a.kod);
  const c4b = await liste({ cerez: "pruvo_yonet=" });
  rapor("C4b bos cerez degeri -> 404", c4b.kod === 404, "kod=" + c4b.kod);
  const c4c = await liste({});
  rapor("C4c Cookie basligi HIC yok -> 404", c4c.kod === 404, "kod=" + c4c.kod);

  // ---- 5. CEREZ ADI YAKIN-ISKA ----
  const c5a = await liste({ cerez: "pruvo_yonet_x=" + A });
  rapor("C5a pruvo_yonet_x=<dogru> -> 404 (ad tam esitlenir)", c5a.kod === 404, "kod=" + c5a.kod);
  const c5b = await liste({ cerez: "pruvo-yonet=" + A });
  rapor("C5b pruvo-yonet=<dogru> -> 404 (ad tam esitlenir)", c5b.kod === 404, "kod=" + c5b.kod);

  // ---- 6. OZELLIK KAPALI (secret yok) ----
  // 🔴 IKI CAGRI = IKI EKSEN, IKISI DE OLCULUYOR (2 Agu, olculdu). Bu iki iddia hem TASIYICI
  // (cerez / baslik) hem de CAGRI ORDINALI bakimindan ayrilir; "tasiyici farki, gerisi kopya"
  // deyip birini SILME — silinen sey yuklem degil CAGRI SAYISIDIR ve ozellik-kapali /liste
  // kolunun "ilk cagri temiz, ikinci cagri sizdiriyor" sinifi nobetsiz kalir (modul duzeyi
  // durum istekler ARASI yasar; bkz. `girisSayac`).
  // Onceden bu iki iddianin ordinal ekseni icin nobetcide HICBIR kayit yoktu: C6a/C6b yalniz
  // GENIS bir mutantin (M13 — ust kapi TUM ozellik-kapali GET'lerde 200) yan kirmizisi olarak
  // goruluyordu, yani TEK BASLARINA ne tuttuklari OLCULMEMISTI. Arandi ve BULUNDU
  // (tools/yonet-cerez-mutasyon.py):
  //   C6a -> M24: ozellik-kapali /liste YALNIZ ILK cagride siparis listesini servis eder,
  //   C6b -> M25: ayni sizinti YALNIZ IKINCI+ cagride olur.
  // Her ikisi de alt kumede TEK kirmizi yakiyor (iddia sayisi 70/70 — cokme degil, olcum).
  const c6a = await liste({ anahtarsizEnv: true, cerez: "pruvo_yonet=" + A });
  rapor("C6a env.YONET_ANAHTAR yok + dogru cerez -> 404", c6a.kod === 404, "kod=" + c6a.kod);
  const c6b = await liste({ anahtarsizEnv: true, baslik: A });
  rapor("C6b env.YONET_ANAHTAR yok + dogru baslik -> 404", c6b.kod === 404, "kod=" + c6b.kod);

  // ---- 7. AYRISTIRMA: baska cerezler arasinda / baska cerezin DEGERI icinde ----
  const c7a = await liste({ cerez: "a=1; pruvo_yonet=" + A + "; b=2" });
  rapor("C7a diger cerezlerin arasinda pruvo_yonet -> 200", yetkili(c7a), "kod=" + c7a.kod);
  const c7b = await liste({ cerez: "baska=pruvo_yonet=" + A });
  rapor("C7b anahtar BASKA cerezin degerinin icinde -> 404 (naive includes kirmizi yanar)",
    c7b.kod === 404, "kod=" + c7b.kod);

  // ---- 8. PANEL HTML SIZINTISI ----
  const panel = await cagir({ altYol: "/", baslik: A });
  const panelHtml = panel.metin;
  rapor("C8-0 yetkili GET /yonet -> 200 panel",
    panel.kod === 200 && /Sipariş Yönetimi/.test(panelHtml), "kod=" + panel.kod);
  rapor("C8a panel HTML'inde `location.search` YOK",
    !/location\.search/i.test(panelHtml), "gecti mi: " + /location\.search/i.test(panelHtml));
  rapor("C8b panel HTML'inde `anahtar=` dizesi YOK",
    !/anahtar=/i.test(panelHtml),
    "eslesme: " + JSON.stringify((panelHtml.match(/.{0,40}anahtar=.{0,20}/i) || [""])[0]));
  rapor("C8c panel HTML'inde anahtarin kendisi/parcasi YOK",
    sizintiVar(panelHtml, A).length === 0, "sizan: " + JSON.stringify(sizintiVar(panelHtml, A)));

  // ---- 9. 404 YANITI ANAHTAR SIZDIRMIYOR ----
  rapor("C9a 404 govdesinde anahtarin hicbir parcasi YOK",
    sizintiVar(c1.metin, A).length === 0, "sizan: " + JSON.stringify(sizintiVar(c1.metin, A)));
  rapor("C9b 404 basliklarinda anahtarin hicbir parcasi YOK",
    sizintiVar(c1.basMetin, A).length === 0, "basliklar=" + JSON.stringify(c1.basMetin));

  // ---- 10. Set-Cookie BAYRAKLARI (ucu AYRI AYRI; birlesik dize aramasi YOK) ----
  const kur = typeof YM.yonetCereziKur === "function" ? YM.yonetCereziKur(A) : "";
  rapor("C10-0 yonetCereziKur() disa aktarilmis + dize uretiyor",
    typeof YM.yonetCereziKur === "function" && kur.startsWith("pruvo_yonet="), "kur=" + kur);
  rapor("C10a Set-Cookie `HttpOnly` iceriyor", /(^|;\s*)HttpOnly(\s*;|$)/.test(kur), "kur=" + kur);
  rapor("C10b Set-Cookie `Secure` iceriyor", /(^|;\s*)Secure(\s*;|$)/.test(kur), "kur=" + kur);
  rapor("C10c Set-Cookie `SameSite=Strict` iceriyor",
    /(^|;\s*)SameSite=Strict(\s*;|$)/.test(kur), "kur=" + kur);
  rapor("C10d Set-Cookie `Path=/` + `Max-Age=43200` (12 saat)",
    /(^|;\s*)Path=\/(\s*;|$)/.test(kur) && /(^|;\s*)Max-Age=43200(\s*;|$)/.test(kur), "kur=" + kur);
  const okuIstek = new Request(YONET_TABAN, { headers: { Cookie: kur.split(";")[0] } });
  rapor("C10e yonetCereziOku(yonetCereziKur(x)) yuvarlak gidis = x",
    typeof YM.yonetCereziOku === "function" && YM.yonetCereziOku(okuIstek) === A,
    "okunan=" + (typeof YM.yonetCereziOku === "function" ?
      JSON.stringify(YM.yonetCereziOku(okuIstek)) : "fonksiyon YOK"));
  const sil = typeof YM.yonetCereziSil === "function" ? YM.yonetCereziSil() : "";
  rapor("C10f yonetCereziSil() ayni bayraklar + Max-Age=0",
    /(^|;\s*)HttpOnly(\s*;|$)/.test(sil) && /(^|;\s*)Secure(\s*;|$)/.test(sil) &&
    /(^|;\s*)SameSite=Strict(\s*;|$)/.test(sil) && /(^|;\s*)Max-Age=0(\s*;|$)/.test(sil),
    "sil=" + sil);

  // ---- 11. GIRIS EKRANI (cerezsiz GET /yonet) ----
  const form = await cagir({ altYol: "/" });
  rapor("C11a cerezsiz GET /yonet -> 200 + sifre alani olan form",
    form.kod === 200 && /<input[^>]*type="password"/i.test(form.metin) &&
    /<form/i.test(form.metin), "kod=" + form.kod + " govde=" + form.metin.slice(0, 80));
  rapor("C11b form govdesinde `anahtar=` ve `location.search` YOK",
    !/anahtar=/i.test(form.metin) && !/location\.search/i.test(form.metin),
    "govde uzunluk=" + form.metin.length);
  rapor("C11c form govdesinde siparis verisi/PII/panel govdesi YOK",
    !/siparis_no|musteri|kalemler|durum_gecmisi|Sipariş Yönetimi|yazdir_komut/i.test(form.metin),
    "eslesme=" + JSON.stringify((form.metin.match(
      /siparis_no|musteri|kalemler|durum_gecmisi|Sipariş Yönetimi|yazdir_komut/i) || [""])[0]));
  rapor("C11d form `method=\"post\"` (GET DEGIL — GET sorgu dizesine yazardi)",
    /<form[^>]*method="post"/i.test(form.metin) && !/<form[^>]*method="get"/i.test(form.metin),
    "form etiketi=" + JSON.stringify((form.metin.match(/<form[^>]*>/i) || [""])[0]));

  // ---- 12. DOGRU ANAHTARLA POST -> cerez + 302 ----
  const govdeYap = (deger) => "sifre=" + encodeURIComponent(deger);
  const p12 = await cagir({ altYol: "/", yontem: "POST",
    icerikTur: "application/x-www-form-urlencoded", govde: govdeYap(A) });
  rapor("C12a dogru anahtarla POST -> 302", p12.kod === 302, "kod=" + p12.kod);
  rapor("C12b Location sorgu dizesi/anahtar TASIMIYOR",
    p12.yer === "/api/shop/yonet" && !p12.yer.includes("?") &&
    sizintiVar(p12.yer, A).length === 0, "Location=" + JSON.stringify(p12.yer));
  rapor("C12c POST yaniti Set-Cookie veriyor + `HttpOnly`",
    /(^|;\s*)HttpOnly(\s*;|$)/.test(p12.cerezKur), "Set-Cookie=" + p12.cerezKur);
  rapor("C12d POST Set-Cookie `Secure`",
    /(^|;\s*)Secure(\s*;|$)/.test(p12.cerezKur), "Set-Cookie=" + p12.cerezKur);
  rapor("C12e POST Set-Cookie `SameSite=Strict`",
    /(^|;\s*)SameSite=Strict(\s*;|$)/.test(p12.cerezKur), "Set-Cookie=" + p12.cerezKur);
  // UCTAN UCA: POST'un verdigi cerez -> panel -> panelin kurdugu indirme baglantisi.
  const cerezCifti = String(p12.cerezKur).split(";")[0];
  const u12 = await cagir({ altYol: "/", cerez: cerezCifti });
  const l12 = await liste({ cerez: cerezCifti });
  rapor("C12f UCTAN UCA: POST cerezi -> GET /yonet panel 200 + /liste 200",
    u12.kod === 200 && /Sipariş Yönetimi/.test(u12.metin) && yetkili(l12),
    "panel=" + u12.kod + " liste=" + l12.kod + " cerez=" + cerezCifti.slice(0, 14) + "…");

  // ---- 13. YANLIS ANAHTARLA POST — AYIRT EDILEMEZ ----
  const p13 = await cagir({ altYol: "/", yontem: "POST",
    icerikTur: "application/x-www-form-urlencoded", govde: govdeYap("tamamen-yanlis-deger") });
  rapor("C13a yanlis anahtarla POST -> Set-Cookie YOK",
    p13.cerezKur === "", "Set-Cookie=" + JSON.stringify(p13.cerezKur));
  rapor("C13b yanlis-POST govdesi cerezsiz-GET govdesiyle BIREBIR ayni (ayirt edici metin YOK)",
    p13.metin === form.metin, "esit mi=" + (p13.metin === form.metin) +
    " uzunluklar=" + p13.metin.length + "/" + form.metin.length);
  rapor("C13c yanlis-POST durum kodu cerezsiz-GET ile ayni",
    p13.kod === form.kod, "kodlar=" + p13.kod + "/" + form.kod);
  rapor("C13d yanlis-POST govdesinde anahtarin hicbir parcasi YOK",
    sizintiVar(p13.metin, A).length === 0, "sizan=" + JSON.stringify(sizintiVar(p13.metin, A)));
  // ⚠️ ORAKUL BOSLUGU KAPATILDI: govde+kod+Set-Cookie kiyaslamak YETMIYOR. Basarisiz girise
  // AYIRT EDICI BIR BASLIK eklemek eski testten YESIL geciyordu. TUM yanit basliklari
  // (Set-Cookie dahil, sirali) birebir kiyaslanir.
  rapor("C13e yanlis-POST'un TUM yanit BASLIKLARI cerezsiz-GET ile birebir ayni",
    p13.basMetin === form.basMetin,
    "POST=" + JSON.stringify(p13.basMetin) + " GET=" + JSON.stringify(form.basMetin));

  // ---- 14. BOS GOVDE (fail-closed) ----
  const p14 = await cagir({ altYol: "/", yontem: "POST" });
  rapor("C14a bos govdeyle POST -> Set-Cookie YOK (fail-closed)",
    p14.cerezKur === "", "Set-Cookie=" + JSON.stringify(p14.cerezKur));
  rapor("C14b bos govde yaniti = cerezsiz-GET yaniti (kod + govde)",
    p14.kod === form.kod && p14.metin === form.metin, "kod=" + p14.kod);
  rapor("C14c bos govde yanitinin TUM BASLIKLARI cerezsiz-GET ile birebir ayni",
    p14.basMetin === form.basMetin, "POST=" + JSON.stringify(p14.basMetin));

  // ---- 15. OZELLIK KAPALI (secret yok): GIRIS POST'u da 404 ----
  // ESKI C15 UC EKSENI TEK IDDIADA VE'liyordu (POST 404 + GET 404 + GET govdesinde form
  // yok) — kirmizi yandiginda HANGI eksenin dustugunu SOYLEMEZDI. Eksenlere ayrildi ve her
  // eksen icin "YALNIZ onu kirmizi yakan" mutant ARANDI (tools/yonet-cerez-mutasyon.py):
  //   C15a  POST 404 -> AYIRT EDICI MUTANT BULUNDU (M11: ozellik-kapali kolu "birlestirilip"
  //                     secret yok + POST'ta giris EKRANI dondurulur, GET hala 404). O
  //                     mutantta alt kumede YALNIZ bu iddia kirmizi yanar -> KENDI iddiasi.
  //                     ⚠️ Ust/alt kapiyi TEK BASINA bozan mutantlar bu ekseni dusurmez
  //                     (olculdu: ust kapi silinince POST girisYap'in kendi kapisina duser,
  //                     ic kapi silinince ust kapi yakalar) — M11 kapilari SILMEZ, ozellik-
  //                     kapali KOLU yeniden yazar; kacis yolu buydu.
  //   C15b  GET 404  -> KENDI iddiasi. 🔴 C22b ile "ayni yuklem" DEGILDIR: C15b ozellik-kapali
  //   C15c  form yok    panel kokunun ILK GET'ini, C22b/C22c DAHA SONRAKI bir GET'ini olcer.
  //                     Bu tur bir bolme sirasinda bu sonda "C22b ile ozdes" sanilip SILINDI
  //                     ve OLCULDU ki kapsam kaybiydi: modul duzeyi durum istekler ARASI yasar
  //                     (bu dosyada `girisSayac` zaten oyle), dolayisiyla "ilk cagri temiz,
  //                     IKINCI cagri sizdiriyor" sinifi bir mutant tek sondayla YAKALANMAZ.
  //                     Nobetcide M16 tam olarak bu sinifi tasiyor: sonda silinmisken alt kume
  //                     YESIL kaliyordu, geri konunca C22b+C22c kirmizi yaniyor.
  //                     ⚠️ Bu iki iddiayi (veya asagidaki cagriyi) "C22 zaten olcuyor" diye
  //                     SILME — silinince olculen sey CAGRI SAYISI'dir, yuklem degil.
  // C15a'ya "form yok" ekseni EKLENMEDI: POST kolunun 404'u da yon404'ten gelir; onu bozan
  // mutant ya TEK KAYNAGI bozar (C22e + C22c birlikte duser, olculdu M12) ya da ust kapinin
  // kendi 404'unu bozar (C22c duser, olculdu M14). Iki halde de ayirt edici olmazdi.
  const p15 = await cagir({ altYol: "/", yontem: "POST", anahtarsizEnv: true,
    icerikTur: "application/x-www-form-urlencoded", govde: govdeYap(A) });
  rapor("C15a env.YONET_ANAHTAR yok + POST / (DOGRU sifreyle) -> 404 (giris kolu BILE yok)",
    p15.kod === 404, "POST=" + p15.kod + " govde=" + p15.metin.slice(0, 60));
  const g15 = await cagir({ altYol: "/", anahtarsizEnv: true });
  rapor("C15b ozellik-kapali panel kokunun ILK GET'i -> 404",
    g15.kod === 404, "kod=" + g15.kod);
  rapor("C15c ozellik-kapali ILK GET'in govdesinde <form> YOK",
    !/<form/i.test(g15.metin),
    "form var mi=" + /<form/i.test(g15.metin) + " govde=" + g15.metin.slice(0, 60));

  // ---- 16. GET SORGU DIZESI HALA YETKILENDIRMIYOR (BAS SEBEP) ----
  const g16 = await cagir({ altYol: "/", sorgu: "?anahtar=" + encodeURIComponent(A) });
  rapor("C16a GET /yonet?anahtar=<dogru> -> panel DEGIL, giris formu (sorgu yetkilendirmez)",
    g16.kod === 200 && /<input[^>]*type="password"/i.test(g16.metin) &&
    !/Sipariş Yönetimi/.test(g16.metin), "kod=" + g16.kod + " panel mi=" +
    /Sipariş Yönetimi/.test(g16.metin));
  rapor("C16b GET /yonet/liste?anahtar=<dogru> -> 404 (POST yolu bu kapiyi geri ACMADI)",
    c1.kod === 404, "kod=" + c1.kod);

  // ---- 17. tools/yazdir.py REGRESYONU (kaynak nobetcisi — dosyaya DOKUNULMADI) ----
  const yazdirKaynak = fs.readFileSync(path.join(KOK, "tools", "yazdir.py"), "utf8");
  rapor("C17a tools/yazdir.py anahtari X-Yonet-Anahtar BASLIGINDA yolluyor",
    /"X-Yonet-Anahtar":\s*anahtar/.test(yazdirKaynak),
    "eslesme=" + JSON.stringify(
      (yazdirKaynak.match(/"X-Yonet-Anahtar":\s*anahtar.{0,26}/) || [""])[0]));
  rapor("C17b tools/yazdir.py anahtari URL sorgu dizesine GOMMUYOR",
    !/["'?&]anahtar=/.test(yazdirKaynak),
    "eslesme=" + JSON.stringify((yazdirKaynak.match(/.{0,30}["'?&]anahtar=.{0,20}/) || [""])[0]));

  // ---- 20. GIRIS EKRANI ENJEKSIYONU ($ ikame desenleri) ----
  // `String.replace`'in IKAME DIZESI `$&` `$\`` `$'` `$$` desenlerini YORUMLAR. `$\``
  // eslesmeden onceki tum HTML'i action niteligine kopyalar; backtick [&<>"'] suzgecinden
  // GECER. Beklenen: govde, yolun HARFI HARFINE basilmis halinden BAsKA hicbir sey
  // icermesin — yani uzunluk = temel govde - "__EYLEM__" + suzulmus yol.
  const TEMEL_YOL = "/api/shop/yonet";          // form (cerezsiz GET) bu yolla uretildi
  const TEMEL = form.metin.length;
  const suz = (y) => y.replace(/[&<>"']/g, "");
  for (const kotu of ["$`", "$&", "$'", "$$"]) {
    const hamYol = TEMEL_YOL + kotu + "x";
    // FIKSTUR GERCEK CIKTININ SEKLINI TAKLIT ETSIN: sahte url nesnesi de `searchParams`
    // tasir — yoksa sorgu parametresini geri ekleyen bir mutant testi COKERTIR, ve cokme
    // "kirmizi" ile karisir (olculdu: M1 ilk turda SONUC satirini hic basmadi).
    const c20 = await cagir({ altYol: "/",
      urlNesnesi: { pathname: hamYol, searchParams: new URLSearchParams("") } });
    const beklenenBoy = TEMEL - TEMEL_YOL.length + suz(hamYol).length;
    const formEtiketi = (c20.metin.match(/<form[^>]*>/i) || [""])[0];
    rapor("C20 yol '" + kotu + "' -> enjeksiyon YOK (govde boyu sabit, action harfi harfine)",
      c20.metin.length === beklenenBoy &&
      formEtiketi === '<form method="post" action="' + suz(hamYol) + '">',
      "boy=" + c20.metin.length + " (beklenen " + beklenenBoy + ") form=" +
      JSON.stringify(formEtiketi.slice(0, 90)));
  }

  // ---- 21. sabitEsit FAIL-CLOSED PRIMITIFI ----
  // Eski hali `String(a||"")` ile bos/tanimsiz girdide TRUE donerdi: `env.YONET_ANAHTAR`
  // tanimsizken bos sifre = yetki. Korumayi cagri sirasina birakmayiz.
  const SE = YM.sabitEsit;
  rapor("C21-0 sabitEsit disa aktarilmis", typeof SE === "function", "tip=" + typeof SE);
  rapor("C21a sabitEsit('', '') === false", SE("", "") === false, "sonuc=" + SE("", ""));
  rapor("C21b sabitEsit('', undefined) === false",
    SE("", undefined) === false, "sonuc=" + SE("", undefined));
  rapor("C21c sabitEsit(undefined, undefined) === false",
    SE(undefined, undefined) === false, "sonuc=" + SE(undefined, undefined));
  rapor("C21d KONTROL: sabitEsit('abc','abc') === true (sertlestirme dogruyu bozmadi)",
    SE("abc", "abc") === true && SE("abc", "abd") === false, "esit=" + SE("abc", "abc"));

  // C21e — TUR SAYISI IKINCI ARGUMANDAN (SIRDAN) BAGIMSIZ.
  // Eski hal uzunluk esitsizliginde ERKEN DONUYORDU: ayni verilen deger icin calisan tur
  // sayisi, sirrin uzunluguna gore 8 ya da 0 oluyordu — yani anahtarsiz cagiran, gozlemi
  // sirrin uzunluguna baglayabiliyordu. Sonda DUVAR SAATI OLCMEZ (CI'da gurultulu, bu alt
  // kume main'de BLOKLAYICI): sabitEsit'in KENDI tur sayacini okur, yani mutant "erken
  // donus"u geri getirdiginde sayac 0'a duser ve bu iddia KIRMIZI yanar.
  // AYIRT EDICI MUTANT: tools/yonet-cerez-mutasyon.py M27 — TEK kirmizi.
  // ⚠️ Yuklem TEK EKSENLI: burada dogruluk (true/false) KIYASLANMAZ, onu C21a-C21d olcer.
  const turOlc = (verilen, sir) => {
    const once = YM.SABIT_ESIT_OLCUM.tur;
    SE(verilen, sir);
    return YM.SABIT_ESIT_OLCUM.tur - once;
  };
  const turKisa = turOlc("12345678", "s".repeat(8));     // uzunluk ESIT (icerik farkli)
  const turOrta = turOlc("12345678", "s".repeat(40));    // uzunluk FARKLI
  const turUzun = turOlc("12345678", "s".repeat(200));   // uzunluk COK FARKLI
  rapor("C21e sabitEsit TUR SAYISI ikinci argumanin uzunlugundan BAGIMSIZ (> 0 ve esit)",
    turKisa > 0 && turKisa === turOrta && turOrta === turUzun,
    "turlar=" + JSON.stringify([turKisa, turOrta, turUzun]));

  // ---- 22. IKI SECRET KAPISI — HER BIRI AYRI AYRI (VEYA DEGIL, VE) ----
  // ESKI C22 ("secret yok + BOS sifre POST -> 404") istegi yonet() uzerinden gecirirdi,
  // yani IKI kapi da yoldaydi ve iddia ikisinin VEYA'sini olcuyordu: HER BIRI tek basina
  // silindiginde alt kume YESIL kaliyordu (olculdu), yalniz IKISI BIRDEN silininca kirmizi.
  // Zarar: iki ayri "yesil" commit birlikte anahtarsiz cerez kurulumuna kapi acabilirdi.
  // Simdi iki kapi AYRI eksende, birbirini maskeleyemeyecek sekilde olculur.
  const GY = YM.girisYap;
  rapor("C22-0 girisYap disa aktarilmis (kendi kapisi IZOLE olculebilsin diye)",
    typeof GY === "function", "tip=" + typeof GY);

  // C22a/C22d/C22e — girisYap'IN KENDI KAPISI, IZOLE: yonet() BYPASS edilir, girisYap
  // DOGRUDAN cagrilir; ust kapi yolda olmadigi icin onu maskeleyemez.
  // Bu kapinin UC EKSENI var ve UCU DE TEK BASINA dusebiliyor (olculdu) -> uc ayri iddia:
  //   C22a = KOD ekseni   -> ayirt edici mutant M17 (kapi 404 yerine formsuz/cerezsiz 200).
  //   C22d = CEREZ ekseni -> ayirt edici mutant M18 (kapi 404 + formsuz govde doner AMA
  //                          Set-Cookie basar). Bir tur once bu eksen icin "ayirt edici
  //                          mutant ARANMADI, bilinmiyor" diye kayit dusulmustu — arandi,
  //                          BULUNDU: anahtarsiz oturum cerezi kurulumu tam da bu kapinin
  //                          engelledigi zarardir, ve TEK BASINA olculmeden duruyordu.
  //   C22e = GOVDE ekseni -> ayirt edici mutant M19 (kapi kendi 404'unu HTML+<form> olarak
  //                          uretir; yon404 TEK KAYNAGINA dokunulmaz, ust kapi saglam).
  // ⚠️ Uclu VE'ye geri DONDURME: M17/M18/M19'un her biri tek basina yalniz KENDI iddiasini
  // kirmizi yakiyor; birlestirilirse hangi eksenin dustugu iddia ADINDAN okunmaz olur.
  const env22 = { KATALOG: d1Bos(), SITE_URL: "https://pruvo3d.com" };  // YONET_ANAHTAR YOK
  const istek22 = new Request(YONET_TABAN, { method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: "sifre=" });
  // Cagriyi KORU: fonksiyon export edilmemisse cagri COKER ve cokme "kirmizi" ile
  // karisirdi (C22-0 zaten kirmizi yanar).
  const y22a = typeof GY === "function" ?
    await GY(istek22, new URL(YONET_TABAN), env22) : null;
  const y22aKod = y22a === null ? -1 : y22a.status;
  const y22aCerez = y22a === null ? "?" : (y22a.headers.get("Set-Cookie") || "");
  const y22aMetin = y22a === null ? "" : await y22a.text();
  const y22aDetay = y22a === null ? "girisYap cagrilamadi (export YOK)" : "";
  rapor("C22a girisYap KENDI kapisi KOD ekseni (IZOLE, yonet() bypass): secret yok + " +
    "bos sifre -> 404",
    y22aKod === 404, y22aDetay || ("kod=" + y22aKod));
  rapor("C22d girisYap KENDI kapisi CEREZ ekseni (IZOLE): ayni cagride Set-Cookie YOK",
    y22aCerez === "", y22aDetay || ("cerez=" + JSON.stringify(y22aCerez)));
  rapor("C22e girisYap KENDI kapisi GOVDE ekseni (IZOLE): ayni cagride <form> YOK",
    !/<form/i.test(y22aMetin),
    y22aDetay || ("form var mi=" + /<form/i.test(y22aMetin) +
      " govde=" + y22aMetin.slice(0, 60)));

  // C22b — yonet()'in UST KAPISI, IZOLE. POST "/" AYIRT EDICI DEGIL: ust kapi silinse
  // bile istek girisYap'a duser ve orada 404 olur (alt kapi ustunu maskeler). Ayirt edici
  // eksen secret YOK + GET "/" (panel koku): bugun ust kapi 404 doner; ust kapi silinirse
  // anahtarGecerli false doner ve girisEkrani(url) 200 form doner.
  // Bu kolun IKI EKSENI var ve HER BIRI TEK BASINA dusebiliyor (olculdu) — bu yuzden AYRI
  // AYRI olculurler: kirmizi yanan IDDIA ADI hangi eksenin dustugunu SOYLESIN diye.
  //   C22b = KOD ekseni   -> ayirt edici mutant M15: ust kapi YALNIZ `GET /`te formsuz 200
  //                          doner. Govde ekseni saglam (form yok), /liste kolu saglam
  //                          (C6a/C6b yesil), POST kolu saglam (C15a yesil) -> TEK kirmizi.
  //   C22c = GOVDE ekseni -> ayirt edici mutant M14: ust kapinin KENDI 404'u HTML+<form>
  //                          olur, KOD 404 KALIR ve yon404 TEK KAYNAGINA dokunulmaz (ona
  //                          dokunmak C22e'yi de dusururdu — bkz. M12) -> TEK kirmizi.
  // 🔴 15. BLOKLA BAG — CAGRI SIRASI OLCUMUN PARCASIDIR: asagidaki cagri, ozellik-kapali
  // panel kokune yapilan IKINCI GET'tir (ilki C15b/C15c'nin sondasi). C15b/C15c ile bu ikisi
  // "ayni yuklem, gereksiz kopya" DEGILDIR: modul duzeyi durum istekler ARASI yasadigi icin
  // (bkz. `girisSayac`) ILK cagri temiz gorunup IKINCI cagri sizdirabilir. Olculdu — 15.
  // bloktaki sonda silinince M16 (ikinci+ cagrida sizdiran mutant) alt kumeyi YESIL geciyordu.
  // Bu iki iddiayi da, 15. bloktaki sondayi da SILME; silinen sey yuklem degil CAGRI SAYISIDIR.
  const g22b = await cagir({ altYol: "/", anahtarsizEnv: true });
  rapor("C22b yonet() UST kapisi KOD ekseni (IZOLE): secret yok + GET / -> 404",
    g22b.kod === 404, "kod=" + g22b.kod);
  rapor("C22c yonet() UST kapisi GOVDE ekseni (IZOLE): ayni yanitin govdesinde <form> YOK",
    !/<form/i.test(g22b.metin),
    "form var mi=" + /<form/i.test(g22b.metin) + " govde=" + g22b.metin.slice(0, 60));

  // ---- 19. GOVDE UST SINIRI (request.formData() sinirsiz ayristirirdi) ----
  const kocaman = "sifre=" + "A".repeat(4096);
  const p19a = await cagir({ altYol: "/", yontem: "POST",
    icerikTur: "application/x-www-form-urlencoded", govde: kocaman });
  rapor("C19a sinir ustu govde -> 302 YOK + Set-Cookie YOK (fail-closed)",
    p19a.kod !== 302 && p19a.cerezKur === "", "kod=" + p19a.kod);
  const p19b = await cagir({ altYol: "/", yontem: "POST",
    icerikTur: "application/x-www-form-urlencoded",
    govde: "dolgu=" + "B".repeat(2048) + "&sifre=" + encodeURIComponent(A) });
  rapor("C19b sinir ustu govdedeki DOGRU sifre bile kabul edilmez",
    p19b.kod !== 302 && p19b.cerezKur === "", "kod=" + p19b.kod);

  // ---- 23. KABA KUVVET YAVASLATICISI (GIRIS_GECIKME_MS) — ALT SINIR, UST SINIR YOK ----
  // 🔴 NEDEN VAR: 2 Agu'a kadar bu koruma NOBETSIZDI. Bagimsiz curutucu OLCTU: yonet.js'te
  // `GIRIS_GECIKME_MS` 250 -> 0 yapilinca (yavaslatici TAMAMEN kalkar) alt kumede HICBIR
  // iddia kirmizi yanmiyordu — SURVIVOR (olculdu: cikis 0, kirmizi 0, iddia 70/70). Anahtar
  // TEK ve PAYLASILAN bir sir; hiz siniri isolate basina tutulur ve MUTLAK bir tavan DEGIL
  // (bkz. yonet.js ~610) — sabit gecikme, kaba kuvvetin HIZINI dusuren AYRI bir katmandir.
  //
  // 🔴 DUVAR SAATI DEGIL, ISTENEN GECIKME OLCULUR. `bekle(ms)` -> `setTimeout(coz, ms)`;
  // sonda `globalThis.setTimeout`'u GECICI olarak sarar, ISTENEN ms'i kaydeder ve zamanlayiciyi
  // 0 ms'ye dusurup hemen cozer. KAYNAK DEGISMEZ — yalnizca olcum. Yol OLCULEREK secildi
  // (25'er kosum): GERCEK gecen sure min=250.23 medyan=251.51 max=285.05 ms — planlayici
  // JITTER'i tasir, yani duvar saatine dayali bir UST sinir yuklu bir CI kosucusunda
  // YANLIS-KIRMIZI yakardi; ISTENEN gecikme ise 25/25 kosumda TAM 250.00 — SIFIR sacilim,
  // sistem saatinden BAGIMSIZ, deterministik. Ustelik bu yol `await bekle(...)` satirinin
  // KOMPLE SILINMESI sinifini da yakalar (hic setTimeout istenmez); sabit degeri disa
  // aktarip okumak o sinifi KACIRIRDI.
  //
  // 🔴 YALNIZ ALT SINIR (>= ESIK); UST SINIR ASLA KONULMAZ — bu alt kume main'de BLOKLAYICI,
  // tek bir yanlis-kirmizi tum ekibin yayinini durdurur.
  // ESIK NEDEN 100 ms: bugunku deger 250 (olculdu, sacilim yok) -> 2.5 kat marj. Gecikmenin
  // BILINCLI yeniden ayarlanmasi (150/200/300/1000 ms) YESIL kalir; 0'a dusurulmesi ya da
  // kaba kuvveti artik yavaslatmayan bir degere (<100 ms) inmesi KIRMIZI yanar.
  // AYIRT EDICI MUTANT: tools/yonet-cerez-mutasyon.py M26 (250 -> 0) — TEK kirmizi.
  // ⚠️ Sonda BILEREK TEK EKSENLI: yanit kodu/govdesi burada KIYASLANMAZ (onlari C13/C14
  // zaten olcuyor). Karisik yuklem, baska mutantlarin "tek kirmizi" hukmunu bozardi.
  // 🔴 IKI BAGIMSIZ TANIK, TEK YUKLEM (surum dali YOK — bkz. bu dosyadaki `module.register`
  // dersi). Yuklem: max(ISTENEN gecikme, GERCEK gecen sure) >= ESIK. Ikisi de ALT SINIR;
  // ust sinir hicbir yerde YOK. Sebep: yerelde yalnizca node v25 var, CI tabani NODE 20 —
  // `globalThis.setTimeout` yamasinin (jest/sinon'un da kullandigi standart teknik) node
  // 20'de birebir kosumu BURADA olculemedi. Yama TAKILIRSA istenen gecikme (250) tanikligi
  // gecerlidir, gecen sure ~0 olur; yama TAKILMAZSA gercek zamanlayici koşar ve gecen sure
  // (olculdu: min 250.23 ms) taniklik eder. Iki halde de YANLIS-KIRMIZI YOK. Gecikme
  // GERCEKTEN kaldirilirsa (mutant) IKISI BIRDEN sifira duser -> KIRMIZI. Dallanma yok:
  // tek Math.max ifadesi.
  const GECIKME_ESIGI_MS = 100;
  const istenenGecikmeler = [];
  const gercekSetTimeout = globalThis.setTimeout;
  let yamaTakildi = false;
  let yamaHatasi = "";
  // ⚠️ BU DOSYA "use strict": salt-okunur bir global'e atama COKERTIR. Yama TAKILAMAZSA
  // sonda COKMEZ, sessizce GECEN SURE tanigina duser — bloklayici bir alt kumede sondanin
  // kendi kurulum kazasi TUM EKIBIN yayinini durduramaz. Geri koyma da ayni sebeple korumali.
  const t23 = Date.now();
  try {
    try {
      globalThis.setTimeout = function (geriCagri, ms, ...kalan) {
        istenenGecikmeler.push(Number(ms) || 0);
        return gercekSetTimeout(geriCagri, 0, ...kalan);
      };
      yamaTakildi = globalThis.setTimeout !== gercekSetTimeout;
    } catch (e) { yamaHatasi = String((e && e.message) || e); }
    await cagir({ altYol: "/", yontem: "POST", icerikTur: "application/x-www-form-urlencoded",
      govde: govdeYap("yanlis-gecikme-sondasi") });
  } finally {
    try { globalThis.setTimeout = gercekSetTimeout; } catch (e) { /* zaten degismedi */ }
  }
  const gecenMs = Date.now() - t23;
  const olculenGecikme = Math.max(gecenMs, ...istenenGecikmeler);
  rapor("C23 basarisiz giris kaba kuvvet gecikmesi ISTIYOR (>= " + GECIKME_ESIGI_MS +
    " ms; ALT SINIR — ust sinir YOK)",
    olculenGecikme >= GECIKME_ESIGI_MS,
    "olculen=" + olculenGecikme + " ms (istenen=" + JSON.stringify(istenenGecikmeler) +
    " gecen=" + gecenMs + " ms; sonda yamasi=" + (yamaTakildi ? "TAKILDI" : "TAKILMADI") +
    (yamaHatasi ? " [" + yamaHatasi + "]" : "") + ") esik=" + GECIKME_ESIGI_MS + " ms");

  // ---- 18. GIRIS HIZ SINIRI — EN SONDA (sayaci doldurur; sonraki iddialari etkilemesin) ----
  let deneme = 0;
  let bloke = null;
  while (deneme < 12) {
    deneme++;
    await cagir({ altYol: "/", yontem: "POST",
      icerikTur: "application/x-www-form-urlencoded", govde: "sifre=yanlis-" + deneme });
    const dogru = await cagir({ altYol: "/", yontem: "POST",
      icerikTur: "application/x-www-form-urlencoded", govde: "sifre=" + encodeURIComponent(A) });
    if (dogru.kod !== 302) { bloke = dogru; break; }
  }
  rapor("C18a art arda basarisiz denemeden sonra DOGRU sifre bile reddediliyor (hiz siniri)",
    bloke !== null && bloke.kod !== 302 && bloke.cerezKur === "",
    bloke ? (deneme + " turda bloke; kod=" + bloke.kod) : "12 turda hic bloke olmadi");
  rapor("C18b bloke yaniti hic-denememis GET ile BIREBIR ayni (kod + govde + basliklar)",
    bloke !== null && bloke.kod === form.kod && bloke.metin === form.metin &&
    bloke.basMetin === form.basMetin,
    bloke ? ("kod=" + bloke.kod + " govde-esit=" + (bloke.metin === form.metin) +
             " bas-esit=" + (bloke.basMetin === form.basMetin)) : "bloke olmadi");

  console.log("\nSONUC: " + gecen + " gecti, " + kalan + " kaldi" +
    (kalan ? "" : " — HEPSI YESIL ✅"));
  console.log("IDDIA SAYISI: " + (gecen + kalan));
  process.exit(kalan ? 1 : 0);
}

// ---------------------------------------------------------------- akis

async function main() {
  if (SEMA_PARITESI) { return semaParitesiAkisi(); }
  if (YONET_CEREZ) { return yonetCerezAkisi(); }
  if (SANDBOX) { return testSandbox(); }

  console.log("PRUVO shop kabul testleri (mock iyzico + yerel D1)\n");
  d1Kur();
  r2Kur();   // yerel R2 fixture'i (test 22 — yonetim /stl)
  const mock = await mockBaslat();
  await workerBaslat({
    IYZICO_BASE_URL: "http://127.0.0.1:" + MOCK_PORT,
    IYZICO_API_KEY: TEST_API_KEY,
    IYZICO_SECRET_KEY: TEST_SECRET,
    TELEGRAM_API: "http://127.0.0.1:" + MOCK_PORT,
    TELEGRAM_TOKEN: "0000:test",
    SITE_URL: "https://pruvo3d.com",
    // Havale/EFT (test 13): canlida wrangler secret'tan gelir, testte sahte deger.
    HAVALE_IBAN: TEST_IBAN,
    HAVALE_UNVAN: TEST_UNVAN,
    // Siparis yonetimi paketi: yonetim anahtari + Resend mock + ic-derle mock.
    YONET_ANAHTAR: TEST_YONET,
    RESEND_URL: "http://127.0.0.1:" + MOCK_PORT,
    RESEND_API_KEY: TEST_RESEND_KEY,
    BILDIRIM_EPOSTA: TEST_BILDIRIM,
    ONIZLEME_TABAN: "http://127.0.0.1:" + MOCK_PORT,
    IC_DERLE_ANAHTAR: TEST_IC,
  });

  try {
    const siparisNo = await test1FiyatButunlugu();
    await test2SahteCallback();
    let token = null;
    if (siparisNo) { token = await test4mUctanUcaMock(siparisNo); }
    else { rapor("4m uctan uca (mock iyzico)", false, "test 1 basarisiz oldugu icin kosulamadi"); }
    if (token) { await test3Idempotens(siparisNo, token); }
    else { rapor("3 idempotens", false, "token alinamadi"); }
    await testMusteriNotu();
    // 8/10, mock'un sonInit/sonToken durumunu tazeledigi icin 1/4m/3'ten SONRA kosar.
    await test8KatsayiDogrulugu();
    await test10Kargo();
    await test11RetrieveHatasi();
    await test12SiparisNo();
    await test13Havale();
    await test14Kdv();
    await test15SozlesmeOnayi();
    await test5Parametrik();
    await test9ParametrikAltyapi();
    await test26SariFailClosed();
    await test25KonfigurOdeme();
    await test16CallbackTutarUyusmazligi();
    await test17ParametrikSatirAyirt();
    // Siparis yonetimi paketi (18-23). 23 worker'i ANAHTARSIZ yeniden baslatir —
    // bu yuzden HTTP'ye dokunan diger tum testlerden SONRA kosar.
    await test18YonetimYetkisi();
    await test18bPanelGruplama();
    const uretimdeNo = await test19DurumMakinesi();
    await test20Kargo(uretimdeNo);
    await test21EpostaTetigi();
    await test22Stl();
    await test24UrunKoduLinki();
    await test24EpostaLinkResim();
    await test27GirisCerezi();
    await test23AnahtarsizKurulum();
    test6SirTaramasi();
    test7Parite();
  } finally {
    workerDurdur();
    mock.close();
  }

  console.log("\nSONUC: " + gecen + " gecti, " + kalan + " kaldi" +
    (kalan ? "" : " — HEPSI YESIL ✅"));
  console.log("(Gercek sandbox uctan uca icin: node shop/test/kabul.js --sandbox)");
  process.exit(kalan ? 1 : 0);
}

main().catch((e) => {
  console.error("\nTEST ALTYAPI HATASI:", e && e.stack || e);
  if (e && e.cause) { console.error("SEBEP:", e.cause); }
  console.error("\n-- wrangler dev log kuyrugu --\n" + workerLog.slice(-3000));
  workerDurdur();
  process.exit(1);
});
