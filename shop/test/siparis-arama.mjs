/**
 * PANEL SIPARIS ARAMASI — kabul bataryasi (Okan 11 Ara 2026: "panelde arama yok").
 *
 * Olculen vaka: 25 Kas'taki 2.250 TL'lik odemenin siparisi (son eki WQP) panelde
 * BULUNAMADI — /liste yalniz en yeni 50 siparisi doner. Bu test GERCEK SQLite
 * (node:sqlite, D1 ile ayni SQL lehcesi) uzerinde GERCEK `yonet()` router'ini kosar:
 *
 *   K0 KONTROL   aramasiz /liste 50 doner ve WQP onun DISINDADIR (vaka yeniden uretildi;
 *                bu iddia kirmiziya donerse fikstur vakayi artik tasimiyor demektir)
 *   A1-A7        no/son ek · ad (TR harf) · e-posta · telefon (bicimsiz) · tutar (TR yazim,
 *                urun ya da tahsilat) · tarih (Istanbul gunu, siparis no onekinden)
 *   A8           durum suzgeci aramayla AND'lenir
 *   A9-A11       guvenlik: LIKE joker kacisi, SQL metni yer tutucuda, uzunluk 400,
 *                GET /ara 404, anahtarsiz 404
 *   S1-S4        SAYFA: servis edilen HTML'de kutu var; yukle() dolu kutuda POST /ara
 *                atar, arama metni URL'ye YAZILMAZ; bos kutuda eski GET /liste kalir
 *
 * Kosum: node shop/test/siparis-arama.mjs   (rc 0 = YESIL · 1 = KIRMIZI · 3 = OLCULEMEDI)
 * Mutant: PRUVO_YONET_KAYNAK=<eski yonet.js> ile kosulursa A ve S iddialari KIRMIZI olmalidir.
 */

import { register } from "node:module";
register("data:text/javascript," + encodeURIComponent(
  "export async function resolve(s, c, next) {" +
  "  const r = await next(s, c);" +
  "  if (r.url.endsWith('.json')) { return { ...r, importAttributes: { type: 'json' } }; }" +
  "  return r; }"));
import { createRequire } from "node:module";
import path from "node:path";
import url from "node:url";
import vm from "node:vm";

const BURASI = path.dirname(url.fileURLToPath(import.meta.url));
const req = createRequire(import.meta.url);
req(path.join(BURASI, "..", "..", "secenekler.js"));

// node:sqlite Node 22+'da var; CI Node 20 kosar. Yoksa (ya da PRUVO_SQLITE_KOPRU=py)
// her ifade shop/test/ortak/sqlite-kopru.py'ye gider: Python stdlib sqlite3 = yine GERCEK
// SQLite. Iki yol da ayni DatabaseSync yuzunu (exec / prepare().all|get|run) verir.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
function pyDatabase() {
  const dizin = fs.mkdtempSync(path.join(os.tmpdir(), "siparis-arama-"));
  const dosya = path.join(dizin, "d1.sqlite");
  process.on("exit", () => { fs.rmSync(dizin, { recursive: true, force: true }); });
  const kopru = path.join(BURASI, "ortak", "sqlite-kopru.py");
  const kos = (mod, sql, args) => JSON.parse(execFileSync("python3", [kopru],
    { input: JSON.stringify({ db: dosya, mod, sql, args }), encoding: "utf8" }));
  return class {
    exec(sql) { kos("exec", sql, []); }
    prepare(sql) {
      return {
        all: (...a) => kos("all", sql, a).satirlar,
        get: (...a) => kos("get", sql, a).satir ?? undefined,
        run: (...a) => kos("run", sql, a),
      };
    }
  };
}
let DatabaseSync, SQLITE_YOLU;
if (process.env.PRUVO_SQLITE_KOPRU === "py") { DatabaseSync = pyDatabase(); SQLITE_YOLU = "python3 sqlite3 (zorla)"; }
else {
  try { ({ DatabaseSync } = await import("node:sqlite")); SQLITE_YOLU = "node:sqlite"; }
  catch (e) { DatabaseSync = pyDatabase(); SQLITE_YOLU = "python3 sqlite3 (node:sqlite yok)"; }
}
console.log("SQLite yolu: " + SQLITE_YOLU);
const KAYNAK_YOL = process.env.PRUVO_YONET_KAYNAK || path.join(BURASI, "..", "src", "yonet.js");
const { yonet } = await import(url.pathToFileURL(KAYNAK_YOL).href);

