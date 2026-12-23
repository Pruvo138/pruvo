/**
 * /baslat RET IZI — kabul bataryasi (22 Ara 2026). Modul: shop/src/ret-izi.js
 *
 * IDDIALAR:
 *   V1 400 + {hata:"musteri-tel"}      -> tek satir `baslat-ret {"durum":400,"hata":"musteri-tel"}`
 *   V2 403 + {hata:"bot-dogrulama"}    -> satir durum 403 + kod
 *   V3 200                             -> satir YOK
 *   V4 hata degeri kapali bicim disi (bosluk / e-posta gibi) -> DEGER YAZILMAZ, "bicim-disi"
 *   V5 govde JSON degil                -> "bilinmiyor" (cokme yok)
 *   V6 cevap AYNI nesnedir ve govdesi cagirandan sonra hala okunur (klon tuketildi, asil degil)
 *   V7 yazici patlarsa cevap yine doner (iz musteri akisini etkilemez)
 *   V8 index.js'te /baslat rotasi retIzi'nden gecer (tam 1 cagri)
 *   M1 esik >= 500 yapilirsa V1 KIRMIZI · M2 bicim suzgeci kalkarsa V4 KIRMIZI
 * Calistir: node shop/test/baslat-ret-izi.mjs -> rc=0 ve "SONUC: YESIL"
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BURASI = path.dirname(fileURLToPath(import.meta.url));
const SRC = path.join(path.dirname(BURASI), "src");
const KAYNAK = fs.readFileSync(path.join(SRC, "ret-izi.js"), "utf8");

async function yukle(kaynak) {
  return (await import("data:text/javascript;base64," + Buffer.from(kaynak, "utf8").toString("base64"))).retIzi;
}
const cevap = (durum, govde) => new Response(typeof govde === "string" ? govde : JSON.stringify(govde),
  { status: durum, headers: { "Content-Type": "application/json" } });

async function vakalar(retIzi) {
  const s = [];
  const kos = async (durum, govde) => { const log = []; const y = cevap(durum, govde);
    const d = await retIzi(y, (x) => log.push(x)); return { log, y, d }; };

  let r = await kos(400, { hata: "musteri-tel" });
  s.push(["V1", r.log.length === 1 && r.log[0] === 'baslat-ret {"durum":400,"hata":"musteri-tel"}']);
  r = await kos(403, { hata: "bot-dogrulama" });
  s.push(["V2", r.log.length === 1 && r.log[0] === 'baslat-ret {"durum":403,"hata":"bot-dogrulama"}']);
  r = await kos(200, { odeme_url: "https://ornek.invalid/x" });
  s.push(["V3", r.log.length === 0]);
  r = await kos(400, { hata: "ornek kisi ornek@ornek.invalid" });
  s.push(["V4", r.log.length === 1 && r.log[0] === 'baslat-ret {"durum":400,"hata":"bicim-disi"}'
    && !r.log[0].includes("ornek")]);
  r = await kos(502, "<html>bad gateway</html>");
  s.push(["V5", r.log.length === 1 && r.log[0] === 'baslat-ret {"durum":502,"hata":"bilinmiyor"}']);
  r = await kos(400, { hata: "gecersiz-adet" });
  let govde = null; try { govde = await r.d.json(); } catch (e) { govde = null; }
  s.push(["V6", r.d === r.y && govde && govde.hata === "gecersiz-adet"]);
  const y7 = cevap(400, { hata: "musteri-ad" });
  let d7 = null; try { d7 = await retIzi(y7, () => { throw new Error("yazici patladi"); }); } catch (e) { d7 = null; }
  s.push(["V7", d7 === y7]);
  const indeks = fs.readFileSync(path.join(SRC, "index.js"), "utf8");
  const cagri = indeks.split('return await retIzi(await baslat(request, env, url, ctx));').length - 1;
  const ciplak = indeks.split('return await baslat(request, env, url, ctx);').length - 1;
  s.push(["V8", cagri === 1 && ciplak === 0 && indeks.includes('import { retIzi } from "./ret-izi.js";')]);
  return s;
}

const sonuc = await vakalar(await yukle(KAYNAK));
const dusen = sonuc.filter(([, ok]) => !ok).map(([ad]) => ad);
for (const [ad, ok] of sonuc) { console.log((ok ? "GECTI " : "DUSTU ") + ad); }

const MUTANTLAR = [
  ["M1 esik 500", "yanit.status >= 400", "yanit.status >= 500", "V1"],
  ["M2 bicim suzgeci yok", 'KOD_BICIMI.test(g.hata) ? g.hata : "bicim-disi"', "g.hata", "V4"],
];
let olen = 0;
for (const [ad, eski, yeni, beklenen] of MUTANTLAR) {
  if (KAYNAK.split(eski).length - 1 !== 1) { console.log("CAPA BAYAT " + ad); continue; }
  const md = (await vakalar(await yukle(KAYNAK.replace(eski, yeni)))).filter(([, ok]) => !ok).map(([a]) => a);
  const oldu = md.includes(beklenen);
  if (oldu) { olen += 1; }
  console.log((oldu ? "OLDU " : "YASADI ") + ad + " -> dusen: " + (md.join(",") || "YOK"));
}
const yesil = dusen.length === 0 && olen === MUTANTLAR.length;
console.log("BASLAT_RET_IZI VAKA=" + (sonuc.length - dusen.length) + "/" + sonuc.length +
  " MUTANT=" + olen + "/" + MUTANTLAR.length);
console.log("SONUC: " + (yesil ? "YESIL" : "KIRMIZI"));
process.exit(yesil ? 0 : 1);
