/**
 * /baslat RET IZI (22 Ara 2026).
 *
 * OLCULEN OLAY: 16 Ara'da 2 mobil kullanici odeme formunu 34 kez gonderdi, o gun siparis satiri
 * dogmadi. /baslat istegi reddettiginde (alan dogrulama 400 / guvenlik dogrulamasi 403 / hiz
 * tavani 429 / saglayici 5xx) D1'e satir YAZILMAZ ve ret kodu hicbir yerde kalmiyordu: "musteri
 * hangi adimda takildi" sorusu cevaplanamadi.
 *
 * Bu modul 4xx/5xx donen /baslat cevabinin HTTP durumunu ve `hata` kodunu sunucu loguna TEK
 * satir yazar. Cevabin kendisine DOKUNMAZ (ayni Response geri doner; govde klondan okunur).
 *
 * GIZLILIK: yalniz HTTP durumu + istemciye ZATEN donen kapali-kume `hata` kodu yazilir. Kod
 * `^[a-z0-9-]{1,40}$` bicimine uymuyorsa DEGERI yazilmaz ("bicim-disi") — govdeye sizmis bir
 * musteri metni loga tasinmaz. Istek govdesi (ad/telefon/e-posta/adres) bu modulde HIC okunmaz.
 */
const KOD_BICIMI = /^[a-z0-9-]{1,40}$/;

export async function retIzi(yanit, yaz) {
  try {
    if (!yanit || !(yanit.status >= 400)) { return yanit; }
    let kod = "bilinmiyor";
    try {
      const g = await yanit.clone().json();
      if (g && typeof g.hata === "string") { kod = KOD_BICIMI.test(g.hata) ? g.hata : "bicim-disi"; }
    } catch (e) { kod = "bilinmiyor"; }
    (yaz || console.log)("baslat-ret " + JSON.stringify({ durum: yanit.status, hata: kod }));
  } catch (e) { /* iz yazilamadi: musteri akisi ETKILENMEZ */ }
  return yanit;
}
