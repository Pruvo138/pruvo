/**
 * BOY / VARYANT SECENEKLERI — Worker tarafi dogrulayici (S/M/L, Sol/Sag).
 *
 * KURAL KAYNAGI: tools/arama.py `boy_secenekleri_sebebi` (katalog yazim kapisi: pre-commit
 * katalog-alan-kapisi, CI deploy.yml, duzelt.py). Bu dosya o kuralin Worker'daki OKUYUCUSUDUR;
 * ikisinin BIREBIR ayni karari verdigi tools/boy-secenek-parite-test.py ile ortak vaka
 * dosyasi (shop/test/ortak/boy-secenek-vakalari.json) + CANLI katalogdaki her boy_secenekleri
 * urunu uzerinde olculur (mutantli). Kural degisirse iki taraf AYNI committe degisir, yoksa
 * parite KIRMIZI yanar.
 *
 * NEDEN AYNI KARAR SART (17 Ara 2026): katalogun kabul ettigi ama Worker'in reddettigi bir
 * liste odemede 400'e (boy-desteklenmiyor / boy-secimi-zorunlu) duser = sessiz satis kaybi;
 * katalogun reddettigi ama Worker'in kabul ettigi bir liste (cift etiket, bosluklu etiket)
 * D1'e baska bir yoldan girerse belirsiz fiyatla tahsil edilir.
 *
 * Tek beyanli kor nokta: JSON sayisi `1.0` Python'da float (RED), JS'te 1 (tam sayi) olarak
 * ayristirilir — JS bu ikisini AYIRT EDEMEZ. D1'e yalniz kanonik (int) metin yazildigi icin
 * (d1-sync boy_secenekleri_metin) canli yolda etkisi yoktur; parite testi bu vakayi ADIYLA
 * beyan eder, sessizce atlamaz.
 */

const ETIKET_EN_COK = 60;
const IZINLI_ALANLAR = new Set(["etiket", "fark_tl"]);

/** Gecersizse sebep metni, gecerliyse null (arama.boy_secenekleri_sebebi ile ayni karar). */
export function boySecenekleriSebebi(deger) {
  if (!Array.isArray(deger)) return "boy_secenekleri dizi olmali";
  const gorulen = new Set();
  for (let i = 0; i < deger.length; i++) {
    const s = deger[i];
    if (s === null || typeof s !== "object" || Array.isArray(s)) {
      return "boy_secenekleri[" + i + "] nesne olmali";
    }
    const fazla = Object.keys(s).filter((k) => !IZINLI_ALANLAR.has(k));
    if (fazla.length) return "boy_secenekleri[" + i + "] bilinmeyen alan: " + fazla.sort().join(", ");
    const etiket = s.etiket;
    if (typeof etiket !== "string" || etiket.trim() === "" || etiket !== etiket.trim()) {
      return "boy_secenekleri[" + i + "].etiket bosluksuz, bos-olmayan metin olmali";
    }
    // Python len() KOD NOKTASI sayar; JS .length UTF-16 birimi — emoji'li etikette ayrisirdi.
    if ([...etiket].length > ETIKET_EN_COK) return "boy_secenekleri[" + i + "].etiket 60 karakteri gecemez";
    if (gorulen.has(etiket)) return "boy_secenekleri etiketleri benzersiz olmali";
    gorulen.add(etiket);
    const fark = Object.prototype.hasOwnProperty.call(s, "fark_tl") ? s.fark_tl : 0;
    if (typeof fark !== "number" || !Number.isInteger(fark) || fark < 0) {
      return "boy_secenekleri[" + i + "].fark_tl negatif-olmayan tam sayi olmali";
    }
  }
  return null;
}

/** D1 kolon metni -> kanonik liste [{etiket, fark_tl}] | null (bozuk/gecersiz -> fail-closed). */
export function boySecenekleriCoz(metin) {
  if (typeof metin !== "string") return null;
  let aday;
  try { aday = JSON.parse(metin); } catch (e) { return null; }
  if (boySecenekleriSebebi(aday) !== null) return null;
  return aday.map((s) => ({ etiket: s.etiket, fark_tl: s.fark_tl === undefined ? 0 : s.fark_tl }));
}

/** Varyant SATIR ADI (D1 `boy_etiketi` kolonu, 17 Ara 2026) -> etiket ya da "" (kolon yok /
 *  bos / kurala aykiri). KURAL KAYNAGI: tools/arama.py `boy_etiketi_sebebi` — 30 karakter,
 *  harf/rakamla baslar ve biter, icinde yalniz harf, rakam, bosluk, "/", "-", ".".
 *  Parite: tools/boy-etiketi-test.py (ayni vaka kumesi iki tarafta). "" donerse Worker
 *  satira etiket YAZMAZ ve yuzeyler bugunku "Seçenek" metnini basar (fail-closed). */
export const BOY_ETIKETI_EN_COK = 30;
export function boyEtiketiCoz(deger) {
  if (typeof deger !== "string" || !deger || [...deger].length > BOY_ETIKETI_EN_COK) return "";
  return /^[\p{L}\p{N}](?:[\p{L}\p{N} /.\-]*[\p{L}\p{N}])?$/u.test(deger) ? deger : "";
}