let gecen = 0, kalan = 0;
function ol(etiket, ad, kosul, detay) {
  if (kosul) { gecen++; console.log("  ✅ " + etiket + " " + ad); }
  else { kalan++; console.log("  ❌ " + etiket + " " + ad + (detay ? " — " + detay : "")); }
}

// ---------------------------------------------------------------- D1 (gercek SQLite)
const db = new DatabaseSync(":memory:");
db.exec(`CREATE TABLE siparisler (id INTEGER PRIMARY KEY, siparis_no TEXT, tarih TEXT, durum TEXT,
  tutar_kurus INTEGER, kargo_kurus INTEGER, kdv_kurus INTEGER, odeme_yontemi TEXT, urunler TEXT,
  kargo_firma TEXT DEFAULT '', kargo_kodu TEXT DEFAULT '', durum_gecmisi TEXT DEFAULT '[]',
  atif TEXT DEFAULT '', musteri_ad TEXT, musteri_tel TEXT, musteri_eposta TEXT, musteri_adres TEXT,
  musteri_notu TEXT DEFAULT '', kanal TEXT DEFAULT 'site', dis_no TEXT DEFAULT '');
  CREATE TABLE urunler (id TEXT PRIMARY KEY, baski TEXT, parametrik INTEGER);`);
const ekle = db.prepare(`INSERT INTO siparisler (siparis_no, tarih, durum, tutar_kurus, kargo_kurus,
  kdv_kurus, odeme_yontemi, urunler, musteri_ad, musteri_tel, musteri_eposta, musteri_adres, kargo_kodu)
  VALUES (?, ?, ?, ?, ?, 0, 'kart', '[]', ?, ?, ?, 'Adres', ?)`);
// En ESKI iki siparis: vaka (WQP) + Istanbul gece yarisi sonrasi (UTC'de onceki gun).
ekle.run("PR-261125-143012-WQP", "2026-11-25T11:30:12.000Z", "odendi", 210000, 15000,
         "Şükrü Çağlar", "+90 532 111 22 33", "sukru@ornek.test", "");
ekle.run("PR-261126-003000-GEC", "2026-11-25T21:30:00.000Z", "uretimde", 99900, 0,
         "Gece Alıcı", "0544 999 88 77", "gece@ornek.test", "");
for (let i = 1; i <= 58; i++) {
  const n = String(i).padStart(2, "0");
  ekle.run("PR-261201-1000" + n + "-K" + n, "2026-12-01T07:00:" + n + ".000Z", "tamamlandi",
           100000 + i, 9000, "Deneme Kişi " + n, "0555 000 00 " + n, "d" + n + "@ornek.test",
           i === 7 ? "YK123456789" : "");
}
function d1(sql) {
  const kos = (a) => ({
    async all() { return { results: db.prepare(sql).all(...a) }; },
    async first() { return db.prepare(sql).get(...a) || null; },
    async run() { const r = db.prepare(sql).run(...a); return { meta: { changes: r.changes } }; },
  });
  return Object.assign({ bind: (...a) => kos(a) }, kos([]));
}
const YONET_ANAHTAR = "y".repeat(48);
const env = { YONET_ANAHTAR, SITE_URL: "https://ornek-site.test", KATALOG: { prepare: d1 } };
const ctx = { waitUntil() {} };
function istek(method, govde, anahtar = YONET_ANAHTAR) {
  return { method,
    headers: { get: (h) => (h === "X-Yonet-Anahtar" ? anahtar : (h === "Content-Type" ? "application/json" : null)) },
    json: async () => { if (govde === "BOZUK") { throw new Error("json"); } return govde; } };
}
async function cagir(method, altYol, govde, anahtar) {
  try {
    const c = await yonet(istek(method, govde, anahtar), env,
      new URL("https://ornek-site.test/api/shop/yonet" + altYol), ctx, altYol, undefined);
    let g = null;
    const ct = (c.headers && c.headers.get && c.headers.get("Content-Type")) || "";
    g = ct.includes("json") ? await c.json() : await c.text();
    return { kod: c.status, govde: g };
  } catch (e) { return { kod: -1, govde: String(e && e.stack || e) }; }
}
const ara = async (q, durum) => cagir("POST", "/ara", durum === undefined ? { q } : { q, durum });
const nolar = (r) => ((r.govde && r.govde.siparisler) || []).map((s) => s.siparis_no);
const sonEk = (r) => nolar(r).map((n) => n.slice(-3));

