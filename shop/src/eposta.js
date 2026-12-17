/**
 * Resend e-posta istemcisi + PRUVO siparis sablonlari (siparis yonetimi paketi, Faz 2).
 *
 * KIRMIZI CIZGILER (tools/paket-siparis-yonetimi.md):
 *  - env.RESEND_API_KEY YOKSA e-posta SESSIZCE ATLANMAZ: cagiran Telegram'a "anahtar yok"
 *    duser. E-posta HATASI ODEMEYI ASLA DUSURMEZ — gonderim ctx.waitUntil icinde, try/catch'li.
 *  - Anahtar loglara/hata metnine yazilmaz.
 *  - Metinler Turkce, sade HTML tablo. Pazarlama dili yok. "3D baski" DENMEZ ("ozel uretim").
 *  - RESEND_URL env ile ezilebilir (kabul testi mock'u; varsayilan https://api.resend.com).
 *  - 🔴 SINIF BEYANI (tuketici hukuku, 1 Agu): siparis onay metni SEPETIN SINIFINA gore
 *    yazilir. HAZIR/STOK kalemde URETIM DILI KULLANILMAZ ve 14 gunluk cayma hakki
 *    hatirlatilir; OZEL URETIMDE bugunku dil AYNEN korunur; KARMA sepette ikisi de
 *    soylenir ve hangi kalemin hangi sinifta oldugu KALEM BAZINDA gorunur.
 *    Cumleler ve sinif karari TEK KAYNAK /secenekler.js BEYAN + fizikselMi — burada
 *    TEKRARLANMAZ. Nobetci: tools/cayma-beyani-kapisi.py (BOLUM A).
 */

import "../../secenekler.js";   // yan etkili: globalThis.PRUVO_SECENEK'i kurar (tek kaynak)

const GONDEREN = "PRUVO <siparis@pruvo3d.com>";
const SITE = "https://pruvo3d.com"; // urun kalici sayfalari: SITE/urun/<id>/

/** Kurusu "1.234,56 TL" bicimine cevirir (tamsayi aritmetigi; sunucu tarafiyla ayni mantik). */
function kurusTL(kurus) {
  const k = Math.max(0, Math.floor(Number(kurus) || 0));
  const tam = Math.floor(k / 100);
  const kur = String(k % 100).padStart(2, "0");
  // binlik ayirici
  const tamMetin = String(tam).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return tamMetin + "," + kur + " TL";
}

/** HTML kacisi — musteri adi/adresi/urun basligi gibi metinler govdeye guvenle girsin. */
function kac(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

/**
 * Resend'e tek e-posta gonderir. @returns {{ok:boolean, hata?:string}}.
 * Anahtar YOKSA {ok:false, hata:"anahtar-yok"} (cagiran Telegram uyarir; istisna atmaz).
 */
export async function epostaGonder(env, kime, konu, govdeHtml) {
  if (!env.RESEND_API_KEY) { return { ok: false, hata: "anahtar-yok" }; }
  const taban = (env.RESEND_URL || "https://api.resend.com").replace(/\/$/, "");
  const c = await fetch(taban + "/emails", {
    method: "POST",
    headers: {
      "Authorization": "Bearer " + env.RESEND_API_KEY,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ from: GONDEREN, to: [kime], subject: konu, html: govdeHtml }),
  });
  if (c.status >= 200 && c.status < 300) { return { ok: true }; }
  // Anahtari ASLA log/hata metnine koyma: yalnizca HTTP kodu + Resend'in kisa hata mesaji.
  let mesaj = "";
  try { mesaj = ((await c.json()) || {}).message || ""; } catch (e) { /* JSON degil */ }
  return { ok: false, hata: "resend-" + c.status + (mesaj ? " " + mesaj.slice(0, 120) : "") };
}

// ---------------------------------------------------------------- sinif beyani

/** secenekler.js tek kaynagi. Yuklenemezse null — cagiran FAIL-CLOSED "ozel"e duser
 *  (bugunku metin), yani e-posta sablonu bir modul kazasinda beyan UYDURMAZ.
 *  Not: Worker index.js zaten ayni dosyayi import eder ve yoksa acilista PATLAR. */
