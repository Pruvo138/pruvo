#!/usr/bin/env node
/* KABUL TESTI — ANA SAYFA <main> DUZEN SIRASI (isletme karari, 5 Eyl:
 * "skan stil ve olcuye ozel bannerlarini eski yerine koy").
 *
 * NE OLCER: index.html'de `<main>`in UST DUZEY cocuklarinin SIRASINI. Banner satiri
 * (`#bannerRow`) `<main>`in ILK cocugu olmali, kategori panelleri (`#katPanels`) ondan
 * SONRA gelmeli.
 *
 * NEDEN GEREKLI: banner satiri BIR KEZ sessizce yer degistirdi. Foto-slider sokulup
 * `#katPanels` eklenirken (`63a48f7a^` -> `ebdfb059`) `#bannerRow` panellerin ALTINA
 * itildi; sayfa CALISIYORDU, hicbir test DOM SIRASINI olcmuyordu, kimse fark etmedi.
 * Olculen sessiz-hata sinifi: "her oge var, her oge calisiyor, SIRA yanlis, alarm YOK".
 *
 * 🔴 LCP KOLU: banner gorselleri gorus alaninin EN USTUNDE. `#bannerRow` icindeki hicbir
 * gorsel `fetchpriority="high"` TASIYAMAZ — tasirsa LCP bandini yer
 * ([[lazy-fetchpriority-gorus-alanindaki-gizli-gorseli-agdan-cikarmaz]]). Bu, tasima
 * anindaki "once == sonra" karsilastirmasinin KALICI karsiligidir: diff bir kez olculur,
 * bu kol her kosumda olcer.
 *
 * MUTANT kolu ayni kosumda: banner satiri panellerin ALTINA alininca D1 KIRMIZI yanmali.
 * Mutant YALNIZ bellekteki metin kopyasinda uygulanir — repo dosyasi ACILMAZ.
 *
 * Kullanim: node tools/ana-sayfa-duzen-test.js     · Cikis: 0 gecti, 1 kaldi.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const KOK = path.dirname(__dirname);
const INDEX = path.join(KOK, 'index.html');
const html = fs.readFileSync(INDEX, 'utf8');

const FAILS = [];
function kontrol(ad, kosul, detay) {
  console.log((kosul ? '  GECTI ' : '  KALDI ') + ad
              + (kosul || detay === undefined ? '' : ' — ' + JSON.stringify(detay)));
  if (!kosul) FAILS.push(ad);
}
function bildir(ad, deger) { console.log('  RAPOR ' + ad + ' = ' + deger); }

/* `<main>`in UST DUZEY cocuklari — DERINLIK SAYIMIYLA bulunur, GIRINTIYLE DEGIL.
   🔴 Girinti ekseni bu belgede seviye AYIRMIYOR: `#bannerRow`un icindeki `<a id="jenBanner">`
   ve `<a id="skanBanner">` de iki bosluk girintili yazilmis. Ilk surum girintiye
   guveniyordu ve `jenBanner`i `<main>`in ikinci cocugu SANDI — kol, olcmek istedigi
   seviyeyi degil METIN BICIMINI olcuyordu. Simdi yalnizca kap etiketleri (div/a/section)
   sayilarak gercek derinlik tutuluyor; derinlik 1'deki id'ler DONER. */
function mainCocuklari(metin) {
  const bas = metin.indexOf('<main>');
  if (bas === -1) { console.error('FAIL: <main> YOK'); process.exit(1); }
  const son = metin.indexOf('</main>', bas);
  if (son === -1) { console.error('FAIL: </main> YOK'); process.exit(1); }
  const govde = metin.slice(bas + '<main>'.length, son);
  const out = [];
  let derinlik = 0;
  const re = /<(\/?)(div|a|section|aside|nav)\b([^>]*)>/g;
  let m;
  while ((m = re.exec(govde)) !== null) {
    if (m[1] === '/') { derinlik = Math.max(0, derinlik - 1); continue; }
    if (derinlik === 0) {
      const kimlik = /\bid="([^"]+)"/.exec(m[3]);
      out.push(kimlik ? kimlik[1] : '(id-siz ' + m[2] + ')');
    }
    derinlik++;
  }
  return out;
}

