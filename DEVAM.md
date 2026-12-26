# DEVAM (KraL) — 16 Eki 2026 (C4: üst blok ≤20 satır / ≤3.000 B)

**AÇILIŞ:** 🔴 **Okan 27 Kas aynen: "iş yoksa bunu kurma o 1 ay önceydi"** → MaCiT nöbeti YALNIZ MaCiT'e somut süren iş varken kurulur, iş bitince silinir (hafıza `macit-nobeti-clear-devam-kralda`). Eski metin (28 Eki): `CronCreate` `*/10 * * * *` — MaCiT `local_e8ee5234…` isRunning=false ∧ 3 dk+ boşta (Okan 23:0x "maciti neden başlatmadın?" — 15 dk gevşekti) → "devam"; MaCiT öz-devir iletisinden ≥2 dk sonra "devam"; RC clear'ı reddederse MaCiT RC kapat (hafıza `macit-nobeti-clear-devam-kralda`). + `caffeinate -i -t 86400` (gece idle-sleep halefi 6 sa geciktirdi, 29 Eki). KraL'ın kendi "45m devam" döngüsü YOK (Okan 00:2x). Öz-devir ≥600K, tur sınırı YOK (Okan 26 Ara): DEVİR + CronDelete + `clear_session` AYNI TURDA; halefe "devam" BaBa.

> Eski gövde (92 satır) `DEVAM-ARSIV.md` "2026-10-16 00:3x — C4" başlığında bayt-eşit (sha256 `abfac73d`).

- 🔴🔴🔴 **Okan 20 Eki 20:2x:** Okan'a "bas/tıkla/onayla" YOK, işi bitir, son çare pencere, cevap ≤2 cümle (hafıza `okan-emri-is-biter-pencere-son-care-20-eki`). **Okan kalıcı izni 14:2x:** çip dalı SERİT B yeşil → sormadan merge.