function _sec() {
  const S = globalThis.PRUVO_SECENEK;
  return (S && typeof S.fizikselMi === "function") ? S : null;
}

/** Sepetin sinifi: "hazir" | "ozel" | "karma".
 *
 *  Sinif KARARI BURADA VERILMEZ — satirin `tur` alani (sepetiFiyatla'nin yazdigi POZITIF
 *  isaret) oldugu gibi secenekler.js sepetSinifi'ye verilir. Yerel bir `tur == "fiziksel"`
 *  karsilastirmasi YAZILMAZ: ikinci karar noktasi, para yoluyla beyan yolunun sessizce
 *  ayrismasi demektir. Bos sepet / modul kazasi -> "ozel" (bugunku metin, fail-closed). */
function sepetSinifi(satirlar) {
  const S = _sec();
  if (!S) { return "ozel"; }
  return S.sepetSinifi((satirlar || []).map((s) => (s || {}).tur));
}

// ---------------------------------------------------------------- sablonlar

/**
 * @param sinif  undefined -> kalem etiketi HIC basilmaz (kargo e-postasi + eski cagrilar
 *               BAYT-BAYT bugunku ciktisini korur). "ozel" -> yine basilmaz: 15.930 ozel
 *               uretim kaydinin siparis e-postasi degismez (regresyon butcesi).
 *               "hazir" / "karma" -> HER satir KENDI sinif etiketini tasir; karma sepet
 *               tek cumleye INDIRGENMEZ, musteri hangi kalemin hangi sinifta oldugunu
 *               kalemin kendi satirinda gorur.
 */
function satirTablosu(satirlar, sinif) {
  const S = _sec();
  const etiketBas = (sinif === "hazir" || sinif === "karma") && !!S;
  const govde = (satirlar || []).map((s) => {
    const sinifEtiketi = etiketBas
      ? "<br><small style='color:#6b7280'>" + kac(S.satirBeyani(s && s.tur)) + "</small>"
      : "";
    const detay = (s.parametre_detay ? "<br><small>" + kac(s.parametre_detay) + "</small>" : "") +
      // Boy/varyant secimi (S/M/L, Sol/Sag) — uretim bilgisi, musteri de gorsun.
      // Satir adi: urunun D1 boy_etiketi'si ("Taraf", Worker satira yazar) ya da "Seçenek".
      (s.boy_etiket ? "<br><small>" + kac(s.boy_baslik || "Seçenek") + ": " +
        kac(s.boy_etiket) + "</small>" : "");
    const renk = s.renk_ozel || s.renk || "";
    const baslikMetin = kac(s.baslik);
    // Baslik urunun kalici sayfasina link (id varsa) — mail istemcisi resmi engellese de link
    // her zaman calisir (img'ye bagimli degil). id/baslik kac() ile kacisli (XSS yok).
    // Fotograftan ozel uretim kalemi katalog DISIDIR (/urun/<id>/ sayfasi yok) -> link YOK.
    const baslikHtml = s.id && !s.foto_is
      ? "<a href='" + SITE + "/urun/" + kac(s.id) + "/' " +
        "style='color:#12294d;text-decoration:none'>" + baslikMetin + "</a>"
      : baslikMetin;
    // Kapak resmi VARSA kucuk thumbnail (gorseller[0]); YOKSA hic img basma (eski siparislerde
    // gorsel yok — zarifce link'le devam). src/alt kac() ile kacisli.
    const resim = s.gorsel
      ? "<img src='" + kac(s.gorsel) + "' width='56' alt='" + baslikMetin + "' " +
        "style='max-width:56px;border-radius:6px;vertical-align:middle;margin-right:8px'>"
      : "";
    return "<tr>" +
      "<td style='padding:6px 8px;border-bottom:1px solid #e5e7eb'>" +
        resim + baslikHtml + detay + sinifEtiketi + "</td>" +
      // MALZEME / RENK hucresi = BEYAN. Karar bu dosyada VERILMEZ: shop/src/index.js
      // sepetiFiyatla fiziksel urunde (hazir ticari mal) bu alanlari BOS yazar; burasi yalniz
      // bos hali bicimlendirir — "ASA / " ya da " / turuncu" gibi yarim beyan basilmaz,
      // beyan hic yoksa "—" konur (bir boya kutusu icin dogru olan budur).
      "<td style='padding:6px 8px;border-bottom:1px solid #e5e7eb'>" +
        ((s.malzeme && renk) ? kac(s.malzeme) + " / " + kac(renk)
                             : (kac(s.malzeme || renk) || "—")) + "</td>" +
      "<td style='padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:center'>" +
        kac(s.adet) + "</td>" +
      "<td style='padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:right'>" +
        kurusTL(s.tutar_kurus) + "</td>" +
      "</tr>";
  }).join("");
  return "<table style='border-collapse:collapse;width:100%;font-size:14px'>" +
    "<thead><tr style='background:#12294d;color:#fff'>" +
    "<th style='padding:6px 8px;text-align:left'>Ürün</th>" +
    "<th style='padding:6px 8px;text-align:left'>Malzeme / Renk</th>" +
    "<th style='padding:6px 8px'>Adet</th>" +
    "<th style='padding:6px 8px;text-align:right'>Tutar</th>" +
    "</tr></thead><tbody>" + govde + "</tbody></table>";
}