/* D0b FIKSTURU — TARAMA EKSENI: derinlik mi, girinti mi?
   Burada olculen sey SAYFA DEGIL, `mainCocuklari`nin KENDISIDIR. Fikstur, girintinin ve
   derinligin BILEREK CELISTIGI bir <main> kurar: `ic1` nested'dir ama ust duzeyle AYNI
   iki bosluk girintiye sahiptir.
     derinlik sayan tarama -> ["ust1","ust2"]      (DOGRU)
     girintiye guvenen tarama -> ["ust1","ic1","ust2"]  (YANLIS)
   OLDUREN DEGISIKLIK (kol bunun icin var): `mainCocuklari` girinti eksenine GERI DONERSE
   bu kol KIRMIZI yanar.
   🔴 NEDEN D2 YETMEZ (kol neden totoloji degil): D2 bugun ayni hatayi yakalar, ama YALNIZCA
   `#jenBanner` BUGUN iki bosluk girintili oldugu icin — yani tesadufen. Biri jenBanner'i
   dort bosluga cekerse girinti-tabanli bir tarama D2'yi de YESIL yakar ve eksen SESSIZCE
   korlesir. D0b o belirsizligi tesadufe birakmaz, SENTETIK olarak kurar. */
const D0B_FIKSTUR = '<main>\n'
  + '  <div id="ust1">\n'
  + '  <div id="ic1"></div>\n'
  + '  </div>\n'
  + '  <div id="ust2"></div>\n'
  + '</main>';

console.log('=== ANA SAYFA <main> DUZEN SIRASI (kok: ' + KOK + ')');

const cocuk = mainCocuklari(html);
console.log('\n[D] SIRA');
bildir('D0-r <main> ust duzey cocuklari', cocuk.join(' -> ') || '(BOS)');
kontrol('D0 tarama CANLI: <main> ust duzey cocugu bulundu (bos liste = girinti ekseni '
        + 'kirilmis, D1 tautolojik yesil yanardi)', cocuk.length >= 2, cocuk);

const d0b = mainCocuklari(D0B_FIKSTUR);
bildir('D0b-r celisen fiksturde tarama', (d0b.join(' -> ') || '(BOS)'));
kontrol('D0b tarama DERINLIK ekseninde: fiksturde nested `ic1` ust duzeyle AYNI girintide '
        + 'olmasina ragmen listeye GIRMEDI — girinti eksenine donulurse KIRMIZI',
        d0b.length === 2 && d0b[0] === 'ust1' && d0b[1] === 'ust2', d0b);

/* 22 Ara 2026 (Okan): iki ana sayfa karti ("Olcune ozel parca tasarla" + "Resimden figur
 * uret"), foto uretim bolumu ve resimden-uretim ara sayfasi SILINDI. <main>in ilk cocugu artik
 * kategori vitrini (#katPanels). Eski banner/foto yuzeyleri HICBIR bicimde donmemeli. */
kontrol('D1 <main>in ILK cocugu #katPanels (iki kart + foto bolumu silindi)', cocuk[0] === 'katPanels', cocuk[0]);
kontrol('D2 <main> cocuklari arasinda bannerRow/fotoUretim YOK',
        cocuk.indexOf('bannerRow') === -1 && cocuk.indexOf('fotoUretim') === -1, cocuk.join(' -> '));

console.log('\n[E] SILINEN KART YUZEYLERI — kaynakta 0');
['bannerRow', 'jenBanner', 'fotoBanner', 'id="fotoUretim"', 'resimdenSayfaBas', 'jen-banner',
 'foto-banner', 'foto-uretim.js', 'foto-uretim-veri.js', 'Ölçüne özel parça tasarla',
 'Resimden figür üret'].forEach(function (jeton, k) {
  kontrol('E' + (k + 1) + ' index.html icinde "' + jeton + '" 0', html.indexOf(jeton) === -1,
          html.split(jeton).length - 1);
});