## 🔁 26 Ara 12:1x — AÇILIŞ (yeni hesap; eski oturum 10:02'de kotada kesildi) · BU BLOK ESAS kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **SIRADAKİ TEK İŞ (13:1x):** kart ret onarımı `kral/kart-ret-kodu-26ara` @ `8af986eb` (ağaç `kral-kapak-nobeti-24ara`): uzak test `51931796760` success + `serit-b-uc-kapisi.py` rc 0 (14:02 TAMAM) → BaBa "başla" (≈14:35) → prova ≤24 dk → BaBa'ya "bitti + saat" → main → sayfalar → SONRA ödeme sunucusu → canlı ölçüm. 14:30'da uzak test yeşil değilse BaBa'ya tek satır. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- 🔴 **Ana sayfa (Okan'ın 26 Ara isteği, MAIN'DE DEĞİL):** "Tüm Ürünler" ızgarası yerine "En Son Ürettiklerimiz" (17 ürün, en yenisi başta; katalogdan ürün SİLİNMEZ). Dal `kral/ana-sayfa-uretilenler-26ara` @ `bc6afb8b` (ağaç aynı adla; ödeme dalının ÜSTÜNDE durur, bu yüzden ondan SONRA iner). Yerel testler yeşil, sayfaya masaüstü + telefon genişliğinde bakıldı. Uzak test `51938643509` (≈15:05) → uç kapısı → prova (saat BaBa'dan istendi) → main → canlı kontrol. Üyelik `-siparis-` görselinden türer, sıra `tools/uretilenler.json`; yeni teslim kendiliğinden başa geçer. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Kart ret onarımı (MAIN'DE DEĞİL):** çürütme GERCEK_HATA=0; ödeme panelinden salt okuma teyidi: iki kodla dönen 5 siparişin 5'inde tahsilat yok. Test 239/0, mutant 17/17; son commit yalnız yorum. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Açılış fiyatı (MAIN'DE DEĞİL):** `kral/acilis-fiyati-25ara` @ `ba820f66` (ağaç `kral-acilis-fiyati-26ara`, itilmiş, main alınmış); ürün sayfası ve telefon şeridi "720,00 TL" + altında "450,00 TL'den başlayan" (39.823 ürün). Çürütmenin iki kapı hatası (H1, H2) ve boy boşluğu `30a8a46a`'da onarıldı: filament-test 27/27, koşucuyu kullanan kapılar rc 0. Yeniden çürütme GERCEK_HATA=0; gösterdiği iki kırılganlık `ba820f66`'de kapandı (mutant 18/18; bu son küçük fark ayrıca çürütülmedi). KALAN: kart ret main'e inince güncel main'i al → uzak test + uç kapısı → BaBa "başla" (≈22:00) → prova → merge → canlı ölçüm + sayı ArTisT'e → `d1-sync.py --durum` + `parite-test.js 300`. Hüküm "yalnız 450" DEĞİL, Okan'a yeniden sorulmaz. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Yan bulgu (ayrı iş, denenmedi):** `shop/src/index.js` `/donus` güncellemesi yalnız `odendi` olanı atlar; üretimdeki siparişe aynı dönüş yeniden gelirse durum geri dönebilir. `filament-test.py` tam site üretir (≈15 dk, 1,6 GB): aralıksız koşma. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Ölçüldü 12:06:** main `a3fb0668`, yalnız defter commit'leri yerelde (tek başına itme, sıradaki itişle gider) · jeton SAYILDI (108 ∧ 1), basılmadı · KraL'ın zamanlanmış rutini 0 · makine 11:43'te yeniden başladı. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Ağaçlar:** `kral-kapak-nobeti-24ara` iki dal inene dek KALIR (içinde kart ret dalı) · `macit-wdm-ek` MaCiT'in, KALIR. `kral/kapak-nobeti-24ara` dalının içeriği main'de, ağaçla birlikte silinir, sonra `git gc`. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Küçük borçlar:** `yonlendirmeler.py` satır 77-78 "liste girilene dek 404" yorumu (ilk bakım dalında) · `mimar-agent-jev-test` `GEREKCE_SABLON` AttributeError (14 Ara kaydı, yeniden ölç) · 23 Ara WhatsApp kaydı arşivde: Okan'ın sözü beklenir, dokunma. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Kalıcı dersler:** fiyat/kargo yayınında ÖNCE sayfalar, SONRA sepet/ödeme · main/`urun-kuyruk` itişi depoda olmayan ürün görselinde DURUR · bağlam kapısında `RED_TUR = UYARI_TUR = None` satırını SİLME · dal ağacından commit/itiş ortak kancayı dal sürümüne çevirir, ardından ana klasörden `python3 tools/kanca-kur.py --tazele`. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **Eski bloklar (13–25 Ara, 209 satır):** arşivde "26 Ara 2026 12:1x — DEFTER TASIMASI", sha256 `3d0398d5`. kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md

## KURALLAR
- wrangler: `CLOUDFLARE_ACCOUNT_ID=<tools/foto-onizleme.py::HESAP>` + `WRANGLER_WRITE_LOGS=false`.
- Aynı anda en çok BİR dal SERİT B; main yayını koşarken dal dispatch YOK.
- Rotasyon: vurgulu kapalı blok araçla inmez → bayt-eşit elle taşı (sha eşit).

## AÇIK KALEMLER (tam metin arşivde)
- K434 D1 eşzamanlı push izi · K435 içerik-eşdeğerlik kapısı · K384/K198 gizlilik nöbetçisi (dal `kral/kv-k384-k198-12eki`) · K439 pre-push görünürlük · K440 wrangler log envanteri · K441 (16 Eki, BaBa 10:1x) `kutu-arsivle` sınıf: halef açılış bloğu ≠ çip açılışı, başlıkta alıntılanan jeton ≠ işaret · K442 (16 Eki, BaBa 15:2x) çip hattı arızası 2. gün: 15 Eki `spawn_task` yok, 16 Eki çip oturumu commit+dispatch sonrası 12:44'te düştü (arşivli, isRunning=false) — kök bulunmadan 3. çip AÇILMAZ, kabul seti KraL'da.
- MW dalga5 BEKLEMEDE (5 Kas): `pruvo-hasat` `hasat_stl.py` MW indirmesi giriş korumalı + `retry_cagir` engel latch'i → tam metin `DEVAM-ARSIV.md` "⏸ 5 Kas 20:1x" + "▶ 4 Kas 18:4x" (27 Kas taşıması, 33 blok).

## OKAN'DA
- K297–K301 · K329 (`ci-nobet-git-ortami` dalı) — metinler kutuda/arşivde.