function cerceve(baslikMetin, icerik) {
  return "<div style='font-family:Arial,Helvetica,sans-serif;color:#1f2937;max-width:640px;" +
    "margin:0 auto'>" +
    "<h2 style='color:#12294d;margin:0 0 4px'>PRUVO</h2>" +
    // Okan 14 Eki 12:5x: sehir satiri ve WhatsApp kapanis satiri e-postadan CIKTI.
    "<p style='color:#6b7280;margin:0 0 16px;font-size:13px'>Endüstriyel Parça Üretimi</p>" +
    "<h3 style='color:#12294d'>" + kac(baslikMetin) + "</h3>" +
    icerik +
    "</div>";
}

/**
 * OKAN (satici) KOPYASI foto kalem blogu (Okan 13 Eki 21:0x): is_no · tur · olcu · cesit/alt tur · renk/malzeme ·
 * "Nasil olsun?" notu · onizleme gorseli LINKI (panel ucu; gorsel GOMULMEZ, anahtar URL'de YOK) · onay yonergesi ·
 * cift zincir notu. Bilgi foto.js saticiFotoBilgileri'nden gelir; tum metin kac() ile kacisli.
 * 🔴 Musteri kopyasina BASILMAZ (cagiran satici=true degilse bos doner).
 */
function saticiFotoBlogu(fotoBilgi, onaySatiri = true) {
  const satir = (ad, deger) => "<tr><td style='padding:2px 12px 2px 0;color:#6b7280'>" + kac(ad) + "</td><td>" +
    deger + "</td></tr>";
  return fotoBilgi.map((b) => {
    const cesit = [b.cesit, b.alt_tur].filter(Boolean).join(" / ");
    const malzemeRenk = [b.malzeme, b.renk].filter(Boolean).join(" / ");
    const onay = b.onay_gerekli
      ? "<p style='margin:6px 0;font-size:13px'><b>Onay:</b> 3D üretim Okan onayı olmadan BAŞLAMAZ. " +
        kac(b.onay_yonergesi || "") + " — gövde: {siparis_no, kalem: " + kac(b.kalem) + ", okan_onay: true}.</p>"
      : "<p style='margin:6px 0;font-size:13px'>Bu kalem üreteç kolunda (sağlayıcı kredisi yok, onay gerekmez).</p>";
    return "<div style='margin-top:12px;padding:10px;border:1px solid #12294d;border-radius:6px;font-size:14px'>" +
      "<b>📸 Fotoğraftan üretim — kalem " + kac(b.kalem) + "</b>" +
      (b.ornek_no ? "<p style='background:#fee2e2;padding:6px;border-radius:4px;margin:6px 0'>⚠️ " +
        kac(b.cift_zincir_notu || "") + "</p>" : "") +
      "<table style='margin-top:6px;font-size:14px'>" +
      satir("İş no", "<code>" + kac(b.is_no) + "</code>") +
      satir("Tür", kac(b.tur)) +
      satir("Ölçü", kac(b.olcu_mm) + " mm") +
      satir("Çeşit / alt tür", kac(cesit || "—")) +
      satir("Renk / malzeme", kac(malzemeRenk || "—")) +
      satir("Nasıl olsun?", "<span style='white-space:pre-wrap'>" + kac(b.uretim_notu || "—") + "</span>") +
      satir("Önizleme", "<a href='" + kac(b.gorsel) + "' style='color:#12294d'>önizleme görseli (panel girişi gerekir)</a>") +
      "</table>" +
      (b.okunamadi ? "<p style='color:#b91c1c;font-size:13px'>Önizleme kaydı okunamadı — panelden bakın.</p>" : "") +
      (onaySatiri ? onay : "") + "</div>";
  }).join("");
}