// ---------------------------------------------------------------- K0 KONTROL
console.log("\nK0 KONTROL — aramasiz liste vakayi yeniden uretir");
{
  const r = await cagir("GET", "/liste");
  if (r.kod !== 200) { console.error("OLCULEMEDI: /liste kod=" + r.kod + " " + JSON.stringify(r.govde).slice(0, 300)); process.exit(3); }
  ol("K0", "/liste 50 siparis doner", nolar(r).length === 50, "adet=" + nolar(r).length);
  ol("K0b", "WQP son 50'nin DISINDA (Okan'in bulamadigi hal)", !sonEk(r).includes("WQP"));
}

console.log("\nA1 siparis no / son ek");
for (const q of ["WQP", "wqp", "PR-261125-143012-WQP", "143012"]) {
  const r = await ara(q);
  ol("A1", JSON.stringify(q) + " -> yalniz WQP", r.kod === 200 && sonEk(r).join() === "WQP",
     "kod=" + r.kod + " " + sonEk(r).join());
}

console.log("\nA2 musteri adi (TR buyuk/kucuk harf)");
for (const q of ["Şükrü", "şükrü", "ŞÜKRÜ", "çağlar", "şükrü çağlar", "Şükrü Çağlar"]) {
  const r = await ara(q);
  ol("A2", JSON.stringify(q) + " -> WQP", r.kod === 200 && sonEk(r).join() === "WQP", sonEk(r).join());
}
{
  const r = await ara("Deneme Kişi 07");
  ol("A2b", "\"Deneme Kişi 07\" -> yalniz K07", sonEk(r).join() === "K07", sonEk(r).join());
}

console.log("\nA3 e-posta / kargo kodu");
{
  const r1 = await ara("sukru@ornek"); ol("A3", "e-posta parcasi -> WQP", sonEk(r1).join() === "WQP", sonEk(r1).join());
  const r2 = await ara("YK1234"); ol("A3b", "kargo kodu parcasi -> K07", sonEk(r2).join() === "K07", sonEk(r2).join());
}

console.log("\nA4 telefon (bicimden bagimsiz)");
for (const q of ["05321112233", "532 111 22 33", "+90 (532) 111-22-33", "1112233"]) {
  const r = await ara(q);
  ol("A4", JSON.stringify(q) + " -> WQP", sonEk(r).join() === "WQP", sonEk(r).join());
}

console.log("\nA5 tutar (TR yazim; urun tutari YA DA tahsilat = urun + kargo)");
for (const q of ["2250", "2.250", "2.250,00", "2250,00", "2250 TL", "2.250 ₺", "2100"]) {
  const r = await ara(q);
  ol("A5", JSON.stringify(q) + " -> WQP", sonEk(r).join() === "WQP", sonEk(r).join());
}
{
  const r = await ara("999");
  ol("A5b", "\"999\" (999 TL urun) -> GEC; telefon parcasi da GEC (999 88 77)",
     sonEk(r).join() === "GEC", sonEk(r).join());
}

