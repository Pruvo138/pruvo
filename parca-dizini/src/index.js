// pruvo-parca-dizini — parca dosya sayfalari ust veri dizini, SALT OKUMA uclari.
// Sema + yukleme: tools/parca-dizini.py (tek kaynak). Bu dosya yalniz okur.
//   GET /api/parca-dizini/ara?q=transalp+sakal[&platform=thingiverse][&limit=50]
//   GET /api/parca-dizini/durum
// FTS sorgu kurali tools/parca-dizini.py::fts_sorgu ile AYNIDIR (test: parca-dizini/test/sorgu.mjs).

export const PLATFORMLAR = [
  "thingiverse", "printables", "makerworld", "cgtrader",
  "cults3d", "grabcad", "3dfilemarket",
];
export const LIMIT_VARSAYILAN = 50;
export const LIMIT_TAVAN = 200;
const Q_TAVAN = 100;
const KELIME_TAVAN = 8;

// "Transalp Sakal!" -> '"transalp"* "sakal"*'  (her kelime onek eslesmesi, hepsi VE).
// Bos/gecersiz -> null. Tirnak/operatör FTS'e hic ulasmaz: yalniz harf+rakam kalir.
export function ftsSorgu(q) {
  if (typeof q !== "string") return null;
  const temiz = q.slice(0, Q_TAVAN)
    .toLocaleLowerCase("tr")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/ı/g, "i");
  const kelimeler = temiz.split(/[^\p{L}\p{N}]+/u).filter(Boolean).slice(0, KELIME_TAVAN);
  if (!kelimeler.length) return null;
  return kelimeler.map((k) => `"${k}"*`).join(" ");
}

export function limitOku(deger) {
  const n = Number.parseInt(deger ?? "", 10);
  if (!Number.isFinite(n) || n < 1) return LIMIT_VARSAYILAN;
  return Math.min(n, LIMIT_TAVAN);
}

const ALANLAR = "p.platform, p.model_id, p.baslik, p.url, p.kapak_url, p.etiketler, " +
  "p.fiyat, p.olcu, p.tarih, p.lisans_ham";

function json(govde, durum = 200, onbellek = "public, max-age=300") {
  return new Response(JSON.stringify(govde), {
    status: durum,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": onbellek,
      "x-robots-tag": "noindex",
    },
  });
}

async function hizSiniri(env, request) {
  if (!env.PARCA_RATE_LIMIT) return true; // binding yoksa (yerel gelistirme) serbest
  const ip = request.headers.get("cf-connecting-ip") || "yok";
  const { success } = await env.PARCA_RATE_LIMIT.limit({ key: ip });
  return success;
}

export async function ara(env, params) {
  const sorgu = ftsSorgu(params.get("q"));
  if (!sorgu) return json({ hata: "q bos" }, 400, "no-store");
  const platform = params.get("platform");
  if (platform && !PLATFORMLAR.includes(platform)) {
    return json({ hata: "bilinmeyen platform", platformlar: PLATFORMLAR }, 400, "no-store");
  }
  const limit = limitOku(params.get("limit"));
  const kosul = platform ? " AND p.platform = ?2" : "";
  const baglar = platform ? [sorgu, platform] : [sorgu];
  const satirSql = `SELECT ${ALANLAR} FROM parca_ara JOIN parca p ON p.rowid = parca_ara.rowid ` +
    `WHERE parca_ara MATCH ?1${kosul} ORDER BY parca_ara.rank LIMIT ${limit}`;
  const sayiSql = `SELECT p.platform AS platform, COUNT(*) AS sayi FROM parca_ara ` +
    `JOIN parca p ON p.rowid = parca_ara.rowid WHERE parca_ara MATCH ?1${kosul} GROUP BY p.platform`;
  const [satirlar, sayilar] = await env.DIZIN.batch([
    env.DIZIN.prepare(satirSql).bind(...baglar),
    env.DIZIN.prepare(sayiSql).bind(...baglar),
  ]);
  const platformSayilari = {};
  let toplam = 0;
  for (const r of sayilar.results) { platformSayilari[r.platform] = r.sayi; toplam += r.sayi; }
  return json({
    q: params.get("q"), sorgu, toplam, platform_sayilari: platformSayilari,
    donen: satirlar.results.length, satirlar: satirlar.results,
  });
}

export async function durum(env) {
  const r = await env.DIZIN.prepare(
    "SELECT platform, COUNT(*) AS sayi, MAX(guncellendi) AS son FROM parca GROUP BY platform",
  ).all();
  let toplam = 0;
  const platformlar = {};
  for (const s of r.results) { platformlar[s.platform] = { sayi: s.sayi, son: s.son }; toplam += s.sayi; }
  return json({ toplam, platformlar }, 200, "public, max-age=60");
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return json({ hata: "yalniz GET" }, 405, "no-store");
    const yol = url.pathname.replace(/\/+$/, "");
    if (yol !== "/api/parca-dizini/ara" && yol !== "/api/parca-dizini/durum") {
      return json({ hata: "yok" }, 404, "no-store");
    }
    if (!(await hizSiniri(env, request))) return json({ hata: "cok istek" }, 429, "no-store");
    try {
      if (yol.endsWith("/durum")) return await durum(env);
      return await ara(env, url.searchParams);
    } catch (e) {
      return json({ hata: "dizin okunamadi" }, 503, "no-store");
    }
  },
};