/**
 * OKAN ONAY BILDIRIMI (Okan Telegram KULLANMIYOR, 13 Eki): foto.js onayBekleyenNobeti'nin uc olayi —
 * "acildi" (satir onay-bekliyor) · "hatirlatma" (48/66 sa) · "sure-doldu" (70 sa asildi, is 'elle'de).
 * Alici YALNIZ env.BILDIRIM_EPOSTA (cagiran foto.js); musteri kopyasi YOKTUR. Govde saticiFotoBlogu ile ayni
 * kalem bilgisi (is_no · tur · olcu · cesit · renk/malzeme · "Nasil olsun?" · onizleme linki) + KALAN SURE.
 * @param bilgi foto.js saticiFotoBilgileri kalem kaydi (+ siparis_no) · @param kalanSaat 70 sa sinirina kalan
 * @returns {{konu:string, html:string}}
 */
export function onayBildirimiEpostasi(olay, bilgi, kalanSaat, yasSaat, sinirSaat) {
  const ref = String(bilgi.siparis_no) + "/" + String(bilgi.kalem);
  const p = (ic) => "<p style='margin:8px 0;font-size:14px'>" + ic + "</p>";
  let konu, baslik, giris;
  if (olay === "sure-doldu") {
    konu = "3D üretim onay süresi doldu: " + ref + " — iş elle kuyruğunda";
    baslik = "Onay süresi doldu — iş elle kuyruğuna düştü";
    giris = p("Önizleme " + kac(sinirSaat) + " saat sınırını geçti; kalem onaylanmadığı için <b>elle bakılacak</b> " +
      "kuyruğuna düştü (panel → Siparişler → Elle bakılacak). Onay ucu artık 409 döner.");
  } else {
    const hatirlatma = olay === "hatirlatma";
    konu = (hatirlatma ? "Hatırlatma (" + Math.floor(yasSaat) + " sa): " : "") + "3D üretim onayı bekliyor: " + ref;
    baslik = hatirlatma ? "Hatırlatma — 3D üretim onayı bekliyor" : "3D üretim onayı bekliyor";
    giris = p("Ödenen siparişin fotoğraftan üretim kalemi <b>Okan onayı</b> bekliyor; 3D üretim onaysız BAŞLAMAZ.") +
      p("<b>Kalan süre:</b> " + kac(Math.max(0, Math.floor(kalanSaat))) + " sa (önizleme " + kac(sinirSaat) +
        " saatte düşer; süre dolarsa iş elle kuyruğuna geçer).");
  }
  const html = "<div style='font-family:Arial,Helvetica,sans-serif;color:#1f2937;max-width:640px;margin:0 auto'>" +
    "<h2 style='color:#12294d;margin:0 0 4px'>PRUVO</h2>" +
    "<h3 style='color:#12294d'>" + kac(baslik) + " — " + kac(ref) + "</h3>" + giris +
    saticiFotoBlogu([bilgi], olay !== "sure-doldu") + "</div>";
  return { konu, html };
}