console.log('\n[F] renderGrid kategori paneli KOLU — yalniz ana sayfa gorunumunde');
kontrol('F1 renderGrid #katPanels display kolunu tasiyor (panel yalniz ana sayfada)',
        /getElementById\("katPanels"\)[\s\S]{0,200}?anaGorunum/.test(html), null);

console.log('\n[R] SILINEN ADRESLER ANA SAYFAYA DUSER (?kategori=Ölçüye Özel Üretim, ?sayfa=resimden-uretim, #fotoUretim)');
/* Her iddia icin bir MUTANT (bellekteki metin kopyasi) vardir — mutant iddiayi KIRMIZIya
 * dusurmezse olcum tasidir. Repo dosyasi ACILMAZ. */
function kaldirilanIddialari(h){
  var i = {};
  var f = jsFonksiyon(h, 'applyUrlParams') || '';
  i.R1_kategori = /kat === "Ölçüye Özel Üretim"[\s\S]{0,120}params\.delete\("kategori"\)/.test(f);
  i.R2_sayfa = /params\.get\("sayfa"\) === "resimden-uretim"[\s\S]{0,80}params\.delete\("sayfa"\)/.test(f);
  i.R3_hash = /location\.hash === "#fotoUretim"/.test(f);
  i.R4_adresTemizle = /history\.replaceState\(null, "", location\.pathname/.test(f);
  i.R5_aliasBos = /var KATEGORI_ALIAS = \{\};/.test(h) && /var KATEGORI_GORUNUR = \{\};/.test(h);
  return i;
}
var temelIddia = kaldirilanIddialari(html);
Object.keys(temelIddia).forEach(function(ad){
  kontrol('R ' + ad + ' (temel sayfada dogrulanir)', temelIddia[ad], temelIddia[ad]);
});
var mutantlar = [
  ['MR1 kategori kolu silindi', html.replace('if(kat === "Ölçüye Özel Üretim"){', 'if(false){'), 'R1_kategori'],
  ['MR2 sayfa kolu silindi', html.replace('if(params.get("sayfa") === "resimden-uretim"){', 'if(false){'), 'R2_sayfa'],
  ['MR3 hash kolu silindi', html.replace('if(location.hash === "#fotoUretim"){', 'if(false){'), 'R3_hash'],
  ['MR4 adres cubugu temizlenmiyor', html.replace('history.replaceState(null, "", location.pathname + (temizQ', 'history.noop(null, "", location.pathname + (temizQ'), 'R4_adresTemizle'],
  ['MR5 alias eslemesi geri geldi', html.replace('var KATEGORI_ALIAS = {};', 'var KATEGORI_ALIAS = {"Ölçüye Özel Üretim":"Jeneratör"};'), 'R5_aliasBos'],
];
mutantlar.forEach(function(m){
  var uygulandi = m[1] !== html;
  kontrol('R-MUTANT ' + m[0] + ' — KURULABILDI', uygulandi, null);
  if(!uygulandi){ return; }
  var sonuc = kaldirilanIddialari(m[1]);
  kontrol('R-MUTANT ' + m[0] + ' -> ' + m[2] + ' KIRMIZI yanar', sonuc[m[2]] === false, sonuc[m[2]]);
});

console.log('\n[S] ESKI "?kategori=Figür" / "?kategori=Skan Art" -> Dekorasyon › Heykel ve Figür (9 Ara 2026)');
/* 9 Ara 2026 (Okan): "Figür" ana kategorisi SILINDI, urunleri Dekorasyon › "Heykel ve Figür"de.
 * "Skan Art" 31 Eki'den beri Figür'u aciyordu. Iki eski baglanti da KIRILMAMALI: ikisi de
 * Dekorasyon kategorisini + "Heykel ve Figür" altkategorisini acmali (sari seri DEGIL).
 * Bu kol DAVRANIS olcer: index.html'deki applyUrlParams GERCEKTEN calistirilir (node:vm
 * sahte alan: location/history/URLSearchParams). Salt metin grep'i TEK BASINA totoloji olurdu —
 * bu yuzden MUTANT kolu var.
 * 🔴 KATEGORI_ALIAS'A "Figür"/"Skan Art" EKLENMEZ: o harita `seri=true` (SARI SERI) kurar ve
 * altkategori tasimaz. Eklenirse mutant kolu (MS2) iddiayi KIRMIZIya dusurur.
 * Mutantlar YALNIZ bellekteki metin kopyasinda uygulanir — repo dosyasi ACILMAZ. */

/* `function <ad>(...){...}` govdesini SUSLU PARANTEZ SAYARAK ayikla (regex degil). */
function jsFonksiyon(metin, ad) {
  const m = new RegExp('function\\s+' + ad + '\\s*\\(').exec(metin);
  if (!m) { return null; }
  const i = metin.indexOf('{', m.index + m[0].length);
  if (i === -1) { return null; }
  let derinlik = 0;
  for (let k = i; k < metin.length; k++) {
    if (metin[k] === '{') { derinlik++; }
    else if (metin[k] === '}') {
      derinlik--;
      if (derinlik === 0) { return metin.slice(m.index, k + 1); }
    }
  }
  return null;
}

/* index.html'deki `var <ad> = <literal>` degerini literal olarak al (JSON olarak cozulur). */
function htmlSabit(h, ad) {
  const m = new RegExp('var\\s+' + ad + '\\s*=\\s*(\\[[^\\]]*\\]|\\{[^}]*\\}|"[^"]*")\\s*;').exec(h);
  return m ? m[1] : null;
}

/* applyUrlParams/syncUrl'un calistigi SAHTE ALAN. markaKatla yalnizca `marka` parametresi
   varken cagrilir — bu kol `kategori` parametresini olcer, o yol kimlik degildir. */
function sahaAlan(h) {
  const alan = {
    URLSearchParams: URLSearchParams,
    location: { hash: '', search: '', pathname: '/',
                replace: function () { throw new Error('beklenmedik yonlendirme'); } },
    history: { replaceState: function (a, b, c) { this.url = c; } },
    PRUVO_ATIF: { urlKorunan: function () { return []; } },
    activeCat: 'Tümü', activeSeri: false, activeAlt: 'Tümü', activeBrand: 'Tümü',
    activeModel: 'Tümü', query: '', searchEl: { value: '' }, clearEl: { className: '' },
    aktifSayfa: '', markaKatla: function (x) { return x; }
  };
  ['CATEGORIES', 'GIZLI_KATEGORILER', 'KATEGORI_ALIAS', 'ESKI_KATEGORI_YONU', 'KATEGORI_GORUNUR']
    .forEach(function (ad) {
      const ham = htmlSabit(h, ad);
      if (ham === null) { throw new Error('sabit bulunamadi: ' + ad); }
      alan[ad] = JSON.parse(ham);
    });
  return alan;
}

function fonksiyonlariYukle(alan, h, adlar) {
  const kaynak = adlar.map(function (ad) {
    const src = jsFonksiyon(h, ad);
    if (!src) { throw new Error('fonksiyon bulunamadi: ' + ad); }
    return src;
  }).join('\n');
  vm.createContext(alan);
  vm.runInContext(kaynak, alan);
  return alan;
}

/* Canli sayfa davranisi: verilen sorgu dizesiyle applyUrlParams calisir, activeCat/activeAlt/
   activeSeri okunur. Hata olursa null doner (harness kirildi = iddia KIRMIZI, sessiz gecmez). */
function kategoriAktif(h, search) {
  try {
    const alan = fonksiyonlariYukle(sahaAlan(h), h, ['applyUrlParams']);
    alan.location.search = search;
    alan.applyUrlParams();
    return { kat: alan.activeCat, alt: alan.activeAlt, seri: alan.activeSeri, hata: null };
  } catch (e) {
    return { kat: null, alt: null, seri: null, hata: String((e && e.message) || e) };
  }
}

/* syncUrl'in YAZDIGI adres (adres cubugu yeni kategori+altkategori demeli, eski adi geri yazmamali). */
function syncUrlYaz(h, search) {
  const alan = fonksiyonlariYukle(sahaAlan(h), h,
    ['applyUrlParams', 'aktifKategoriEtiketi', 'gorunurKategori', 'syncUrl']);
  alan.location.search = search;
  alan.applyUrlParams();
  alan.syncUrl();
  return alan.history.url;
}

const HEDEF_KAT = 'Dekorasyon';
const HEDEF_ALT = 'Heykel ve Figür';
function hedefte(c) {
  return c.hata === null && c.kat === HEDEF_KAT && c.alt === HEDEF_ALT && c.seri === false;
}

/* S kolunun iddialari — h metni UZERINDE yeniden calistirilabilir (mutant kollari icin). */
function sIddialari(h) {
  const i = {};
  const yonKolIdx = h.indexOf('hasOwnProperty.call(ESKI_KATEGORI_YONU, kat)');
  const aliasKolIdx = h.indexOf('hasOwnProperty.call(KATEGORI_ALIAS, kat)');
  i.S1_yonKoluTEK = (h.match(/hasOwnProperty\.call\(ESKI_KATEGORI_YONU, kat\)/g) || []).length === 1;
  i.S2_sira = yonKolIdx !== -1 && aliasKolIdx !== -1 && yonKolIdx < aliasKolIdx;
  const harita = JSON.parse(htmlSabit(h, 'KATEGORI_ALIAS'));
  i.S3_haritadaYOK = !Object.prototype.hasOwnProperty.call(harita, 'Skan Art') &&
    !Object.prototype.hasOwnProperty.call(harita, 'Figür');
  const cat = JSON.parse(htmlSabit(h, 'CATEGORIES'));
  i.S3b_figurAnaKategoriDEGIL = cat.indexOf('Figür') === -1 && cat.indexOf('Dekorasyon') !== -1;
  // 13 Ara 2026 (Okan): "Fidget" ana kategorisi SILINDI, urunleri ALTKATEGORISIZ Oyun/Hobi'de.
  i.S3c_fidgetAnaKategoriDEGIL = cat.indexOf('Fidget') === -1 && cat.indexOf('Oyun/Hobi') !== -1;
  const fid = kategoriAktif(h, '?kategori=Fidget');
  i.S4d_fidgetOyunHobiAltsiz = fid.hata === null && fid.kat === 'Oyun/Hobi' && fid.alt === 'Tümü' &&
    fid.seri === false;
  const fidAcik = kategoriAktif(h, '?kategori=Fidget&altkategori=Kutu%20Oyunu');
  i.S4e_fidgetAcikAltKorunur = fidAcik.hata === null && fidAcik.kat === 'Oyun/Hobi' &&
    fidAcik.alt === 'Kutu Oyunu';
  i.S4_skanArtHedefte = hedefte(kategoriAktif(h, '?kategori=Skan%20Art'));
  i.S4b_figurHedefte = hedefte(kategoriAktif(h, '?kategori=Fig%C3%BCr'));
  const acik = kategoriAktif(h, '?kategori=Fig%C3%BCr&altkategori=Dekoratif%20Objeler');
  i.S4c_acikAltKorunur = acik.hata === null && acik.kat === HEDEF_KAT && acik.alt === 'Dekoratif Objeler';
  const denetim = kategoriAktif(h, '?kategori=BoyleBirKategoriYok');
  i.S5_kontrolTumü = denetim.hata === null && denetim.kat === 'Tümü' && denetim.alt === 'Tümü';
  let url = null, hata = null;
  try { url = syncUrlYaz(h, '?kategori=Fig%C3%BCr'); } catch (e) { hata = String((e && e.message) || e); }
  const q = url ? new URLSearchParams(url.split('?')[1] || '') : null;
  i.S6_syncUrlYeniAdres = hata === null && q !== null && q.get('kategori') === HEDEF_KAT &&
    q.get('altkategori') === HEDEF_ALT;
  let urlF = null, hataF = null;
  try { urlF = syncUrlYaz(h, '?kategori=Fidget'); } catch (e) { hataF = String((e && e.message) || e); }
  const qF = urlF ? new URLSearchParams(urlF.split('?')[1] || '') : null;
  i.S6b_syncUrlFidgetOyunHobi = hataF === null && qF !== null && qF.get('kategori') === 'Oyun/Hobi' &&
    !qF.has('altkategori');
  return i;
}

const sTemel = sIddialari(html);
Object.keys(sTemel).forEach(function (ad) {
  kontrol('S ' + ad + ' (canli index.html uzerinde dogrulanir)', sTemel[ad], sTemel[ad]);
});
['?kategori=Skan%20Art', '?kategori=Fig%C3%BCr', '?kategori=Fidget'].forEach(function (q) {
  const c = kategoriAktif(html, q);
  bildir('S-r "' + q + '" -> activeCat/activeAlt', c.kat + ' › ' + c.alt + ' | activeSeri=' + c.seri
         + (c.hata ? ' | HATA: ' + c.hata : ''));
});

console.log('\n[S-MUTANT] her yeni iddia icin bir mutant kirmizi yakar');
/* Mutantlar YALNIZ bellekteki metin kopyasinda uygulanir — repo dosyasi ACILMAZ. */
const YON_BLOK = /    if\(kat && Object\.prototype\.hasOwnProperty\.call\(ESKI_KATEGORI_YONU, kat\)\)\{\n[^\n]*\n    \}\n/;
const sMutantlar = [
  ['MS1 yon kolu SILINDI (eski baglanti Dekorasyon › Heykel ve Figür\'u acmaz)', html.replace(YON_BLOK, ''),
   ['S1_yonKoluTEK', 'S4_skanArtHedefte', 'S4b_figurHedefte', 'S6_syncUrlYeniAdres',
    'S4d_fidgetOyunHobiAltsiz', 'S6b_syncUrlFidgetOyunHobi']],
  ['MS2 KATEGORI_ALIAS haritasina "Figür" eklendi (sari seri bayragi yanlis)',
   html.replace('var KATEGORI_ALIAS = {};', 'var KATEGORI_ALIAS = {"Figür":"Dekorasyon"};'),
   ['S3_haritadaYOK']],
  ['MS3 altkategori yedegi SILINDI (Dekorasyon acilir ama Heykel ve Figür secilmez)',
   html.replace('    if(!alt && eskiYon){ alt = eskiYon[1]; }\n', ''),
   ['S4_skanArtHedefte', 'S4b_figurHedefte', 'S6_syncUrlYeniAdres']],
  ['MS4 CATEGORIES\'e "Figür" geri eklendi', html.replace('"Dekorasyon","Oyun/Hobi"];', '"Dekorasyon","Oyun/Hobi","Figür"];'),
   ['S3b_figurAnaKategoriDEGIL']],
  ['MS5 CATEGORIES\'e "Fidget" geri eklendi', html.replace('"Dekorasyon","Oyun/Hobi"];', '"Dekorasyon","Oyun/Hobi","Fidget"];'),
   ['S3c_fidgetAnaKategoriDEGIL']],
  ['MS6 ESKI_KATEGORI_YONU\'ndan "Fidget" silindi (eski baglanti Oyun/Hobi\'yi acmaz)',
   html.replace(',"Fidget":["Oyun/Hobi",null]}', '}'),
   ['S4d_fidgetOyunHobiAltsiz', 'S6b_syncUrlFidgetOyunHobi']],
  ['MS7 "Fidget" altkategori olarak yasatildi (hedef alt null yerine "Fidget")',
   html.replace('"Fidget":["Oyun/Hobi",null]', '"Fidget":["Oyun/Hobi","Fidget"]'),
   ['S4d_fidgetOyunHobiAltsiz', 'S6b_syncUrlFidgetOyunHobi']],
];
sMutantlar.forEach(function (m) {
  const uygulandi = m[1] !== html;
  kontrol('S-MUTANT ' + m[0] + ' — KURULABILDI', uygulandi, null);
  if (!uygulandi) { return; }
  const sonuc = sIddialari(m[1]);
  m[2].forEach(function (hedef) {
    kontrol('S-MUTANT ' + m[0] + ' -> ' + hedef + ' KIRMIZI yanar',
            sonuc[hedef] === false, sonuc[hedef]);
  });
});

console.log('\n' + (FAILS.length ? 'SONUC: KIRMIZI — kalan ' + FAILS.length : 'SONUC: YESIL'));
process.exit(FAILS.length ? 1 : 0);
