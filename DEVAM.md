# DEVAM (KraL) — 16 Eki 2026 (C4: üst blok ≤20 satır / ≤3.000 B)

**AÇILIŞ:** 🔴 **Okan 27 Kas aynen: "iş yoksa bunu kurma o 1 ay önceydi"** → MaCiT nöbeti YALNIZ MaCiT'e somut süren iş varken kurulur, iş bitince silinir (hafıza `macit-nobeti-clear-devam-kralda`). Eski metin (28 Eki): `CronCreate` `*/10 * * * *` — MaCiT `local_e8ee5234…` isRunning=false ∧ 3 dk+ boşta (Okan 23:0x "maciti neden başlatmadın?" — 15 dk gevşekti) → "devam"; MaCiT öz-devir iletisinden ≥2 dk sonra "devam"; RC clear'ı reddederse MaCiT RC kapat (hafıza `macit-nobeti-clear-devam-kralda`). + `caffeinate -i -t 86400` (gece idle-sleep halefi 6 sa geciktirdi, 29 Eki). KraL'ın kendi "45m devam" döngüsü YOK (Okan 00:2x). Öz-devir ≥600K, tur sınırı YOK (Okan 26 Ara): DEVİR + CronDelete + `clear_session` AYNI TURDA; halefe "devam" BaBa.

> Eski gövde (92 satır) `DEVAM-ARSIV.md` "2026-10-16 00:3x — C4" başlığında bayt-eşit (sha256 `abfac73d`).

- 🔴🔴🔴 **Okan 20 Eki 20:2x:** Okan'a "bas/tıkla/onayla" YOK, işi bitir, son çare pencere, cevap ≤2 cümle (hafıza `okan-emri-is-biter-pencere-son-care-20-eki`). **Okan kalıcı izni 14:2x:** çip dalı SERİT B yeşil → sormadan merge.