/**
 * Siparis onay e-postasi govdesi (tetik 1: odendi / havale-bekliyor).
 * @param dokum {tutarKurus, kargoKurus, kdvKurus, tahsilatKurus}
 * @param fotoBilgi YALNIZ satici kopyasinda okunur (foto.js saticiFotoBilgileri); musteri kopyasi bayt-ayni.
 */
export function onayEpostasiHtml(siparis, satirlar, dokum, havale, satici = false, fotoBilgi = null) {
  const dokumTablo = "<table style='margin-top:12px;font-size:14px'>" +
    "<tr><td style='padding:2px 12px 2px 0'>Ara toplam</td><td style='text-align:right'>" +
      kurusTL(dokum.tutarKurus) + "</td></tr>" +
    "<tr><td style='padding:2px 12px 2px 0'>Gönderim</td><td style='text-align:right'>" +
      (dokum.kargoKurus > 0 ? kurusTL(dokum.kargoKurus) : "Bedava") + "</td></tr>" +
    "<tr><td style='padding:2px 12px 2px 0'><b>Genel toplam</b></td>" +
      "<td style='text-align:right'><b>" + kurusTL(dokum.tahsilatKurus) + "</b></td></tr>" +
    "<tr><td style='padding:2px 12px 2px 0;color:#6b7280'>KDV (%20 dahil)</td>" +
      "<td style='text-align:right;color:#6b7280'>" + kurusTL(dokum.kdvKurus) + "</td></tr>" +
    "</table>";
  // 🔴 SINIF BEYANI: metin sepetin sinifina gore secilir. TEK KAYNAK secenekler.js BEYAN;
  // "ozel" kolu bugunku iki cumleyi AYNEN verir -> 15.930 ozel uretim kaydinda regresyon 0.
  // Cerceve/renk kutusu DEGISMEZ, yalnizca cumle sinifa gore gelir.
  const S = _sec();
  const sinif = sepetSinifi(satirlar);
  const durumMetni = S ? S.epostaDurumBeyani(sinif, !!havale)
                       : (havale ? "Siparişiniz alındı. Havale/EFT ödemeniz hesabımıza "
                                   + "geçtiğinde üretime başlanır."
                                 : "Ödemeniz alındı, siparişiniz onaylandı. Ürünleriniz "
                                   + "özel olarak üretilip gönderilecektir.");
  const durumNot = havale
    ? "<p style='background:#fef9c3;padding:10px;border-radius:6px'>" + kac(durumMetni) + "</p>"
    : "<p style='background:#dcfce7;padding:10px;border-radius:6px'>" + kac(durumMetni) + "</p>";
  // Cayma hatirlatmasi: OZEL sepette BOS doner (sozlesmenin hukmu degismiyor, bugunku
  // e-posta bayt-bayt korunuyor). HAZIR/KARMA sepette 14 gunluk hak yazili hale gelir.
  // ⚠️ Iade kargo bedelinin kime ait oldugu Okan'a soruldu, cevap BEKLENIYOR -> o cumle
  //    BURAYA YAZILMAZ; yeri secenekler.js BEYAN.IADE_KARGO_YER'dir ve BOS durur.
  const caymaMetni = S ? S.caymaBeyani(sinif) : "";
  const caymaNot = caymaMetni
    ? "<p style='font-size:13px;color:#374151;margin:8px 0'>" + kac(caymaMetni) + "</p>"
    : "";
  const musteriNotu = satici && siparis.musteri_notu
    ? "<p style='margin-top:12px;font-size:14px;white-space:pre-wrap'><b>Müşteri notu:</b><br>" +
      kac(siparis.musteri_notu) + "</p>"
    : "";
  const icerik =
    "<p>Sipariş numaranız: <b>" + kac(siparis.siparis_no) + "</b></p>" +
    durumNot +
    caymaNot +
    satirTablosu(satirlar, sinif) +
    dokumTablo +
    musteriNotu +
    (satici && Array.isArray(fotoBilgi) && fotoBilgi.length ? saticiFotoBlogu(fotoBilgi) : "") +
    "<p style='margin-top:12px;font-size:14px'><b>Teslimat adresi:</b><br>" +
    kac(siparis.musteri_ad) + "<br>" + kac(siparis.musteri_adres) + "</p>";
  return cerceve("Sipariş Onayı", icerik);
}

