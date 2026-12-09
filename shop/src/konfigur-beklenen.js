/**
 * KONFIGUR BEKLENTI KAPISI — "bu urun konfiguratorlu OLMALI" sinyali (D1 alanlarindan).
 *
 * NEDEN VAR (sessiz eksik tahsilat penceresi):
 *   Bir urunun konfiguratorlu oldugunu Worker YALNIZCA bundle'daki KONFIGURLAR haritasindan
 *   bilir (D1'de "konfigur" alani YOK; urun D1'de parametrik=0 + sabit fiyatli gorunur).
 *   Katalog D1'e otomatik senkronlanir (tools/d1-sync.py, push hook'u), Worker deploy'u ise
 *   ELLE yapilir -> "D1'de VAR, Worker bundle'inda YOK" penceresi YAPISAL olarak acik.
 *   O pencerede index.js'in kollari sirayla: KONFIGURLAR.has=false -> u.parametrik=0 ->
 *   SABIT katalog fiyati. Yani konfiguratorde 1.500 TL olan 30 cm'lik urun 500 TL'ye satilirdi
 *   ve HICBIR uyari cikmazdi (musteri gercek bedelin ~%33'unu oder).
 *
 * SINYAL: D1'den ZATEN cekilen alanlar (yeni kolon/sema DEGISIKLIGI YOK):
 *   1) kategori === "Skan Art" — konfigurator serisinin KENDINE AIT gizli kategorisi.
 *      Bu kategoride konfiguratorsuz urun YOKTUR (kategori seriyle birlikte dogdu; katalogda
 *      "Skan Art" = 13 urun = KONFIGURLAR'daki 13 urun, birebir).
 *   2) id soneki "-serit-dekoratif-figur" — serinin id kalibi (13/13). Kategori yanlis
 *      girilse bile (or. "Dekorasyon") kalem yine kapiya takilir; iki eksen birbirini yedekler.
 *   3) kategori "Fidget" — dogrusal fiyatli konfigur serisi (18 Eki).
 *   4) DONMUS id kumesi DOGRUSAL_KONFIGUR_IDLERI — 9 Ara 2026 (Okan): "Figür" ana kategorisi
 *      SILINDI, 50 dogrusal konfigurlu urun Dekorasyon › "Heykel ve Figür"e tasindi. Tasima
 *      sonrasi KATEGORI sinyali bu urunleri YAKALAMAZ; "Heykel ve Figür" altkategorisi de
 *      sinyal OLAMAZ (orada 62 konfigursuz urun var -> yanlis-pozitif = siparis kaybi).
 *      id tasimada DEGISMEDI ve D1 satirinda zaten var -> kategoriden BAGIMSIZ sinyal.
 *      (Worker yeni kategoriyi gormeden once D1 eski "Figür"u tasisa bile id yine yakalar.)
 *
 * FAIL-CLOSED: sinyal dogru ama harita bos ise fiyat HESAPLANMAZ -> gorunur 400
 * ("konfigur-urun" + WhatsApp yonlendirmesi; index.js'te zaten var olan cevabin AYNISI).
 * Yanlis-pozitifin bedeli = o kalem WhatsApp'a duser (siparis kaybi); yanlis-negatifin bedeli
 * = sessiz eksik tahsilat. Okan kurali: siparis kaybetmek yanlis tahsilattan iyidir.
 *
 * SINIR (19 Eki 2026, BaBa 01:1x): kategori-disi dogrusal konfigur (Pentakoron: Oyun/Hobi, Ev
 * ...) burada TAHMIN EDILEMEZ — ayirt edici alan `fiyatModu` D1 konfigur KOLONUNUN icindedir,
 * bu dosya yalniz kategori/id gorur. O urunde koruma 2 katmandir (D1 kolonu + bundle);
 * shop/test/konfigur-fail-closed.mjs §2 "her konfigur urunu bundle VEYA tahminle" olcer ve
 * bundle'a girmemis kategori-disi dogrusal kaydi KIRMIZI yakar (sentetik oz-kontrollu).
 * BAKIM: yeni konfigurator serisi BASKA bir kategoriyle/id kalibiyla gelirse buraya eklenir;
 * eklenmezse davranis BUGUNKU haliyle ayni kalir (regresyon yok), yalniz o yeni seri icin
 * pencere yeniden acilir -> yeni seri eklerken bu dosya da guncellenmeli.
 */

/** Konfigurator serisinin kendine ait (nav'da gizli) kategorisi. */
export const KONFIGUR_KATEGORI = "Skan Art";

/** Dogrusal fiyatli konfigur serisinin kategorisi (Okan 18 Eki: Fidget 6-25 cm, 100 TL/cm).
 *  Bu kategoride konfiguratorsuz urun YOKTUR (kategori seriyle dogdu). "Figür" 9 Ara'da
 *  ana kategori olarak SILINDI (urunleri Dekorasyon'a tasindi) -> artik id kumesiyle
 *  yakalanir (DOGRUSAL_KONFIGUR_IDLERI). */