## 🔁 1 Oca 2027 00:5x — AÇILIŞ (yeni hesap, devirsiz geçiş) · BU BLOK ESAS kanıt: /Users/okan/dev/pruvo/DEVAM-ARSIV.md
- **DEVIRSIZ_TOPLAMA** oturum=`6e45621c` deftere_gecen=0 kesilen=0 (31 Ara 17:56'da "bekleyen iş yok" ile bitti). Jeton SAYILDI (108 ∧ 1), basan ZeN 00:34. KraL'ın zamanlanmış rutini 0.
- **SIRADAKİ TEK İŞ:** yok. SIPARIS-28 önerilen malzeme KAPANDI: Okan "PLA kalsın" (1 Oca); 525 TL ve PLA önerisi aynı, yalnız açıklamadaki esnek cümlesi "standart malzemesi PLA; isteyen TPU seçebilir" oldu. Tekrar sorulmaz. Yayın sonucu ortak kutuda.
- **1 Oca İTİLDİ:** SIPARIS-29 VW Caddy 2015 arka çeki demiri kapağı: 14 yeni görsel + video (16/16 yüklendi), 450 TL aynı, ana sayfada ilk. "Tam uyumlu" ve "güvenli bir şekilde sabitlenir" çıktı (kayıtta dayanağı yok); son üç görsel dışındakiler çizim/canlandırma notu aldı. Yayın sonucu ortak kutuda.

- **1 Oca:** SERİT B `53057550358` (`f56ae287`) tamamen yeşil.
- **1 Oca ANA DALDA (`97572602`, uçlar `60de44d6`):** (68) denetim kapısı `deal` türünü lisans kolundan muaf sayar: Vectra düğmesinde `auto_sil` 1 → 0. (72) `drive-tahliye.py` görsel arşivini de boşaltır, payın toplamını basar (`pay_mb`, eşik 2048); yerel kopya 4.390 → 2 MB, silinen 0. İki bağımsız denetim üç açık buldu, üçü de kapandı. Uzak prova `53048532888` ve SERİT B `53048536235` yeşil; dal ve ağaç kaldırıldı.
- **1 Oca CANLIDA:** SIPARIS-28 ofis sandalyesi tekerlek stoperi (`f56ae287`, 13 yeni görsel + video, 525 TL, ana sayfada ilk; kaynakta dayanağı olmayan "kaymaz, zemini çizmez" cümlesi çıkarıldı); yayın `53057550339` 7/7, D1 birebir, parite 300/300. Önceki SERİT B `53055607725` iki sahte kırmızı verdi: arama paritesi itişle aynı ana denk geldi (sonraki koşuda yeşil), sabah kolu testi UTC gece yarısına takıldı (M22 ile onarıldı).
- **MOTOR ORANI (1 Oca):** haiku 0 · sonnet 4 (2 denetim, 2 medya yükleme; ayrıca 1 durdurulan) · opus = ana oturum · modelsiz 0.
- **Yanlış alarm:** `ford-havalandirma-kapagi` "küçük ölçekli" sözü yüzünden maket kuralına takılıyor; maket DEĞİL, silinmez.
- **26–27 Ara blokları** arşivde "1 Oca 2027 00:5x — DEFTER TASIMASI", sha256 `2de8dd9c`. Kalan küçükler: `UZAK-PROVA-KIRILGANLIK-26ARA` · `ilan-tutari-mutasyon.py` M-B2 + M-D · R2'de sahipsiz 8 Berlingo görseli · `filament-test.py` ≈15 dk, 1,6 GB: aralıksız koşma · ana sayfa sırası `tools/uretilenler.json`.
- **28 Ara CANLIDA (21:40 sayıldı):** 23 yeni araç parçası 23/23 (42.402 ürün), Vito W639, SIPARIS-18/19/20 sayfaları; yayın `52350828657` 7/7, D1 0 fark. İlk yayın (`52344894209`) vitrin testinin kart kopyasında `boy_etiketi` eksik diye durdu → `217e9102`. Fiyat provasında rastgele sipariş soneki "ASA" sahte kırmızısı kapandı (`09b691e9`). Gizli defter yazıcıları dosya iznini korur.
- **29 Ara CANLIDA (00:31 sayıldı):** 30 araç parçası daha, 30/30 (Okan "Ölçüsüz ekle": ölçü yazılmadan, YALNIZ bu parti; liste `tools/okan-olcusuz-28ara.json`), SIPARIS-20 video v2; yayın `52379396535` 7/7, D1 0 fark, parite 300/300. İki yayın düştü: kimlik + başlık aynı commit'te değişti (silme kapısı); `varlik-test.py` örneğine `boy_etiketi` taşıyan ürün geldi (`9bb7ec5c`). Kırpılan 6 fotoğrafın eskisi depodan silindi (Okan 28 Ara).
- **29 Ara 14:32 yayın `52506581403` 7/7 (main `4719d2d9`):** 33 yeni oto parçası canlı 33/33 (54 görsel, katalog 42.465) · SIPARIS-22 (M39 gövdeye M42 objektif adaptörü) 12 görsel + video, ana sayfada başta (`b00a059f`) · Corolla klima klipsi görselleri + iki KTM metni. D1 0 fark, parite 300/300. Uzak prova `52497694986` ve SERİT B `52497687205` dal ucunda yeşildi. Fiyat kuralı: 700 TL ve üstü eski tutar en az 1.050 TL, yalnız yeni üründe (`55f3e9bd`); 53 eski kayıt Okan kararıyla böyle kalır. R2'de 11 kullanılmayan kare duruyor (liste MaCiT'in 29 Ara raporunda), silme onayı yok.
- **Yükleme kuralı:** ana oturumda proje dışı dosyayla `r2-upload.py` RED; `isci.sh sonnet <ev> <SPEC> <etiket>` (yönlendirme eklemeden) ile yapılır.
- **29 Ara TPU = ABS = ASA fiyatı CANLIDA (03:40, Okan "sayfadaki tüm tpu ları abs-asa fiyatında yap"):** main `4dda34bb`, TPU `FILAMENT_TUREME` ile ASA'dan türer; ödeme sunucusu `789a3a8f-aefb-4651-994b-9b9aa0d8f37a` (%100; geri dönüş `aa158b6c-55c5-4a39-91a0-1e218052c065`), 7 üründe 21/21 tutar sayfayla aynı. Audi bagaj contası parçasında önerilen TPU (`ccabd158`). SIPARIS-21 (Suzuki Samurai konsol) sayfada: 11 görsel + video, yayın `52419140605` 7/7, D1 0 fark.
- **30 Ara SÜRÜM CÜMLESİ CANLIDA (22:5x sayıldı) — dayanak Okan 30 Ara 17:00 "Hepsini düzelt" + 21:06 "Cümleyi kaldır":** 469 ürünün yalnız açıklaması değişti (35 `cbd4d071` · 383 `d51a2005`+`a5382583` · 51 `a8d02633`+`7c977a21`+`533a7ff1`); fiyat değişen 0, başlık değişen 0. Canlı: açılan 120 sayfa (35 + 34 örnek + 51), eski cümle 0; D1 içerik 42.465/42.465, parite 300/300; son yayın `52820229348` 7/7. Sürümün farkı bulunamayanlarda hangi dosyanın üretileceği TeKiN'in üretim notunda.
- **29–30 Ara CANLIDA:** SIPARIS-23 · SIPARIS-24 (`98fca1c6`) · Ford Focus takma bilgisi (`ee0e1812`) · SIPARIS-25 Dacia Duster radyo düğmesi (`84408add`, 17 görsel + video, ana sayfada ilk; sayfaya mil satırı eklendi).
- **31 Ara CANLIDA:** akvaryum lambası standı adet satırı (`90da9ca3`, Okan "Evet, yaz") · SIPARIS-26 Audi bagaj kablo geçiş contası (`058731fe`, 12 görsel + video, açıklama kaynağa göre düzeltildi, ana sayfada ilk); yayın `52938854869` 7/7, D1 birebir, parite 300/300 (ilk koşular 429'a takıldı; uzun kontrol bitince koş).
- **31 Ara FİYAT (`d61d3b00`, CANLIDA):** antrenman standı sallanma mekanizması 450 → 900 · hamster evi 600 → 800 · hamster tekerleği 675 → 850 TL. Dayanak Okan, TeKiN penceresi: 15:30 "bunu 900tl hamsterı 800tl", 15:31 "bunuda 850 yap" (tekerlek). Canlı: yayın `52965851146` 7/7, sayfa 3/3, ödeme hesabı PLA 3/3, D1 birebir, parite 300/300.
- **31 Ara CANLIDA:** SIPARIS-27 Raymarine C90w düğmesi (`e30ced07`, 13 görsel + video, 750 TL, ana sayfada ilk); yayın `52977434907` 7/7, D1 birebir, parite 300/300.
- 🔴 **BMW E21 iki plakası:** kaynakta tek dosya var, Sol/Sağ aynalamaya dayanıyor → ilk siparişte tarafı ÜRETİMDEN ÖNCE teyit et.
- **Sırada (MaCiT):** 29 Ara 07:37 sorgu işi (dal `macit/is3-cults-29ara`). Sipariş sayfası işi SIPARIS-20 itibarıyla ArTisT, yazım + itiş KraL.
- **Ağaçlar:** yok (1 Oca).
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