/** Kargo e-postasi govdesi (tetik 2: /yonet/kargo). */
export function kargoEpostasiHtml(siparis, satirlar, firma, kod) {
  const icerik =
    "<p>Sipariş numaranız: <b>" + kac(siparis.siparis_no) + "</b></p>" +
    "<p style='background:#dbeafe;padding:10px;border-radius:6px'>Siparişiniz kargoya verildi.</p>" +
    "<table style='margin:12px 0;font-size:15px'>" +
    "<tr><td style='padding:4px 16px 4px 0'>Kargo firması</td><td><b>" + kac(firma) + "</b></td></tr>" +
    "<tr><td style='padding:4px 16px 4px 0'>Takip kodu</td><td><b>" + kac(kod) + "</b></td></tr>" +
    "</table>" +
    satirTablosu(satirlar);
  return cerceve("Siparişiniz Kargoda", icerik);
}

/**
 * Bir siparis olayinin TUM e-postalarini (musteri + satici kopyasi) gonderir; anahtar yoksa
 * veya gonderim patlarsa Telegram'a uyarir, ASLA istisna sizdirmaz (cagiran ctx.waitUntil'a
 * sarar). @param olaylar [{kime, konu, html, etiket}]
 */
export async function epostaAkisi(env, telegram, siparisNo, olaylar) {
  // E-posta kanalinin KENDI hatasi: ikinci e-posta DENENMEZ (dongu yok); Telegram satiri + panel kaydi.
  try {
    if (!env.RESEND_API_KEY) {
      await bildirimHatasiYaz(env, "siparis " + siparisNo, "anahtar-yok");
      await telegram(env, "⚠️ PRUVO e-posta gönderilemedi (anahtar yok) — " + siparisNo +
        " (RESEND_API_KEY tanımlı değil; sipariş akışı etkilenmedi)");
      return;
    }
    for (const o of olaylar) {
      const r = await epostaGonder(env, o.kime, o.konu, o.html);
      if (!r.ok) {
        await bildirimHatasiYaz(env, "siparis " + siparisNo + " (" + (o.etiket || "alici") + ")", r.hata);
        await telegram(env, "⚠️ PRUVO e-posta hatası — " + siparisNo + " (" +
          (o.etiket || o.kime) + "): " + r.hata);
      }
    }
  } catch (e) {
    await bildirimHatasiYaz(env, "siparis " + siparisNo, "istisna " + String((e && e.message) || e));
    await telegram(env, "⚠️ PRUVO e-posta istisnası — " + siparisNo +
      " (sipariş akışı etkilenmedi)");
  }
}

/**
 * OKAN BILDIRIM SINIFI (13 Eki 2026 — Okan Telegram KULLANMIYOR). Tek yardimci:
 *  - Telegram satiri AYNEN gider (log); `telegram` fonksiyon degilse atlanir.
 *  - sinif EYLEM/GOZ -> ayni metin YALNIZ env.BILDIRIM_EPOSTA'ya e-posta ("[PRUVO EYLEM] …"/"[PRUVO GÖZ] …",
 *    govde HTML kacisli). BILGI (ya da bilinmeyen sinif) -> yalniz Telegram.
 *  - Ayni `anahtar` icin e-posta TEKRARI YOK: foto_ayar[OKAN_BILDIRIM_ONEK + anahtar] = 'gonderildi'
 *    (sema DEGISMEZ). Isaret YALNIZ basarili gonderimde yazilir -> basarisiz olay bir sonraki tetikte yeniden denenir.
 *  - Hata ASLA firlatilmaz; e-posta hatasi ikinci bildirim DENEMEZ (dongu yok): yalniz BILDIRIM_HATA_ANAHTARI
 *    kaydi (panel /yonet/foto-ozet `bildirim_son_hata`) + log. Donus: e-posta gitti mi (onceden gittiyse de true).
 */