console.log("\nA6 tarih (Istanbul gunu — siparis no oneki)");
for (const q of ["25.11", "25.11.2026", "25/11/26", "2026-11-25", "25 Kas", "25 kasım 2026", "25 KASIM"]) {
  const r = await ara(q);
  ol("A6", JSON.stringify(q) + " -> yalniz WQP (GEC UTC'de 25'i ama Istanbul'da 26)",
     sonEk(r).join() === "WQP", sonEk(r).join());
}
{
  const r = await ara("26.11");
  ol("A6b", "\"26.11\" -> yalniz GEC", sonEk(r).join() === "GEC", sonEk(r).join());
  const r2 = await ara("1.12.2026");
  ol("A6c", "\"1.12.2026\" -> 58 siparis", nolar(r2).length === 58, "adet=" + nolar(r2).length);
}

console.log("\nA7 sonuc sinirli, en yeni once, yanit bicimi /liste ile ayni");
{
  const r = await ara("ornek.test");
  ol("A7", "60 sonucun HEPSI (sinir 200 > 50)", nolar(r).length === 60, "adet=" + nolar(r).length);
  ol("A7b", "en yeni ONCE, WQP en sonda", nolar(r)[59] && nolar(r)[59].endsWith("WQP"), nolar(r)[59]);
  const s = (r.govde.siparisler || [])[59] || {};
  ol("A7c", "kart alanlari dolu (musteri.ad, tutar_kurus, izinli_gecisler)",
     s.musteri && s.musteri.ad === "Şükrü Çağlar" && s.tutar_kurus === 210000 && Array.isArray(s.izinli_gecisler),
     JSON.stringify(s).slice(0, 200));
  ol("A7d", "arama_sinir = 200", r.govde.arama_sinir === 200, String(r.govde.arama_sinir));
}

console.log("\nA8 durum suzgeci aramayla AND");
{
  const r1 = await ara("WQP", "odendi"); ol("A8", "WQP + odendi -> 1", nolar(r1).length === 1, nolar(r1).join());
  const r2 = await ara("WQP", "tamamlandi"); ol("A8b", "WQP + tamamlandi -> 0", nolar(r2).length === 0, nolar(r2).join());
  const r3 = await ara("ornek.test", "uretimde"); ol("A8c", "genis arama + uretimde -> yalniz GEC", sonEk(r3).join() === "GEC", sonEk(r3).join());
}

console.log("\nA9 guvenlik — LIKE joker kacisi + SQL metni yer tutucuda");
{
  const r1 = await ara("%%"); ol("A9", "\"%%\" joker DEGIL -> 0", r1.kod === 200 && nolar(r1).length === 0, "kod=" + r1.kod + " adet=" + nolar(r1).length);
  const r2 = await ara("__"); ol("A9b", "\"__\" joker DEGIL -> 0", r2.kod === 200 && nolar(r2).length === 0, "adet=" + nolar(r2).length);
  const r3 = await ara("' OR 1=1 --"); ol("A9c", "SQL enjeksiyonu -> 200 ve 0", r3.kod === 200 && nolar(r3).length === 0, "kod=" + r3.kod + " adet=" + nolar(r3).length);
  const say = db.prepare("SELECT COUNT(*) AS n FROM siparisler").get().n;
  ol("A9d", "tablo bozulmadi (60 satir)", say === 60, "n=" + say);
}

console.log("\nA10 girdi siniri");
{
  ol("A10", "1 karakter -> 400 arama-gecersiz", (await ara("W")).kod === 400);
  ol("A10b", "bos -> 400", (await ara("   ")).kod === 400);
  ol("A10c", "61 karakter -> 400", (await ara("x".repeat(61))).kod === 400);
  ol("A10d", "bozuk JSON -> 400", (await cagir("POST", "/ara", "BOZUK")).kod === 400);
}

console.log("\nA11 yetki / yontem");
{
  ol("A11", "GET /ara -> 404 (metin URL'ye girmesin)", (await cagir("GET", "/ara")).kod === 404);
  const r = await cagir("POST", "/ara", { q: "WQP" }, "yanlis-anahtar");
  ol("A11b", "anahtarsiz POST /ara -> 404, veri yok", r.kod === 404 && !JSON.stringify(r.govde).includes("WQP"));
}