export const DOGRUSAL_KONFIGUR_KATEGORILERI = Object.freeze(["Fidget"]);

/** Eski "Figür" kategorisinin 50 dogrusal konfigurlu urunu (9 Ara 2026, Dekorasyon › Heykel ve
 *  Figür'e tasindi). Eklenmeseydi D1 `konfigur` kolonu + bundle kacan bir figur, 25 cm'lik
 *  2.500 TL siparisi sabit "600 TL"den tahsil ederdi (sessiz eksik tahsilat). Kume DONMUSTUR:
 *  ayni altkategoriye YENI konfigurlu figur eklenirse buraya da eklenir —
 *  shop/test/konfigur-fail-closed.mjs §2b "Heykel ve Figür'deki her dogrusal konfigur urunu
 *  tahminle yakalanir" iddiasi eklenmeyeni KIRMIZI yakar. */
export const DOGRUSAL_KONFIGUR_IDLERI = Object.freeze(new Set([
  "anka-kusu-serit-dekoratif-figur",
  "at-bustu-serit-dekoratif-figur",
  "at-figuru-serit-dekoratif-figur",
  "aya-park-etmis-ufo-figuru",
  "balina-serit-dekoratif-figur",
  "beyinli-kafatasi-bust-heykeli",
  "boga-serit-dekoratif-figur",
  "capa-serit-dekoratif-figur",
  "cthulhu-idolu-antik-kalinti-heykeli",
  "dikenli-kabuklu-kaplumbaga-figuru",
  "dikenli-kalp-gul-heykeli",
  "eriyen-buzlu-cubuk-dondurma-heykeli",
  "eriyen-lolipop-masa-heykeli",
  "etcil-bitki-fantastik-heykeli",
  "geometrik-gergedan-heykeli-modern-hayvan-dekoru",
  "geyik-serit-dekoratif-figur",
  "gozsuz-ogre-fantastik-canavar-figuru",
  "gozu-bagli-baykus-serit-dekoratif-figur",
  "grafiti-adam-sprey-kutusu-karakter-figuru",
  "ihtilaf-elmasi-kaideli-heykel",
  "isirilmis-elma-heykeli",
  "iskelet-ejderha-masa-figuru",
  "iskelet-kedi-karikatur-figuru",
  "kafatasli-bomba-karanlik-raf-heykeli",
  "kaktus-masa-figuru-saksili-karakter",
  "kase-kafali-figur-saklama-kabi",
  "kizgin-yuzlu-buyucu-sapkasi-heykeli",
  "kral-kobra-heykeli",
  "kudurmus-kedi-modul-tasarim-figuru",
  "kurt-heykeli-serit-dekoratif-figur",
  "magara-adami-krag-karakter-figuru",
  "mr-bones-iskelet-kase-tutucu",
  "retro-hayalet-figuru",
  "savas-yarali-kafatasi-karanlik-dekor-heykeli",
  "seytani-cin-masa-figuru",
  "sicrayan-buyuk-beyaz-kopekbaligi-heykeli",
  "sinsi-siyam-kedisi-heykeli",
  "sonsuzluk-dugumu-serit-dekoratif-figur",
  "sonsuzluk-halkasi-serit-dekoratif-figur",
  "soyut-boga-serit-dekoratif-figur",
  "tedirgin-kara-kedi-heykeli",
  "uc-bilge-iskelet-figur-seti",
  "uc-bilge-uzayli-figur-seti",
  "uc-bilge-yaratik-figur-seti",
  "yaprak-serit-dekoratif-figur",
  "yarasa-serit-dekoratif-figur",
  "yari-insan-yari-canavar-donusum-figuru",
  "yeleli-at-bustu-serit-dekoratif-figur",
  "yelkenli-serit-dekoratif-figur",
  "zombi-t-rex-heykeli",
]));

/** Konfigurator serisinin id kalibi (13/13 urun bu sonekle biter). */
export const KONFIGUR_ID_SONEKI = "-serit-dekoratif-figur";

/**
 * Urun (D1 satiri) konfiguratorlu OLMALI mi? Yalniz D1'den okunan alanlara bakar.
 * @param {{id?: string, kategori?: string}} u
 * @returns {boolean}
 */
export function konfigurBeklenirMi(u) {
  if (!u || typeof u !== "object") { return false; }
  const kategori = typeof u.kategori === "string" ? u.kategori.trim() : "";
  const id = typeof u.id === "string" ? u.id : "";
  return kategori === KONFIGUR_KATEGORI || id.endsWith(KONFIGUR_ID_SONEKI) ||
    DOGRUSAL_KONFIGUR_KATEGORILERI.includes(kategori) || DOGRUSAL_KONFIGUR_IDLERI.has(id);
}

export default konfigurBeklenirMi;