export const OKAN_BILDIRIM_ONEK = "okan_bildirim:";
export const BILDIRIM_HATA_ANAHTARI = "bildirim_son_hata";
const SINIF_KONU = Object.freeze({ EYLEM: "[PRUVO EYLEM] ", GOZ: "[PRUVO GÖZ] " });

export async function okanaBildir(env, telegram, sinif, konu, metin, anahtar) {
  if (typeof telegram === "function") {
    try { await telegram(env, metin); } catch (e) {
      console.error("OKAN_BILDIRIM_TELEGRAM_HATA " + anahtar + " " + ((e && e.message) || e));
    }
  }
  const onek = Object.prototype.hasOwnProperty.call(SINIF_KONU, sinif) ? SINIF_KONU[sinif] : "";
  if (!onek) { return false; }
  const isaret = OKAN_BILDIRIM_ONEK + String(anahtar || "");
  let r;
  try {
    const once = anahtar ? await ayarIsaretOku(env, isaret) : null;
    if (once && once.deger === "gonderildi") { return true; }
    r = env.BILDIRIM_EPOSTA ? await epostaGonder(env, env.BILDIRIM_EPOSTA, onek + konu,
      "<div style='font-family:Arial,Helvetica,sans-serif;color:#1f2937'><h3 style='color:#12294d'>" + kac(onek + konu) +
      "</h3><p style='white-space:pre-wrap'>" + kac(metin) + "</p></div>")
      : { ok: false, hata: "alici-yok (BILDIRIM_EPOSTA tanimli degil)" };
  } catch (e) {
    r = { ok: false, hata: "istisna " + String((e && e.message) || e).slice(0, 120) };
  }
  if (r.ok) {
    if (anahtar) {
      try { await ayarIsaretYaz(env, isaret, "gonderildi"); } catch (e) {
        console.error("OKAN_BILDIRIM_ISARET_HATA " + isaret + " " + ((e && e.message) || e));
      }
    }
    console.log("OKAN_BILDIRIM " + sinif + " " + isaret);
    return true;
  }
  console.error("OKAN_BILDIRIM_HATA " + isaret + " " + r.hata);
  await bildirimHatasiYaz(env, "okan-bildirim " + String(anahtar || ""), r.hata);
  return false;
}

/** E-posta kanalinin SON hatasi -> foto_ayar[BILDIRIM_HATA_ANAHTARI] (panel okur). Hata ASLA firlatmaz, bildirim YOK. */
export async function bildirimHatasiYaz(env, kaynak, hata) {
  try {
    await ayarIsaretYaz(env, BILDIRIM_HATA_ANAHTARI, JSON.stringify({
      kaynak: String(kaynak || "").slice(0, 120), hata: String(hata || "").slice(0, 200),
      zaman: new Date().toISOString() }));
  } catch (e) {
    console.error("BILDIRIM_HATA_KAYDI_YAZILAMADI " + ((e && e.message) || e));
  }
}

async function ayarIsaretOku(env, anahtar) {
  try {
    return await env.KATALOG.prepare("SELECT deger, guncel FROM foto_ayar WHERE anahtar = ?").bind(anahtar).first();
  } catch (e) {
    console.error("OKAN_BILDIRIM_ISARET_OKUNAMADI " + anahtar + " " + ((e && e.message) || e));
    return null;
  }
}

async function ayarIsaretYaz(env, anahtar, deger) {
  await env.KATALOG.prepare(
    "INSERT INTO foto_ayar (anahtar, deger, guncel) VALUES (?, ?, ?)" +
    " ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger, guncel = excluded.guncel"
  ).bind(anahtar, String(deger), Date.now()).run();
}