// ---------------------------------------------------------------- SAYFA (servis edilen HTML)
console.log("\nS sayfa — servis edilen panel HTML'i");
{
  const r = await cagir("GET", "/");
  const html = typeof r.govde === "string" ? r.govde : "";
  ol("S1", "arama kutusu + Ara dugmesi sayfada",
     /<input id="siparisAra"/.test(html) && /id="siparisAraBtn"/.test(html));
  ol("S1b", "kutu siparis araclari icinde (Urunler sekmesinde gizlenir)",
     (html.split('id="siparisAraclar"')[1] || "").split("</div>")[0].includes('id="siparisAra"'));
  ol("S1c", "Enter ve Ara dugmesi yukle()'ye bagli",
     html.includes('getElementById("siparisAraBtn").onclick=yukle') &&
     /getElementById\("siparisAra"\)\.onkeydown=function\(e\)\{if\(e\.key==="Enter"\)\{yukle\(\);\}\}/.test(html));
  const b = html.indexOf("async function yukle(){");
  const s = b >= 0 ? html.indexOf("\n// SIPARIS BASINA", b) : -1;
  if (b < 0 || s < 0) { ol("S2", "yukle() sayfadan cekildi", false, "capa yok"); }
  else {
    const kutu = { value: "" }, suzgec = { value: "" }, liste = { innerHTML: "", querySelectorAll: () => [] };
    const cagrilar = [];
    const ctxSayfa = vm.createContext({
      document: { getElementById: (id) => ({ siparisAra: kutu, durumSuzgec: suzgec, liste })[id] || null },
      esc: (x) => String(x), kartAc() {}, siparisGruplariHtml: (s) => s.map((x) => "[" + x.siparis_no + "]").join(""),
      String, JSON, encodeURIComponent,
      api: async (yol, secenek) => {
        cagrilar.push({ yol, secenek });
        const g = await cagir(secenek && secenek.method || "GET", yol.split("?")[0],
          secenek && secenek.body ? JSON.parse(secenek.body) : undefined);
        return { kod: g.kod, govde: g.govde };
      },
    });
    vm.runInContext(html.slice(b, s), ctxSayfa);
    kutu.value = "  2.250,00 "; suzgec.value = "";
    await ctxSayfa.yukle();
    const c = cagrilar[0] || {};
    ol("S2", "dolu kutu -> POST /ara", c.yol === "/ara" && c.secenek && c.secenek.method === "POST", JSON.stringify(c).slice(0, 160));
    ol("S2b", "arama metni URL'de YOK, govdede kirpilmis", !String(c.yol).includes("2.250") &&
       JSON.parse((c.secenek && c.secenek.body) || "{}").q === "2.250,00");
    ol("S2c", "sonuc ekranda WQP + sayi satiri", liste.innerHTML.includes("WQP]") && liste.innerHTML.includes("1 sipariş"),
       liste.innerHTML.slice(0, 200));
    cagrilar.length = 0; kutu.value = ""; suzgec.value = "odendi";
    await ctxSayfa.yukle();
    ol("S3", "bos kutu -> eski GET /liste?durum=", cagrilar[0] && cagrilar[0].yol === "/liste?durum=odendi" && !cagrilar[0].secenek,
       JSON.stringify(cagrilar[0]));
    cagrilar.length = 0; kutu.value = "zzzz-yok"; suzgec.value = "";
    await ctxSayfa.yukle();
    ol("S4", "eslesme yok -> acik mesaj", liste.innerHTML.includes("eşleşen sipariş yok"), liste.innerHTML);
    kutu.value = "W";
    await ctxSayfa.yukle();
    ol("S4b", "1 karakter -> kullaniciya sinir mesaji", liste.innerHTML.includes("2–60 karakter"), liste.innerHTML);
  }
}

console.log("\nSONUC: " + (kalan ? "KIRMIZI" : "YESIL") + " — gecen " + gecen + " · kalan " + kalan +
            " · iddia " + (gecen + kalan));
process.exit(kalan ? 1 : 0);
