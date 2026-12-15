#!/usr/bin/env python3
"""PreToolUse (Bash) kapisi — MIMAR ICRA KAPISI (20 Tem).

TESHIS: tools/mimar-kod-kilidi.py yalnizca DOSYA YAZARLIGINI denetliyordu. Mimar
analiz/olcum betigini scratchpad'e yazip 'python3 /private/tmp/.../analiz.py' ile
Bash'ten kosturunca repoya tek satir girmiyor, kilit hic yanmiyordu. Bu kapi o ikinci
ayagi kapatir — AMA YALNIZ segment BASINDA duran bir yorumlayici/betik icin: komut
';', '|', '&&', '||', '&' ile segmentlere bolunur ve denetim her segmentin ILK gercek
token'ina (yorumlayici mi, dogrudan-betik mi) uygulanir. Yani 'python3 /dis/x.py'
reddedilir; segment basi bir LAUNCHER (xargs / find -exec / make / sudo ...) ise ya da
ad ICRA_UZANTILARI ile bitmiyorsa denetim HIC uygulanmaz (BILINEN BYPASS'LAR'a bak).
Kapi bir DISIPLIN cihazidir, guvenlik siniri DEGIL — kapsami budur ve bilerek buyutulmez.

AMAC mimari felc etmek DEGIL: ICRA engellenir, YARGI + DOGRULAMA serbest kalir.

GERCEKTE REDDEDILEN (segment BASI yorumlayici ya da dogrudan-betik iken):
  * python3/node/sh/bash/... ile REPO DISI bir betik dosyasi kosturmak
    (or. python3 /private/tmp/.../scratchpad/analiz.py)
  * yorumlayiciya satir-ici kod vermek (-c / -e / --eval) ya da stdin'den kod okutmak
    (cat x.py | python3) — betigi hic yazmadan ayni icrayi yapmanin kestirmesi
  * repo disi calistirilabilir dosyayi dogrudan cagirmak — YALNIZ ICRA_UZANTILARI ile
    biten ad (/tmp/.../x.sh, ./analiz.py); UZANTISIZ +x dosya ('./analiz') YAKALANMAZ
  * HERHANGI bir bicimde '-m' (ayrik/bitisik/=li/birlesik) — izinli modul beyaz listesi disi
  * argumanlarda repo DISINA cozulen HERHANGI bir yol parcasi (bayraga bitisik olsa da)
  * yorumlayiciya kod enjekte eden tehlikeli ortam degiskeni (PYTHONPATH=/tmp/... python3 ...)

🔴 20 Tem TASARIM KARARI (mimar) — AYRISTIRMAYI TAKLIT ETME, SUPHEDE REDDET:
  Uc onarim turu boyunca delikler hep AYNI eksende cikti: kapi, Python'un argument
  parser'ini taklit etmeye calisiyordu (-W/-X deger alir mi, '-vs' birlesik mi, '='
  soyulur mu). Olculen sonuc: '-W ignore -m pip install requests' ve
  '-m unittest discover -vs/private/tmp/disari' ALLOW aliyordu ve repo DISINDA gercek
  dosya yazildi. Bu yaris kaybediliyor → ayristirici (modul_ayikla/test_hedefleri/
  _bayrak_degeri) SILINDI, yerine iki KABA + FAIL-CLOSED tarama kondu:
    R1) token taramasi: '-m' herhangi bir bicimde gorunuyorsa DENY (beyaz liste haric);
        kisa-bayrak kumesinde 'm' harfi geciyorsa da DENY (supheli form = red).
    R2) yol taramasi: icinde '/' gecen (ya da '.' ile baslayan) HER token, bayrak oneki
        SOYULARAK ve SOYULMADAN cozulur; iki okumadan BIRI repo disi cikarsa DENY.
  Bunu mumkun kilan sey KIMLIK EKSENI: agent_id DOLU cagrilar (ISCI) bu kapidan zaten
  MUAF. Yani sertlestirmenin yanlis-pozitif bedeli YALNIZ mimari etkiler — ve mimarin
  zaten bu komutlari kosturmamasi gerekiyor. Isci felce ugramaz (kanit: ISCI ikizleri).
  KAYBEDILEN: mimar artik '-m pytest <repo-ici>' / '-m unittest discover -s <repo-ici>'
  kosturamaz (eskiden acikti). Bilinerek verildi: bu is zaten isciye delege edilir.

🔵 22 TEM SERTLESTIRME (Okan: "mimar HICBIR is yapmaz, yalniz delege eder" — bugun elden
kacan sinif HAFIF OLCUMLER). Mimar kimliginde (agent_id BOS) EK REDLER:
  1. OLCUM/dosya-tarama: du df ps top vm_stat memory_pressure sysctl find wc head tail sed
     awk sort stat file — HERHANGI bir segmentte (pipe dahil) argv0 ise RED.
  2. curl/wget — canli dogrulama iscinin isi, ISTISNA YOK.
  3. [26 TEM'DE DEGISTI — asagidaki BaBa hukmune bak] emekli motor artik KOSULSUZ redde DEGIL.
  4. python3/node — YALNIZ 'python3 tools/durum.py' ve 'python3 tools/d1-sync.py --durum'
     serbest (tam-yol ya da repo-goreli TAM esitlik; ekstra argüman = RED). Diger TUM
     tools/ araclari + node --check + -m + repo-ici betik = RED (test kosumu dahil).
  Bunun sonucu: eski '-m'/yol-ayristirma makinesi (modul_suphesi/betik_siniri) python
  tarafinda GEREKSIZ oldu ve KALDIRILDI — python GATE'i tek noktadadir (_py_izinli).
  dis_yol / F (betik repo_ici) / C (satir-ici) YALNIZ sh/bash/ruby/perl/php/osascript
  icin KALDI (onlarda -m yok). Sertligin bedeli YALNIZ mimara: ISCI (agent_id dolu)
  bu redlerin HICBIRINE takilmaz (main() basinda muaf; kanit: ISCI ikizleri).

🟢 26 TEM DOKTRIN DEGISIKLIGI (Senyor Advisor / BaBa hukmu — 22 Tem kural 3 GERI ALINDI):
  "'emekli motor exec' cagirmak KENDI ELIYLE IS YAPMAK DEGIL, ISCI DAGITMAKTIR — Agent araciyla
  muhendis acmakla AYNI SINIF. Araya bir de Claude isci koymak (mimar->Claude->emekli motor)
  mekanik ise pahali katman bindirir, token rejimine aykiri." KraL evi bu hukme hizalandi;
  diger 5 evde emekli motor zaten serbestti (tutarsizlik kapandi).
  KALAN TEK SART = KALITE KAPISI (kural degil, standart): cagri 'isci-devri' standardiyla
  yapilir, yani SONUC BIR DOSYAYA yazilir → '-o' / '--output-last-message'. Bu bayragi
  tasimayan 'emekli motor exec' RED (raporsuz delege = kabul kapisi kurulmamis is).
  'emekli motor --version' gibi ZARARSIZ GOZLEM cagrilari GECER.
  Ayristirma taklidi YOK: bayrak TAM TOKEN esitligiyle aranir, supheli form REDDEDILIR
  (memory/mimar-kapi-parser-taklidi.md — bu eksende ucuncu kez delik cikti).

🟢 27 TEM SIKILASTIRMA TURU (bagimsiz curutucunun olctugu 3 kusur + 4 on-var yanlis-pozitif):
  1. DARALTMA (en degerli hamle): kural artik segmentteki HERHANGI bir 'emekli motor' token'ina
     degil, YALNIZ segmentin CALISTIRILAN PROGRAMINA (argv0 basename'i) bakar. Boylece
     'grep -rn emekli motor ...', 'git commit -m emekli motor', 'git log --grep emekli motor',
     'ls .../Resources/codex' artik kurali HIC tetiklemez (4 yanlis-pozitif kapandi).
  2. ALT-KOMUT KAPISI (fail-closed): yalniz 'exec' delegasyondur. 'resume' etkilesimli
     TUI'yi surdurur = mimarin kendi eliyle isi; 'mcp'/'login'/BILINMEYEN → RED.
  3. BAYRAK DEGER SARTI: bayragin VARLIGI yetmiyordu ('emekli motor exec -o' geciyordu) — artik
     bayraktan sonra bos-olmayan, '-' ile baslamayan bir token (ya da '=<yol>') sart.
  4. GOZLEM SIMETRISI: -v/-V/-h/--help/--version tek sinif (EMEKLI_MOTOR_GOZLEM_BAYRAKLARI =
     SURUM_BAYRAKLARI); eskiden '-V' geciyor '-v' gecmiyordu.
  Bu tur bir DARALTMA turudur: yakalama gucu OLCULDU, 15 bypass/kalkan fikstürünün hepsi
  DENY kaldi (memory/kapi-kapsam-genisletme-tuzagi.md).

🟢 27 TEM IKINCI TUR (BaBa doktrin hukmu: sart 6 EVE tasinir) — bagimsiz curutucunun
  ccb4482e sonrasi olctugu IKI kusur KAPATILDI (ikisi de "bayrak DEGERI" ekseninde):
  1. ESITLIKLI BICIMDE '-' ONEKI DENETIMI YOKTU: 'emekli motor exec --output-last-message=-o "x"'
     ALLOW aliyordu — '=' sonrasi bos degil diye DEGERLI sayiliyor, oysa deger baska bir
     BAYRAK. Artik esitlikli bicimde de deger '-' ile basliyorsa DEGER SAYILMAZ (ayrik
     bicimdeki kural neydi ise o: 'emekli motor exec -o -v "x"' zaten DENY idi, simdi iki bicim
     SIMETRIK — tek kaynak _emekli_motor_deger_gecerli()).
  2. SARMALAYICI BAYRAK-DEGERI SIZINTISI: 'nice -n 10 emekli motor exec "x"' ALLOW aliyordu.
     sarmalayici_soy 'nice'i ve '-n'i soyuyor, ama '10' (bayragin DEGERI) argv0 sanildigi
     icin _emekli_motor_programi('10') False donuyor ve kural HIC calismiyordu. Ayni sizinti
     'env -u FOO emekli motor ...', 'stdbuf -o 0 emekli motor ...', 'time -o /tmp/t emekli motor ...'.
     COZUM parser taklidi DEGIL, dis_yol'un zaten kullandigi IKI OKUMA idiomu
     (_sarmalayici_ikinci_okuma): ikinci okumada her atlanan bayragin ardindan bir token
     daha atlanabilir sayilir; iki okumadan BIRINDE argv0 'emekli motor' ise kural o okumaya
     uygulanir (fail-closed). Hangi sarmalayicinin hangi bayragi deger alir TABLOSU
     TUTULMAZ ve YENI PROGRAM ADI EKLENMEZ (launcher/whitelist listesi YASAK — mimar
     hukmu; xargs/sudo/npx sinifi BILINEN BYPASS #1'de kayitli, kapatilmaz).
  KABUL EDILEN BEDEL (olculdu, tek sinif): 'wrapper + bayrak + PROGRAM + basename'i
  emekli motor olan bir ARGUMAN' bicimi (or. 'time -p ls /Applications/.../codex') ikinci
  okumada yanlis-pozitif DENY alir. Sarmalayici + bayrak + tam o konum sarti gerektigi
  icin gercekte gorulmez; sarmalayicisiz hicbir cagri etkilenmez (nobetci: vaka 282).

SERBEST (mimar eliyle — yanlislikla kapatma, kapatirsan is durur):
  * emekli motor: 'emekli motor exec ... -o <dosya> "<spec>"' (ALT-KOMUT yalniz 'exec'; bayrak bir
    DEGERLE gelmeli) + gozlem: 'emekli motor --version / -V / -v / --help / -h'
  * python YALNIZ: python3 tools/durum.py + python3 tools/d1-sync.py --durum (baska YOK)
  * git'in tamami (status/diff/log/merge-base/merge/commit/push/worktree) — merge mimarin
    kapisidir; MAKINE reddine sokulmaz (kilitlenme riski), DAVRANISSAL kural isciye delege
  * gh (deploy/PR durumu), ls, grep, jq, echo, cat — okuma/yargi
  * /.claude/worktrees/ icinden calisan oturumlar (isci/muhendis alani) — agent_id ile TAM muaf

BILINEN BYPASS'LAR (kapi bir DISIPLIN cihazidir, hapishane DEGIL — memory/kapi-disiplin-ilkesi.md;
KAYITLI olmalari sart ama KAPATILMAZLAR: yeni launcher-yakalama kurali sonsuz launcher oyunu +
yeni yanlis-pozitif acar, ilke bunu yasaklar). 1-2-3'un ORTAK KOK NEDENI TEK: denetim yalnizca
segmentin YORUMLAYICI-BASLI (ya da dogrudan-betik) ilk token'ina uygulanir; girdi ayri
token/stdin ile tasinirsa ya da ad ICRA_UZANTILARI ile bitmezse segment "yorumlayici-basli"
gorunmez ve kural hic calismaz. 1-2-3 MAIN'de de vardir — bu dal onlari ACMADI (yeni degil).
  1. LAUNCHER-ARKASI cagri: 'echo /dis/x.py | xargs python3', 'find /dis -exec python3 {} \\;',
     ayni sinifta make / sudo / watch / uv / npx — girdiyi AYRI token ya da stdin tasir, segment
     basi bu launcher'dir (SARMALAYICI listesinde DEGIL) → denetim hic uygulanmaz, repo disinda
     GERCEK icra olur. Kapatilmadi: her launcher'i saymak sonsuz liste + yanlis-pozitif; mimar
     'xargs python3' yaziyorsa bu refleks degil BILINCLI kacistir.
     🔸 27 TEM OLCUMU: emekli motor bu sinifa DAHIL OLDU. Daraltmadan ONCE 'xargs emekli motor exec',
     'sudo emekli motor exec', 'npx emekli motor exec', 'watch emekli motor exec', 'make emekli motor',
     'echo x | xargs emekli motor exec' DENY aliyordu — ama bunu saglayan sey kasitli bir nobetci
     degil, 4 yanlis-pozitifi de ureten AYNI kaba token taramasiydi. Daraltma sonrasi 6'si
     da ALLOW. Ayni kok neden, ayni gerekce: launcher listesi tutulmaz.
  2. UZANTISIZ +x dosya dogrudan cagrisi: './analiz' (uzantisiz, shebang'li) — dogrudan-cagri
     kalkani (asagida A blogu) YALNIZ ICRA_UZANTILARI ile biten adi yakalar, uzantisiz ad
     yorumlayici da degildir → ALLOW. Kapatilmadi: ayni kök (uzanti listesi); listeyi genisletmek
     veri/not dosyasi adlarinda yanlis-pozitif riski.
  3. 'git worktree add /private/tmp/x' TEK komutla kalici muaf bolge acar: yeni kok
     .git/worktrees'e KAYITLI olur, sonrasinda oraya betik yazmak (kod-kilidi) ve
     oradan betik kosturmak (bu kapi) SERBEST olur. BILEREK kapatilmadi — git yonetimi
     mimarin kapisidir ve engellemek merge/temizlik isini felc eder. Olcum:
     'git -C /Users/okan/dev/pruvo worktree list' cikti sayisi.
  4. agent_id DOLU cagri (alt ajan) — kapi hicbir kural uygulamaz; stderr izi
     "MIMAR-KAPISI allow ISCI".
  5. Commit duzlemindeki bypass'lar tools/mimar-commit-kapisi.py bas yorumunda.
"""
import datetime
import importlib.util
import json
import os
import re
import shlex
import sys
import threading

from mimar_kimlik import (
    CANLI_ISCI_MOTORLARI,
    EMEKLI_MOTOR_IZINLI_MODELLER,
    EMEKLI_MOTOR_PENCERE_BITIS,
    EMEKLI_MOTOR_YASAK_MODELLER,
    EMEKLI_ISCI_MOTORLARI,
    ISCI_MOTORLARI,
    # 🔴 Oturum damgasinin KANAL ADI ikinci kez YAZILMAZ: "transcript_path"
    # dizgesini burada tekrar etmek, kanal degisince sessizce ayrisan bir ikiz
    # olurdu ([[ikiz-tanim-sessiz-ayrisma]]).
    ROL_KANALI,
    emekli_gerekcesi,
    emekli_motor_mu,
    kimlik_ekseni,
    rol_ekseni,
)
# === 28 AGU 2026 — SERBEST CAGRI SEKILLERI: TEK KAYNAK ========================
# K320 (27 Agu) red metnindeki ARAC ADLARINI turetti; CAGRI SEKLI (bayrak + konumsal
# argüman) hala her tuketicide ELLE yaziliydi. `serbest_cagrilar` o ekseni kapatir:
# KARAR (_py_izinli), RED METNI (serbest_python_metni) ve oteki tuketicilerin CARE
# satirlari AYNI YAPIDAN beslenir. Ayrintili gerekce modulun bas yorumundadir.
import serbest_cagrilar as SC

REPO_ONEKI = "/Users/okan/dev/pruvo/"
GIT_WORKTREE_KAYIT = "/Users/okan/dev/pruvo/.git/worktrees"

# 🔴 YUKARIDAKI IKI SATIR `kapi_dagitim.py`nin CAPALARIDIR (CAPA_REPO / CAPA_WT) ve
# BES EVIN shim'i onlari TAM BIR KEZ bulmak zorundadir; metinleri DEGISTIRILEMEZ
# (degisirse bes ev birden fail-closed DENY'a duser — `kapi_dagitim.py:CAPA_KIRIK`).
#
# === 🔴 10 EYL 2026 — EV KOKU: SERBEST CAGRI TABLOSUNA HANGI EV VERILECEK =====
# OLCULEN ARIZA: shim yukaridaki capayi eve ceviriyordu, ama `serbest_cagrilar`
# KENDI icinde KraL'a civili ikinci bir kok tasiyordu ve 248-254 satirlari o
# civili degerlerle shim'in dogru cevirdigini GERI ALIYORDU. Sonuc: ArTisT ve
# TeKiN evlerinde defter rotasyonu UC TURDUR kapida REDDEDILDI (taban bu turda
# kurulu shim'ler uzerinden kosuldu). Tam ders:
# `tools/serbest_cagrilar.py` bas yorumu + [[tuketici-yazilirken-tum-okuyucular-sayilir]].
EV_KOKU_CAPASI = os.path.normpath(REPO_ONEKI)


def ev_koku(girdi=None):
    """Bu cagrinin ait oldugu EV KOKU — SABIT DEGIL, TURETILIR.

    1) OTURUM DAMGASI (`transcript_path`) — BaBa'nin civiledigi kanal. Oturum
       ACILIRKEN yazilir; `cd <ev>` onu oynatamaz (ayni gerekce
       `mimar_kimlik.rol_ekseni` bas yorumunda OLCULMUS halde durur).
    2) Damga cozulemezse SHIM CAPASI (yukaridaki REPO_ONEKI) — her evin kendi
       shim'i bunu kendi kokune cevirir.
    Ikisi de olculemezse capa kalir: FAIL-CLOSED yon KANONIK ev, yani bugunku DAR
    davranis ([[olculemedi-bypass-degil-menzil-daraltmasi]])."""
    if girdi:
        try:
            damga = SC.ev_koku_turet(girdi.get(ROL_KANALI))
            if damga:
                return damga
        except Exception:
            pass
    return EV_KOKU_CAPASI

# 13 AGU Okan emri: KraL + MaCiT evlerinde Claude iscisi bir secenek degil, makine
# kuralidir. Ev karari bu TEK kapali kumeden ve evin kendi REPO_ONEKI sabitinden cikar;
# ikinci ev listesi tutulmaz.
SERT_BLOK_EVLER = ("pruvo", "pruvo-hasat")
EV_ADI = os.path.basename(os.path.normpath(REPO_ONEKI))


def kimlik(girdi):
    return "ISCI" if kimlik_ekseni(girdi) is not None else "MIMAR"


def kimlik_izi(girdi):
    eksen = kimlik_ekseni(girdi)
    return "ISCI(" + eksen + ")" if eksen is not None else "MIMAR"


def rol(girdi):
    """27 AGU (K318) — OTURUM ROLU. Doner: cip'in worktree koku ya da None (=ANA/olculemedi).

    Govde YOK: tek kaynak mimar_kimlik.rol_ekseni'dir; burada yalnizca kayit kumesi
    beslenir. Kapinin kendi 'cip mi' testi TASIMAMASI kasitlidir — ikinci mekanizma
    sessizce ayrisir ([[ikiz-tanim-sessiz-ayrisma]])."""
    return rol_ekseni(girdi, kayitli_worktree_kokleri())


def iz_bas(etiket):
    """ALLOW kararinda stderr'e TEK SATIR iz; stdout BOS kalir (permission semantigi
    degismez). Kabul testi bununla 'kapi kostu ve izin verdi' ile 'kapi yok/coktu'
    durumunu ayirir — eski surumde 'stdout bos => allow' fail-open korlugu vardi."""
    try:
        sys.stderr.write("MIMAR-KAPISI allow " + etiket + "\n")
    except Exception:
        pass


def kayitli_worktree_kokleri():
    """.git/worktrees/*/gitdir → worktree kokleri. Hata olursa BOS kume (dar davranis).
    Govde tools/mimar-kod-kilidi.py ile BIREBIR AYNI — bilerek KOPYALANDI: ortak modul
    tek ariza noktasi olurdu (iki kapi birden bozulur) ve import yolu kancanin cwd'sine
    bagimli olurdu."""
    kokler = set()
    try:
        for ad in os.listdir(GIT_WORKTREE_KAYIT):
            gitdir = os.path.join(GIT_WORKTREE_KAYIT, ad, "gitdir")
            try:
                with open(gitdir, encoding="utf-8") as f:
                    icerik = f.read().strip()
            except Exception:
                continue
            if not icerik:
                continue
            kok = os.path.normpath(os.path.dirname(icerik))
            if kok and kok != "/":
                kokler.add(kok)
    except Exception:
        return set()
    return kokler


YORUMLAYICI = re.compile(
    r"^(python|python2|python3(\.\d+)?|pypy3?|node|nodejs|deno|bun|ts-node|tsx|"
    r"sh|bash|zsh|ksh|dash|ruby|perl|php|osascript)$"
)

ICRA_UZANTILARI = (
    ".py", ".pyw", ".js", ".mjs", ".cjs", ".ts", ".tsx",
    ".sh", ".bash", ".zsh", ".command", ".rb", ".pl",
)

# === 22 TEM / 18 AGU K168 H1 / 20 AGU K258 / 28 AGU SINIF ISI ===
# 🔴 BU ADLAR ARTIK TANIM DEGIL, TEK KAYNAGA ACILAN PENCEREDIR. Kanonik yollar,
# izinli bayraklar ve konumsal argumanlar `tools/serbest_cagrilar.py:SEKILLER`de
# yasar; burada yalnizca eski adlarla erisim korunur (geriye uyum). Bir yolu BURADA
# degistirmek hicbir seyi degistirmez — kaynagi degistir.
DURUM_YOL = SC.DURUM_YOL
D1_YOL = SC.D1_YOL
DEFTER_ROTASYON_YOL = SC.DEFTER_ROTASYON_YOL
DEFTER_ROTASYON_DEFTER = SC.DEFTER_ROTASYON_DEFTER
DEFTER_ROTASYON_ARSIV = SC.DEFTER_ROTASYON_ARSIV
KUTU_ARSIVLE_YOL = SC.KUTU_ARSIVLE_YOL
CIP_BEKCI_YOL = SC.CIP_BEKCI_YOL

# === 28 AGU 2026 (K304-BOOTSTRAP) — KAPI DAGITIM KURUCUSU: ADLI SERBEST KOL =====
# OLCULEN KILIT (28 Agu, IKI TARAFTAN BIRDEN — tahmin degil, ikisi de kosturularak):
#   * KraL evinde  -> R2 (argumanlarda repo DISI yol). '--ev /Users/okan/dev/pruvo-hasat'
#     TANIMI GEREGI repo disidir: kurucunun ISLEVI kardes eve yazmaktir. Yani kurucu,
#     dogru calistigi icin reddediliyordu.
#   * kardes evde  -> R2 + F. Kurucunun KENDISI (kanonik tools/kapi-dagitim-kur.py) o evin
#     repo agacinin DISINDADIR; govde tek kaynakta yasadigi icin baska turlu olamaz.
# Sonuc: YENI kapiyi kuracak komut, HENUZ KURULMAMIS/BAYAT eski kapi tarafindan bloke
# ediliyordu (MaCiT 27 Agu'da KURU kosumda bile RED aldi). Klasik BOOTSTRAP KILIDI: kilit,
# kendi anahtarini iceride birakiyor.
#
# 🔴 KOVA ADLIDIR, TURETILMISTIR, TEK ARACI KAPSAR — KAPI GEVSETILMEDI:
#   * kovaya YALNIZ kanonik `tools/kapi-dagitim-kur.py` girer, TAM ESITLIKLE ve MUTLAK
#     yolla. basename/goreli ad KABUL EDILMEZ — aksi halde 'kapi-dagitim-kur.py' adli HER
#     betik repo-disi bir muafiyet ANAHTARI olurdu (ISCI_SARMALAYICI_YOLU'nun 27 Tem'de
#     ogrendigi ders).
#   * muafiyet YALNIZ R2 ve F kollarini, YALNIZ o cagri icin susturur. C (satir-ici kod),
#     A2 (tehlikeli env), AGENT-KAPISI, isci sarmalayici kapisi ve K318 ROL EKSENI AYNEN
#     kosar -> ANA oturumda kurucu HALA RED alir (PY_NODE kolu R2'den ONCE reddeder).
#     Fail-closed KORUNDU; muafiyet bir "her seye izin" kolu DEGILDIR.
#   * disari cozulen HER token denetlenir, `dis_yol`un dondurdugu ILKI degil: her biri ya
#     kanonik kurucunun kendisi ya da KAYITLI bir EV KOKU olmalidir. Biri bile bu kumenin
#     disinda kalirsa muafiyet YOKTUR.
#   * ev kumesi ve kaynak kok BURADA ELLE YAZILMAZ; `tools/kapi_dagitim.py:EVLER`den
#     CALISMA ANINDA turetilir ([[ikiz-tanim-sessiz-ayrisma]]). Modul okunamazsa muafiyet
#     YOK (fail-closed) — olculemeyen bir kume "izinli" sayilmaz.
KAPI_DAGITIM_KURUCU_ADI = "tools/kapi-dagitim-kur.py"
# 🔴 16 EYL 2026 (K336) — KOVA "KURUCU" DEGIL "DAGITIM AILESI"dir.
# OLCULEN ARIZA (16 Eyl, dogrudan cagri, ANA ve CIP oturumu AYNI sonucu verdi):
#   `python3 tools/kapi-dagitim-kapisi.py --ev /Users/okan/dev/pruvo-hasat` -> deny (R2)
#   `python3 tools/kapi-dagitim-kapisi.py --filo`                           -> allow
# Yani dagitimin KURULUM ayagi muaf, DOGRULAMA ayagi degildi: bir evi kurabiliyor ama
# kurdugunu OLCEMIYORDUN. Kusur tekil bir arac adi degil KOVANIN TANIMIYDI — kova tek bir
# betige capalanmisti. K258'in ogrettigi sinif burada aynen tekrarliyordu: `kapi_dagitim.py`
# shim'in ICINE `python3 .../kapi-dagitim-kapisi.py --ev <kok>` CARESINI basiyor, kapi ayni
# komutu reddediyordu — kapi cozumu soyluyor, kapi cozumu reddediyor.
# Kova hala ADLIDIR ve TURETILMISTIR: kume BURADA ELLE genisletilmez, iki kanonik arac da
# `kapi_dagitim.KAYNAK_KOK`a gore TAM ESITLIKLE cozulur; basename/goreli ad KABUL EDILMEZ
# ve "disari cozulen HER token kayitli ev koku olacak" sarti AYNEN korunur.
KAPI_DAGITIM_ARAC_ADLARI = (
    KAPI_DAGITIM_KURUCU_ADI,               # kurulum ayagi
    "tools/kapi-dagitim-kapisi.py",        # dogrulama/olcum ayagi (K336)
)


def _kapi_dagitim_evreni():
    """({kanonik dagitim araclari}, {kayitli ev kokleri}) — TEK KAYNAK tools/kapi_dagitim.py.

    Fail-closed: modul bulunamaz/okunamaz/sozlesmesi degismisse (frozenset(), set()) doner
    ve muafiyet ISLEMEZ. Kaynak kok de modulden okunur; bu sayede kural BES KARDES EVDE de
    ayni araclari tanir (shim REPO_ONEKI'yi eve cevirir, KAYNAK_KOK'u cevirmez)."""
    try:
        tools = os.path.dirname(os.path.abspath(__file__))
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import kapi_dagitim as _KD
        kok = _KD.KAYNAK_KOK
        kokler = set()
        for _kayit in _KD.EVLER:
            kokler.add(os.path.normpath(_kayit[1]))
        if not kok or not kokler:
            return (frozenset(), set())
        return (frozenset(os.path.normpath(kok + "/" + a)
                          for a in KAPI_DAGITIM_ARAC_ADLARI), kokler)
    except Exception:
        return (frozenset(), set())


def _kapi_dagitim_muaf(ad, argumanlar, cwd):
    """R2/F kollari icin ADLI muafiyet. True = bu cagri kanonik kapi dagitim KURUCUSUDUR
    ve argumanlarindaki repo-disi yollarin HEPSI kayitli ev koku (ya da kurucunun kendisi).

    MENZIL = CAGRI YERI ([[kapinin-menzili-cagri-yeridir]]): bu yuklem R2 ve F'nin cagri
    yerinde TUKETILIR, kurallarin kendisi DEGISMEZ. Dizge eslemesi YAPILMAZ — komut metni
    degil, COZULMUS yollar olculur ([[n2b-kapisi-dizge-olcer]])."""
    if not re.match(r"^python3(\.\d+)?$", ad):
        return False
    if not argumanlar:
        return False
    araclar, ev_kokleri = _kapi_dagitim_evreni()
    if not araclar:
        return False
    # 1) CAGRILAN BETIK kanonik dagitim aracı olacak (ilk bayraksiz token, TAM ESITLIK).
    betik = None
    for t in argumanlar:
        if t.startswith("-"):
            continue
        betik = t
        break
    if betik is None or _coz(betik, cwd) not in araclar:
        return False
    # 2) DISARI COZULEN HER token izinli kumede olacak (ilki degil, HEPSI).
    izinli = set(ev_kokleri)
    izinli.update(araclar)
    for t in argumanlar:
        adaylar = []
        if t.startswith("-"):
            if "/" in t:
                adaylar.append(t)
                adaylar.append(t[t.index("/"):])
            if "=" in t:
                adaylar.append(t.split("=", 1)[1])
        elif "/" in t or t.startswith("."):
            adaylar.append(t)
        for aday in adaylar:
            if not aday:
                continue
            if "/" not in aday and not aday.startswith("."):
                continue
            if repo_ici(aday, cwd):
                continue
            if _coz(aday, cwd) not in izinli:
                return False
    return True

# === 20 AGU 2026 (K258) — "DEFTER BAKIMI" KOVASI ===========================
# OLCULEN ARIZA: kota kapilarinin BASTIGI carenin kendisi mimarin komut
# kumesinde YASAKTI. `defter-kota-kapisi.py` "CARE: ... defter-rotasyon.py ...
# --tavan-kaynaktan --isaretciye-indir" basiyordu ama K168 H1 kolu HER bayragi
# kesiyordu; `kutu-arsivle.py` kapida HIC gecmiyordu (genel `return False`).
# Sonuc: kapi cozumu soyluyor, kapi cozumu reddediyor — defter/kutu yedi-sekiz
# tur ELLE kirpildi.
#
# 🔴 KOVA ADLIDIR VE TURETILMISTIR, KAPI TOPTAN GEVSETILMEDI:
#   * yalniz IKI arac (defter bakimi araci) girer,
#   * her aracin izinli bayrak kumesi TAM ESITLIKLE tanimlidir,
#   * kumenin DISINDAKI her bayrak RED (serbest-bicim bayrak YOK),
#   * konumsal argumanlar kanonik yola TAM ESITLIKLE dogrulanir.
# Kapinin olcum/icra yasaginin GERI KALANI (curl / sort / tail / head / find /
# wc ve genel python) GEVSETILMEZ — bu kova onlara DOKUNMAZ.
# 🔴 28 AGU SINIF ISI: bu iki sozluk KALDIRILDI. Bayrak/konum kumeleri artik
# `serbest_cagrilar.SEKILLER`de CAGRI SEKLI olarak yasar ve kararla RED METNI ayni
# yapidan turer. Geriye uyum icin ayni bicimde bir GORUNUM turetilir — bu bir ikinci
# tanim DEGIL, tek kaynagin okunmasidir (kaynaktan bir sekil duserse gorunum de duser).
def _bakim_gorunumu(kok=None):
    """{arac_yolu: frozenset(bayraklar)} ve {arac_yolu: konumlar} — TUReTILMIS.

    🔴 10 EYL — `kok`: gorunum de EVE gore koklendirilir. Kanonik tabloyu HAM
    okumak, bu dosyada ev ekseninin son KOR noktasi olurdu: kardes evde gorunum
    KraL'in yollarini tasirdi ([[tuketici-yazilirken-tum-okuyucular-sayilir]]).
    Kabul testi (`serbest-kume-ev-ekseni-test.py` :: E7) tam bunu olcer."""
    bayraklar, konumlar = {}, {}
    for s in SC.eve_gore(kok):
        bayraklar[s.arac] = frozenset(bayraklar.get(s.arac, frozenset())) | s.tum_bayraklar
        # En COK konumsal argüman isteyen sekil kanonik gorunumdur.
        if s.arac not in konumlar or len(s.konumlar) > len(konumlar[s.arac]):
            konumlar[s.arac] = s.konumlar
    return bayraklar, konumlar

# === 28 AGU 2026 (K343-SINIF-KAPISI) — BEKCI KOVASI ===========================
# NEDEN AYRI KOVA: bekci (`~/.claude/cron/cip_dogum_bekcisi.py`) REPO DISINDA
# yasar; DEFTER_BAKIMI_BAYRAKLARI'na koymak, R2/F kollarini kirma gerektirirdi.
# Onun yerine AYNI sabit kalibinin yaninda durur ve asagidaki _bilinen_arac_*
# yardimcilari iki kumeyi TEK ILISKI olarak okur — karar veren ve metin ureten
# ayni sozlukten beslenir, drift olusamaz.
#
# Bekci cagrisi TEK aracin kendisi (cip_dogum_bekcisi.py), iki kollu:
#   `--teslim-karari`               — kanit/teslim kararini okur, ek arguman almaz
#   `--teslim-kaydet [--anahtar X]  — teslim kaydini yazar (--anahtar/--task-id/--sebep
#     [--task-id Y] [--sebep Z]]      opsiyonel; bekcinin argparse'i store_true + default=None)
# Bu kol kumesi disindaki HER bayrak (--teslim-iptal, --bypass, --kuru ...) RED.
# Konumsal arg bekci almaz (kanit/saat dizini bekcinin TEK KAYNAGI).
BEKCI_YOL = SC.CIP_BEKCI_YOL

# 🔴 K344 MERGE (28 Agu) — main'in K343 kolu BEKCI_BAYRAKLARI'ni BURAYA ELLE
# yaziyordu; o kume `serbest_cagrilar.SEKILLER`de ZATEN duruyor (bekci-teslim-karari
# + bekci-teslim-kaydet). Elle kopyayi birakmak, K343'un kendi gerekcesindeki
# "ikinci elle kopya" tabanini geri acardi — bu yuzden kume artik TURETILIR.
DEFTER_BAKIMI_BAYRAKLARI, DEFTER_BAKIMI_KONUMLARI = _bakim_gorunumu(EV_KOKU_CAPASI)
# FAIL-CLOSED: bekci sekli KAYNAKTAN DUSERSE kova BOS kalir (KeyError ile
# COKMEZ) — cagri RED'e doner ve adi turetilmis metinden de duser. Mutant
# bataryasi tam bu yolu olcer; cokme, "mutant ulasmadi"yi maskelerdi.
BEKCI_BAYRAKLARI = ({BEKCI_YOL: DEFTER_BAKIMI_BAYRAKLARI[BEKCI_YOL]}
                    if BEKCI_YOL in DEFTER_BAKIMI_BAYRAKLARI else {})

# Tek-anahtar birlesik sozluk: karar metni + test + CARE tek yerden okur.
# (Bekci ZATEN gorunumun icinde; `update` yalniz K343'un okuyucu sozlesmesini
# korur — sozluk tek kaynaktan, SEKILLER'den doludur.)
_BILINEN_BAYRAK_HARITASI = {}
_BILINEN_BAYRAK_HARITASI.update(DEFTER_BAKIMI_BAYRAKLARI)
_BILINEN_BAYRAK_HARITASI.update(BEKCI_BAYRAKLARI)


def _bilinen_arac_bayraklari(arac_yolu):
    """TUM bakim kovalarinin bayrak haritasi (TEK KAYNAK)."""
    return _BILINEN_BAYRAK_HARITASI.get(arac_yolu)

# K344 MERGE NOTU (28 Agu): main'in K343 kolu burada iki yardimci tutuyordu
# (`_bakim_bayraklari_izinli` / `_bakim_konumlari_izinli`). O yardimcilar
# `serbest_cagrilar._sekil_uyuyor` TARAFINDAN KAPSANDI ve daha DAR: tekrarlanan
# bayrak, kume disi bayrak, '='li yazim ve kanonik olmayan konumsal yol AYNEN
# RED kalir; ustune deger alan bayragin DEGERI de denetlenir (`_deger_guvenli`:
# '/' iceren ya da '.' ile baslayan deger RED) — K343'un bekci kolundaki
# "flag degeri yol OLAMAZ" korumasi bu yolla KORUNDU, bayraga BAGLI olarak.

# Olcum / dosya-tarama komutlari: bunlar mimarin elinden kacan siniftir (boyut, sayim,
# arama, icerik dokme). Komut zincirinin HERHANGI bir segmentinde (pipe dahil —
# segmentlere_ayir '|'den boler) argv0 olarak gorunurse RED. Olcum = iscinin isi.
OLCUM_KOMUTLARI = {
    "du", "df", "ps", "top", "vm_stat", "memory_pressure", "sysctl", "find",
    "wc", "head", "tail", "sed", "awk", "sort", "stat", "file",
}


# === 27 AGU 2026 (K320) — RED METNINDEKI KUME ARTIK TURETILIR ====================
# OLCULEN ARIZA (taban: DRIFT=9): kapinin insan-okur "SERBEST / REDDEDILEN" metni
# ELLE yazilmis IKINCI KOPYAYDI ve KARAR VEREN yapidan ayrismisti:
#   * python ekseni: makine 4 komuta izin veriyordu (durum.py, d1-sync.py,
#     defter-rotasyon.py, kutu-arsivle.py) — metin "yalniz IKI komut" diyordu.
#     20 Agu'da K258 kovayi ACTI, metin 7 gun boyunca KAPALI dedi.
#   * olcum ekseni: makine 16 komut reddediyordu — metin 9 tanesini sayiyordu
#     (df/file/memory_pressure/stat/sysctl/top/vm_stat metinde YOKTU).
# BEDELI TEK BIR YAZIM HATASI DEGILDI: mimar kendi kapisinin bastigi CAREYI okudu,
# metne inandi, "care oteki kapida olu" hukmunu verdi ve defter uc kosum boyunca
# TAVANIN USTUNDE kaldi. Metin YANLIS BILGI verdigi surece kapi, dogru karar verse
# bile okuyani YANLIS YOLA sokar.
#
# 🔴 SINIF KURALI (tekil yama DEGIL): kapinin red metninde adi gecen her SERBEST ya
# da YASAK kume, karari VEREN yapidan TURETILIR — ikinci kez ELLE YAZILMAZ.
# 🔴 NOBETCI YOK (ACIK KALEM, 11 Eyl 2026). Eski satir "Nobetci: serbest-kume-tekkaynak-
# test.py (mutasyonlu; CI'da kosar)" diyordu; o dosya ca8c3815 ile SILINDI (28 Agu
# supurmesi) ve yerine hicbir sey konmadi — yani bu SINIF KURALI 11 Eyl itibariyla
# OLCULMUYOR. Bugun canli olan tek komsu kol `tools/serbest-kume-ev-ekseni-test.py`dir
# ve BASKA bir ekseni olcer (EV koku + kabuk yonlendirme eki), red metninin TURETILMIS
# olup olmadigini DEGIL. Varlik ekseni: `tools/hayali-nobetci-kapisi.py`.
# Ilgili ders: [[ayni-alan-iki-hukum-biri-sessiz]] · [[ikiz-tanim-sessiz-ayrisma]]

def _kisa(yol):
    """Mutlak arac yolunu okunur kisa ada indirger — TEK KAYNAK: serbest_cagrilar."""
    return SC._kisa(yol)


def serbest_python_metni(kok=None):
    """Mimar tarafinda SERBEST python cagrilarinin insan-okur listesi — TURETILMIS.

    Kaynak, `_py_izinli`nin okudugu yapinin TA KENDISIDIR: `serbest_cagrilar.SEKILLER`.
    Kaynaktan bir SEKIL DUSERSE hem cagri REDDEDILIR hem de bu metinden DUSER — ikisi
    ayni yapidan besleniyor, ayrisamazlar. 28 AGU: turetim artik ARAC ADIYLA degil
    CAGRI SEKLIYLE (bayraklar + konumsal argumanlar dahil) yapilir."""
    return SC.serbest_python_metni(kok)


def olcum_komut_metni():
    """Mimar tarafinda REDDEDILEN olcum komutlarinin listesi — OLCUM_KOMUTLARI'ndan
    TURETILIR. Metne elle komut eklemek/cikarmak artik MUMKUN DEGIL."""
    return "/".join(sorted(OLCUM_KOMUTLARI))

# python/node ailesi — mimar tarafinda YALNIZ iki izinli komut, digeri RED (araç/test
# kosumu iscinin isi). sh/bash/ruby/perl/php/osascript bu kisitin DISINDA (asagida
# satir-ici + repo-disi betik denetimi ile ele alinir).
PY_NODE = re.compile(r"^(python|python2|python3(\.\d+)?|pypy3?|node|nodejs)$")

# Basa yapisabilen zararsiz sarmalayicilar — soyulur, arkasindaki gercek komuta bakilir.
SARMALAYICI = {"env", "command", "exec", "nohup", "time", "caffeinate", "stdbuf", "nice"}

SURUM_BAYRAKLARI = {"--version", "-V", "--help", "-h", "-v"}
SATIR_ICI = {"-c", "-e", "--eval", "--eval-file", "-p", "--print", "-"}

# === 26 TEM (BaBa hukmu): emekli motor KOSULSUZ RED -> KALITE KAPISI ===
# emekli motor'e is DEVRETMEK mimarin isidir; devretmenin KABUL KAPISI sonucun bir DOSYAYA
# yazilmasidir (skill: isci-devri). Bayrak TAM TOKEN esitligiyle aranir — bitisik kisa
# form ('-o/tmp/x.txt') BILEREK kabul edilmez: clap/argparse ayristirmasini taklit etmek
# bu repoda uc onarim turu boyunca delik uretti; supheli form = RED (fail-closed).
EMEKLI_MOTOR_CIKTI_BAYRAKLARI = {"-o", "--output-last-message"}
EMEKLI_MOTOR_CIKTI_ONEKI = "--output-last-message="
# Zararsiz GOZLEM cagrilari (icra degil): yalnizca KALAN TUM tokenlar bunlardansa gecer.
# 27 TEM: ayri liste tutmak asimetri uretmisti ('-V' geciyor, '-v' gecmiyordu) —
# SURUM_BAYRAKLARI ile AYNI SINIF, tek kaynak; iki liste artik ayrisamaz.
EMEKLI_MOTOR_GOZLEM_BAYRAKLARI = SURUM_BAYRAKLARI
# 27 TEM ALT-KOMUT KAPISI (FAIL-CLOSED): doktrin "emekli motor EXEC" der. 'resume' etkilesimli
# TUI'yi surdurur = mimarin KENDI ELIYLE is yapmasi (delegasyon DEGIL); 'mcp'/'login' de
# delege degil. Beyaz liste TEK elemanli ve KAPALI: gelecekte cikacak her yeni alt-komut
# VARSAYILAN RED alir (bilinmeyeni gecirmek = kapiyi zamanla bosaltmak).
EMEKLI_MOTOR_IZINLI_ALTKOMUT = "exec"
# 27 TEM (2. tur) SURUM DAMGASI — tools/mimar-kapi-kur.py --emekli-motor-kurali bu dizeyi
# arayarak "bu evde SIKILASTIRILMIS emekli motor kurali var mi" sorusunu MAKINE olarak yanitlar
# (idempotans + 6 ev dogrulamasi). Kurali degistirirsen damgayi da yukselt.
# 17 AGU K159: 4 yeni kural eklendi (pencere bitisi + model bayragi zorunlu + amiral
# yasak + bilinmeyen fail-closed) -> damga yukseldi.
EMEKLI_MOTOR_KURAL_SURUMU = "17agu-1"

# ===================== 28 TEM: AGENT-KAPISI (BaBa/Senyor Advisor hukmu) =====================
# ASIMETRI TESHISI: mimar bir Claude iscisi (Agent/Task araci) acmak SIFIR surtunmeliyken,
# dogrudan 'emekli motor exec' cagrisi cikti-dosyasi sarti (_emekli_motor_karari) tasimak ZORUNDA. Sonuc:
# MAKINE pahali yolu (Claude isci) tesvik edip ucuz yolu (emekli motor) cezalandiriyor. Bu kapi
# asimetriyi kapatir: mimar ANA oturumu (agent_id BOS) bir Claude iscisi acarken verdigi
# prompt/spec icinde su BEYAN SATIRI YOKSA cagri REDDEDILIR:
#     isci-muafiyet: <is tanimi> — <sinif>
# <sinif> = isin neden emekli motor'e VERILEMEDIGINI beyan eden yasak-sinif (isci-devri yasak
# listesi). Boylece Claude iscisi acmaya da emekli motor kadar TEK SATIR surtunme konur.
#
# MUAFIYETLER (kapi bunlara DOKUNMAZ):
#   1. agent_id DOLU (ISCI) her cagri TAM muaf — main() basinda zaten cikilir; kural
#      yalniz mimar ANA oturumuna (agent_id bos).
#   2. Agent/Task DISINDAKI hicbir arac etkilenmez (tool_name kapisi; Bash/Write/... eskisi gibi).
#   3. Mevcut '-o' emekli motor kurali + tum kilit/icra kurallari AYNEN korunur (regresyon 0).
AGENT_ARACLARI = {"Agent", "Task"}
# Yasak-sinif token'lari (isci-devri yasak listesi). Bunlardan BIRI ayractan HEMEN sonra gelmeli.
AGENT_SINIFLARI = (
    "görsel", "gorsel",
    "sessiz-hata",
    "muhakeme",
    "ölçüm", "olcum",
    "güvenlik", "guvenlik",
    "şema", "sema",
    # 15 Ara 2026 (Okan onayi, BaBa 18:1x ④): m3 BITTI; mekanik is artik modeli yazili
    # (haiku/sonnet) Claude iscisine gider -> "mekanik" gecerli beyan sinifidir.
    "mekanik",
)
# 15 Ara 2026 (ayni karar ④): Agent/Task cagrisi `model:` alanini ACIKCA tasir. Bos/eksik
# model = evin varsayilan (pahali) modeli -> beyan olsa da RED. ISCI (agent_id dolu) muaf.
AGENT_MODEL_YOK_GEREKCE = (
    "AGENT-KAPISI (15 Ara): Agent/Task çağrısında `model:` alanı BOŞ. m3 bitti; işçi modeli "
    "her açılışta AÇIKÇA yazılır (haiku = sayım/log/dönüşüm/tarama/rapor · sonnet = kurallı "
    "kod/panel/taslak · opus = sessiz-hata sınıfı). Çağrıya model: \"haiku\" | \"sonnet\" | "
    "\"opus\" ekle."
)
# TEK makine-aranabilir regex (parser taklidi YOK — tek kaba tarama, fail-closed):
#   'isci-muafiyet:'  (etikette buyuk/kucuk DUYARSIZ — re.IGNORECASE)
#   + [^\S\n]*         (bosluk/tab esnek; NEWLINE degil -> kural TEK SATIRDA)
#   + \S               (is tanimi BOS OLAMAZ: en az bir bosluk-disi karakter)
#   + [^\n]*?          (is metninin kalani, LAZY, tek satir — '.' DOTALL degil)
#   + [—–-]            (ayrac: em-tire '—' / en-tire '–' / tire '-'; ucune tolerans)
#   + [^\S\n]*         (ayrac ile sinif arasi yalniz bosluk)
#   + (SINIF)          (yasak-sinif token'i ayractan HEMEN sonra)
# re.IGNORECASE: hem etiket hem sinif buyuk/kucuk duyarsiz. DOTALL YOK -> beyan tek satir.
AGENT_MUAFIYET_RE = re.compile(
    r"isci-muafiyet:[^\S\n]*\S[^\n]*?[—–-][^\S\n]*(?:" +
    "|".join(re.escape(s) for s in AGENT_SINIFLARI) + r")(?![\w-])",
    re.IGNORECASE,
)
# SURUM DAMGASI — tools/mimar-kapi-kur.py --agent-kapisi bu dizeyi arayarak "bu evde
# AGENT-KAPISI kurali var mi" sorusunu MAKINE olarak yanitlar (idempotans + 6 ev). Kurali
# degistirirsen damgayi da yukselt.
AGENT_KURAL_SURUMU = "15ara-1"
# emekli motor reddindeki gibi: AGENT reddinde GEREKCE_SONU KULLANILMAZ ("bu isi isciye delege et"
# der — oysa AGENT cagrisi ZATEN isci acma girisimi). Yerine IKI CIKISI net soyleyen kuyruk.
AGENT_SINIF_LISTESI = " / ".join(AGENT_SINIFLARI)
AGENT_ORNEK_SINIF = AGENT_SINIFLARI[0]
AGENT_GEREKCE = (
    "AGENT-KAPISI (28 Tem): mimar ANA oturumu bir Claude iscisi (Agent/Task) açıyor ama "
    "prompt/spec içinde 'isci-muafiyet:' BEYAN SATIRI YOK. Doktrin: Claude işçisi açmak da "
    "doğrudan bir dış işçi çağrısı kadar TEK SATIR sürtünme taşır (asimetri kapatıldı). "
    "İKİ ÇIKIŞ: (a) İŞİ UCUZ KATA VER → skill: isci-devri (~/.claude/cron/isci.sh "
    "<motor> <EV_KOKU> <SPEC_DOSYASI> [ETIKET]); VEYA (b) prompt'a şu satırı EKLE: "
    "'isci-muafiyet: <iş tanımı> — {ornek}' (geçerli sınıf jetonları: {liste} — "
    "isci-devri yasak listesi)."
).format(ornek=AGENT_ORNEK_SINIF, liste=AGENT_SINIF_LISTESI)


# 🔴🔴 11 EYL 2026 — OKAN EMRI: "tum tikayicilari kaldir".
# `_sert_blok_gerekcesi()` bir RED GEREKCESIYDI: KraL (`pruvo`) ve MaCiT
# (`pruvo-hasat`) evlerinde Claude iscisi `PRUVO_CLAUDE_ISCI_IZNI=OKAN`
# olmadan KOSULSUZ reddediliyordu.
# OLCULEN TERS TESVIK: N2B parti kapisi ucuz kata (m3) inen yolu da
# kesiyordu; iki kol birlesince **ucuz kat da pahali kat da KAPALI** kaldi ve
# haftalarca kimse hicbir kata is veremedi (Okan: "haftalardir sen dahil hic
# kimse dogru duzgun m3 kullanmiyor").
# YENI HUKUM: motor secimi **RAPOR EDILIR, ENGELLENMEZ**. Maliyet ekseni
# zaten MOTOR ORANI ile olculuyor; olcum icin reddetmeye gerek yok.
# 🔴 KALDIRILAN SEY YALNIZ KOSULSUZ RED'DIR. `isci-muafiyet:` BEYAN sarti
# YERINDE DURUYOR (asagida): o bir kilit degil, tek satirla kendi kendine
# karsilanan bir ISARETLEMEDIR ve "hangi is pahali kata gitti" sorusunu
# olculebilir tutar.
def _sert_blok_tanisi(ne):
    """Eski SERT BLOK'un yerine gecen TESHIS. Karar TASIMAZ, yalniz SAYAR.

    🔴 stderr'e yazilir ve `MOTOR-SECIMI` jetonu tasir: jeton, "pahali kat
    kullanildi mi" sorusunu `grep`le cevaplanabilir kilar. Reddin yerine
    SESSIZLIK konsaydi, kaldirmanin bedeli bir daha olculemezdi — bugunku
    arizanin ta kendisi (`grep -c N2B isci.log` = 0)."""
    try:
        sys.stderr.write(
            "MIMAR-KAPISI MOTOR-SECIMI=claude ev=%s izin=%s arac=%s "
            "(13 Agu sert blok 11 Eyl'de KALDIRILDI — RED degil RAPOR)\n"
            % (EV_ADI,
               os.environ.get("PRUVO_CLAUDE_ISCI_IZNI") or "-",
               ne))
    except Exception:
        pass


def _agent_gorulen_sinif(prompt):
    """Beyan satirindaki ayraç-sonrasi ilk jetonu yalniz red tanisi icin ayiklar."""
    etiket = "isci-muafiyet:"
    for satir in prompt.splitlines():
        konum = satir.lower().find(etiket)
        if konum < 0:
            continue
        kalan = satir[konum + len(etiket):]
        ayrac = max(kalan.rfind("—"), kalan.rfind("–"), kalan.rfind("-"))
        if ayrac < 0:
            return "<ayrac-yok>"
        parcalar = kalan[ayrac + 1:].strip().split()
        return parcalar[0] if parcalar else "<bos>"
    return "<bulunamadi>"


# ============ 27 EYL 2026 — J2 §7.1: BEYAN YOKSA JEV MOTOR SECIMI (cip KraL-JevGomulu-27Eyl) ====
# J2 §7.1: "sinif jetonu mimarin beyanidir; yerini bu karar alir". Beyan satiri YOKSA karar
# EyLuL'un genel kancasinin (~/.claude/jev/motor-secimi.py) KENDI fonksiyonlarindan gelir:
#   yargi / sessiz_hata  >= esik -> GECER
#   mekanik              >= esik -> RED, metin motor-secimi GEREKCE_SABLON'u (BIREBIR, basliksiz)
#   esik alti / Jev yok / ariza / butce asimi / muaf ajan -> None -> bugunku beyan sarti (fail-closed)
# 🔴 IKINCI KOPYA YOK ([[ikiz-tanim-sessiz-ayrisma]]): soru/secenek/esik motor-secimi-soru.json'dan
# (modulun _soru_yukle'si), gorev metni gorev_metni, donus hukmu gorev_doner_mi, asim etiketi
# _asim_tara, muafiyet _muaf_mi, jev.py yolu _jev_modul_yukle, butce BUTCE_SANIYE, red metni
# GEREKCE_SABLON. PRUVO'da Jev adaptoru YAZILMAZ; esik jev.py'nin insan_onayi'sindan okunur.
# 🔴 BUTCE KENDI IPLIGIMIZDE (daemon): motor-secimi'nin _jev_cagir_butceli'si ThreadPoolExecutor
# kullanir; OLCULDU (27 Eyl, 7 sn'lik sahte karar): cagri 4,0 sn'de doner ama surec cikista iplige
# katilir -> kanca 7,04 sn yasar. Daemon iplik cikista beklenmez -> acilisa ek <= BUTCE_SANIYE.
# 🔴 AYNI OLAYDA IKI JEV CAGRISI (olculdu, kabul edildi): motor-secimi ayni PreToolUse olayinda
# PARALEL kosar; kaydi (jev-kayit/motor-secimi-<ay>.jsonl) gorev metni/ozeti ya da tool_use_id
# TASIMAZ -> bizim kararimiz anindaki satirla eslestirilemez. Import + kendi cagrimiz.
# 🔴 [GEÇER: yargi|sessiz_hata] ASIM ETIKETI beyan sayilir: motor-secimi'nin red metni mimara
# TAM BUNU yazmasini soyler; PRUVO onu tanimasaydi ayni metinle ikinci kez RED donerdi (dongu).
MOTOR_SECIMI_YOLU = "/Users/okan/.claude/jev/motor-secimi.py"
# Yalniz SIKILASTIRIR: "kapali" -> Jev hic sorulmaz, bugunku beyan sarti (testlerin agsiz kolu).
AGENT_JEV_ORTAM = "PRUVO_AGENT_JEV"
AGENT_JEV_GECEN_SINIFLAR = ("yargi", "sessiz_hata")
AGENT_JEV_ETIKET = "mimar-icra-kapisi"


class _HamGerekce(str):
    """GEREKCE_BASI eklenmeden basilan red metni (motor-secimi ile BIREBIR ayni kalsin diye)."""


def _jev_tani(karar, sinif=None, olasilik=None):
    """stderr'e TEK SATIR tani; karar TASIMAZ. `JEV-MOTOR karar=` jetonu grep'le sayilir."""
    try:
        sys.stderr.write("MIMAR-KAPISI JEV-MOTOR karar=%s sinif=%s olasilik=%s\n"
                         % (karar, sinif if sinif is not None else "-",
                            olasilik if olasilik is not None else "-"))
    except Exception:
        pass


def _motor_secimi_yukle():
    spec = importlib.util.spec_from_file_location("motor_secimi_pruvo_kapi", MOTOR_SECIMI_YOLU)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _jev_butceli(jev, istek, butce):
    """jev.karar'i daemon iplikte kosar; butce asilirsa None (surec cikista BEKLEMEZ)."""
    kutu = {}

    def _is():
        try:
            kutu["sonuc"] = jev.karar(istek, etiket=AGENT_JEV_ETIKET)
        except Exception:
            pass

    iplik = threading.Thread(target=_is, daemon=True)
    iplik.start()
    iplik.join(butce)
    sonuc = kutu.get("sonuc")
    return sonuc if isinstance(sonuc, dict) else None


def _agent_jev_karari(girdi):
    """Beyan YOKKEN Jev motor secimi. Doner: "gecer" | _HamGerekce (RED) | None (beyan sarti)."""
    if os.environ.get(AGENT_JEV_ORTAM) == "kapali":
        _jev_tani("kapali")
        return None
    try:
        if not os.path.isfile(MOTOR_SECIMI_YOLU):
            _jev_tani("modul_yok")
            return None
        ms = _motor_secimi_yukle()
        ti = girdi.get("tool_input") or {}
        alanlar = [ti.get(a) or "" for a in ("description", "prompt", "subagent_type", "model")]
        if not all(isinstance(a, str) for a in alanlar):
            _jev_tani("girdi")
            return None
        description, prompt, subagent_type, model = alanlar
        asim = ms._asim_tara(description, prompt)
        if asim is not None:
            _jev_tani("asim", asim)
            return "gecer"
        muaf, _sebep = ms._muaf_mi(subagent_type, EV_ADI, model)
        if muaf:
            _jev_tani("muaf")
            return None
        soru = ms._soru_yukle(ms.SORU_DOSYASI_VARSAYILAN)
        if soru is None:
            _jev_tani("soru_yok")
            return None
        istek = {
            "tip": "secim",
            "metin": ms.gorev_metni(description, prompt),
            "soru": soru["soru"],
            "esik": soru["esik"],
            "secenekler": soru["secenekler"],
        }
        sonuc = _jev_butceli(ms._jev_modul_yukle(), istek, ms.BUTCE_SANIYE)
        if sonuc is None:
            _jev_tani("yok")
            return None
        secim = sonuc.get("secim")
        olasilik = sonuc.get("olasilik")
        insan_onayi = sonuc.get("insan_onayi")
        if (secim not in soru["secenekler"] or insan_onayi is not False
                or isinstance(olasilik, bool) or not isinstance(olasilik, (int, float))):
            _jev_tani("esik_alti", secim, olasilik)
            return None
        if ms.gorev_doner_mi(secim, insan_onayi):
            _jev_tani("dondu", secim, olasilik)
            return _HamGerekce(ms.GEREKCE_SABLON.format(olasilik=str(olasilik)))
        if secim in AGENT_JEV_GECEN_SINIFLAR:
            _jev_tani("gecti", secim, olasilik)
            return "gecer"
        _jev_tani("bilinmeyen", secim, olasilik)
        return None
    except Exception:
        _jev_tani("ariza")
        return None

# ============ 8 AGU: MCP-TARAYICI ICRA KAPISI (Okan teftisi K17, 2. ihtar) ============
# OLCULEN DELIK: 6 evin settings.json PreToolUse matcher'lari yalnizca 'Bash',
# 'Edit|Write|MultiEdit' ve 'Agent|Task' tutuyordu. Uc MCP tarayici sunucusunun ARAC
# ADLARI hicbir matcher'a ugramiyordu → mimar ANA oturumunda tarayici surmek SIFIR
# surtunmeliydi. Olculmus vaka: bir mimar 1 saatte baglaminin %58'ini ana dongude
# tarayici surerek yakti; her tur bir EKRAN GORUNTUSU tasir ve goruntu en pahali
# token sinifidir.
#
# KURAL: mimar ANA oturumunda (agent_id BOS) bu uc onekle baslayan HER arac REDDEDILIR;
# ISCI'de (agent_id DOLU) SERBEST.
#
# 🔴 KIMLIK TESPITI YENIDEN KULLANILIR, IKINCI MEKANIZMA YAZILMAZ: main() basindaki
# kimlik(girdi) == "ISCI" erken cikisi AGENT-KAPISI'nin da dayandigi TEK mekanizmadir;
# bu kural o cikisin ARDINDA durur, yani ayri bir 'isci mi' testi TASIMAZ. Ikiz tanim
# sessizce ayrisir (memory/ikiz-tanim-sessiz-ayrisma.md) — tek kaynak korunur.
#
# KAPSAM DAR TUTULUR (yanlis-pozitif = bu depoda YAYIN DURDURAN sinif; memory/
# kapi-kapsam-genisletme-tuzagi.md + tekil-yama-sinifi-kapatmaz.md): kural "mcp__ ile
# baslayan her sey" DEGIL, YALNIZ bu uc SUNUCU onekidir. mcp__visualize__*,
# mcp__Blender__*, mcp__ccd_session__*, mcp__scheduled-tasks__* vb. DOKUNULMAZ. Tek
# yonlu nobetci (yalniz "yakaliyor mu") olu nobetcidir; iki yon de olculur.
#
# PARSER TAKLIDI YOK (memory/mimar-kapi-parser-taklidi.md): tek soru "arac adi bu uc
# onekten biriyle BASLIYOR mu". Glob/joker genisletmesi, sunucu adi normalizasyonu,
# arac adi ayristirmasi YAPILMAZ. Karsilastirma buyuk/kucuk harf DUYARSIZDIR ve bu
# TEK KAYNAKTAN (asagidaki dongu) gelir — ayni sunucu adinin iki yazimi icin iki liste
# tutmak tam da ayrisan ikiz tanim olurdu.
MCP_TARAYICI_ONEKLERI = (
    "mcp__claude-in-chrome__",
    "mcp__Claude_Browser__",
    "mcp__Control_Chrome__",
)
# SURUM DAMGASI — tools/mimar-kapi-kur.py --mcp-kapisi bu dizeyi arayarak "bu evde
# MCP-TARAYICI kurali var mi" sorusunu MAKINE olarak yanitlar (idempotans + 6 ev
# dogrulamasi). Kurali degistirirsen damgayi da yukselt.
MCP_KURAL_SURUMU = "20agu-2"

# 🔴 20 AGU (Okan emri: "KraL ve MaCiT evlerinde tarayiciyi ac — ikinizi de ac"):
# TARAYICI EKSENI ARTIK EV BAZLI. Bu iki evde ana oturum tarayiciyi KENDI SURER;
# kalan dort evde 8 Agu kurali AYNEN durur.
#
# 🔴🔴 IKI EKSEN AYRIDIR VE AYRI KALIR — BIRLESTIRME YASAK:
#   · SERT_BLOK_EVLER (yukarida)   -> CLAUDE ISCISI / Agent-Task yasagi (13 Agu Okan
#     emri; tek kacis PRUVO_CLAUDE_ISCI_IZNI=OKAN). Okuyanlar: _agent_karari + _isci_karari.
#   · TARAYICI_ACIK_EVLER (burasi) -> MCP tarayici araclarinin ANA OTURUMDA serbestligi.
# Iki kume BUGUN AYNI IKI EVI sayiyor ama ZIT hukum tasiyor: ayni evde tarayici ACIK,
# Claude iscisi KAPALI. Bu yuzden "ayni liste, sadelestirelim" DAVRANIS DEGISTIREN bir
# hatadir. Kumeyi bosaltmak/silmek/otekiyle degistirmek ikinci yasagi SESSIZCE acar ve
# hicbir yesil test gostermez — bu depoda olculdu (memory/ad-iki-rolde-mutanti-golgeler.md,
# K229 M6/M7). Nobetciler: mimar-kapi-mutasyon-test.py M1 (kumeleri birlestir -> Claude
# yasagi kolu KIRMIZI, tarayici kolu YESIL) + M2 (tarayici kolunu geri al -> tarayici kolu
# KIRMIZI, Claude yasagi kolu YESIL).
#
# FAIL-CLOSED taraf BILEREK secildi: liste ACIK evleri sayar, kapali evleri DEGIL.
# Tanimadik/yeni bir ev adi -> tarayici KAPALI (yeni ev sessizce acilmaz).
TARAYICI_ACIK_EVLER = ("pruvo", "pruvo-hasat")

# 🔴 ACIK EVDE KURAL VAR, BLOK YOK — MALIYET DISIPLINI (Okan, 20 Agu): tarayicida ONCE
# METIN. `get_page_content` / `read_page` ile oku; EKRAN GORUNTUSU yalnizca aranan rakam
# metinden okunamiyorsa ve TEK KARE alinir. Goruntu EN PAHALI token sinifidir — olculen
# vaka: 1 saatte baglamin %58'i. Bu bir MAKINE KAPISI degil, mimarin uydugu KURALDIR;
# kapi acik evde RED URETMEZ, disiplini mimar tasir.
TARAYICI_MALIYET_KURALI = (
    "TARAYICI MALİYET DİSİPLİNİ (20 Ağu): önce METİN — `get_page_content` / `read_page`. "
    "Ekran görüntüsü YALNIZCA aranan rakam metinden okunamıyorsa ve TEK KARE. Görüntü en "
    "pahalı token sınıfıdır (ölçülen vaka: 1 saatte bağlamın %58'i)."
)

MCP_GEREKCE = (
    "MCP-TARAYICI KAPISI (8 Ağu · 20 Ağu ev bazlı): mimar ANA oturumu bir tarayıcı aracı "
    "çağırıyor ve BU EV tarayıcıya açık evler arasında DEĞİL (açık evler: " +
    " / ".join(TARAYICI_ACIK_EVLER) + "). Bu evde ana döngüde tarayıcı sürmek KAPALI — her "
    "tur ekran görüntüsü taşır ve görüntü EN PAHALI token sınıfıdır (ölçülen vaka: 1 "
    "saatte bağlamın %58'i). ÇÖZÜM: TARAYICIYI GÖRSEL-SINIF CLAUDE İŞÇİSİNE VER — ucuz "
    "motora VERİLMEZ (görsel = isci-devri yasak listesi). İŞÇİ ŞABLONU (Agent aracı: model sonnet "
    "+ isolation worktree + background), prompt'un ilk satırı: 'isci-muafiyet: tarayıcı "
    "ile <ne ölçülecek> — görsel'; spec'e ÇALIŞTIRILABİLİR kabul yaz (hangi URL'de hangi "
    "sayı ölçülecek), işçi ölçsün, sen SAYIYLA kapat. İşçi çağrılarında (agent_id dolu) bu "
    "kapı hiçbir kural uygulamaz — tarayıcı orada SERBESTTİR. " + TARAYICI_MALIYET_KURALI
)


def _mcp_tarayici_mi(tool_name):
    """Arac adi KAPSAMDAKI uc tarayici sunucusundan birine mi ait?

    KABA + TEK SORU: ad, MCP_TARAYICI_ONEKLERI'nden biriyle BASLIYOR mu (buyuk/kucuk
    DUYARSIZ). Onek DISI hicbir 'mcp__...' araci etkilenmez — kapsam disi benzer adli
    araclar (mcp__visualize__*, mcp__Blender__*, mcp__ccd_session__*) ana oturumda
    REDDEDILMEZ; bu YANLIS-POZITIF ekseni ayri vakalarla olculur."""
    if not isinstance(tool_name, str) or not tool_name:
        return False
    ad = tool_name.lower()
    for onek in MCP_TARAYICI_ONEKLERI:
        if ad.startswith(onek.lower()):
            return True
    return False


def _tarayici_ekseni_acik_mi():
    """Bu EVDE ana oturumun tarayici surmesi serbest mi? (20 Agu Okan emri)

    🔴 SERT_BLOK_EVLER'e BAKMAZ ve BAKMAYACAK. O kume Claude iscisi / Agent-Task
    yasagini tasir; bu fonksiyon YALNIZ tarayici eksenini yanitlar. Iki eksenin tek
    yukleme indirgenmesi, tarayiciyi acan bir degisiklikte Claude yasagini da sessizce
    acar (memory/ad-iki-rolde-mutanti-golgeler.md)."""
    return EV_ADI in TARAYICI_ACIK_EVLER


# ============ 13 AGU: ISCI-SARMALAYICI KAPISI (goc karari) ============
# OLCULEN DELIK: 13 Agu gocu isci katini '~/.claude/cron/isci.sh <motor> <ev> <spec>
# [etiket]' sarmalayicisina tasidi. (O gunun ucuz kati minimax-m3/deepseek idi; 15 Agu
# emeklilikleriyle CANLI kat artik CANLI_ISCI_MOTORLARI'dir — bu metin TARIHTIR, dagitim
# tablosu DEGIL; guncel kume icin mimar_kimlik.py'ye bak.)
# Ama 20 Tem'in "repo DISINDAKI betigi kosturma" kurali (main() A adimi)
# sarmalayiciyi da REDDEDIYORDU. Sonuc TERSINE TESVIK: mimarin UCUZ motora is verme yolu
# MAKINE tarafindan kapali, geriye yalniz PAHALI yol (Claude iscisi = Agent araci) kaliyor.
# KANIT: '~/.claude/cron/isci.log' — sarmalayicinin tum kosumlari ev=pruvo-hasat; KraL
# evinde sarmalayici BIR KEZ BILE kosmadi.
#
# DOKTRIN (26 Tem BaBa hukmu ile AYNI SINIF): sarmalayiciyi cagirmak KENDI ELIYLE IS
# YAPMAK DEGIL, ISCI DAGITMAKTIR — tipki 'emekli motor exec' gibi. Bu yuzden KOSULSUZ MUAFIYET
# DEGIL, ayni KALITE KAPISI kurulur.
#
# 🔴 YOL TAM ESITLIKLE ARANIR (basename/goreli yol KABUL EDILMEZ): aksi halde 'isci.sh'
# adli HER betik repo-disi muafiyet anahtari olurdu. '/tmp/isci.sh' bu yuzden RED alir.
#
# 🔴 20 AGU (K250) — EV-GORELI COZUMLEME, MAKINEYE CAKILI YOL DEGIL. Eski hali
# "/Users/okan/.claude/cron/isci.sh" diye SABIT yaziliydi. Iki kusur birden:
#   (a) TASIYICILIK: bu kural ARTIK commit'lenen sablonun icinde yasiyor (K250 hukmu —
#       kurulum betigi TEK TASIYICI degil), yani baska makinede/hesapta checkout edilen
#       her kopyaya AYNEN iniyor. Sabit yol o kopyalarda YANLIS olurdu.
#   (b) SIZINTI: bu depo PUBLIC; commit'lenen metinde kullanici adi tasiyan mutlak yol
#       istenmez.
# COZUMLEME expanduser'dir — TAM ESITLIK KARSILASTIRMASI AYNEN KALIR (asagidaki
# _isci_karari'nda '==' ile aranir). Yani kapi GENISLEMEDI, yalnizca ayni tek yolu
# tasinabilir bicimde HESAPLIYOR. HOME cozulemezse expanduser '~' ONEKINI OLDUGU GIBI
# birakir; o zaman hicbir gercek argv0 esitlesmez ve kural "sarmalayici DEGIL" der ->
# cagri A adimina duser ve REDDEDILIR (fail-closed, DAR taraf).
ISCI_SARMALAYICI_YOLU = os.path.expanduser("~/.claude/cron/isci.sh")
# m3-isci.sh YONLENDIRMEDIR: govdesi 'exec .../isci.sh minimax-m3 "$@"', yani imzasi
# MOTORSUZDUR (<ev> <spec> [etiket]) ve motoru minimax-m3'e CIVILIDIR. Karar verirken
# basina bu motor konmus gibi degerlendirilir — ayri bir kural govdesi YAZILMAZ.
ISCI_M3_SARMALAYICI_YOLU = os.path.expanduser("~/.claude/cron/m3-isci.sh")
ISCI_M3_CIVILI_MOTOR = "minimax-m3"

# ============ 28 AGU 2026 (K332): ORTAK ALTYAPI DUZLEMI — ROL EKSENI R2/F'DE TUKETILIR ==
# OLCULEN ARIZA (bes kez ayni gerekce, [[ucuncu-tekrar-sinif-kapisi]]): K318 ROL EKSENI
# cipi TANIYOR (rol_ekseni worktree kokunu donduruyor, iz 'CIP(...)' basiliyor) ama R2
# (argumanlarda repo DISI yol) ve F (betik repo ICINDE mi) kollari rol parametresi
# ALMIYORDU. Sonuc: '~/.claude/cron/' duzleminin TAMAMI — cip_dogum_bekcisi.py, gozcu.py,
# nobet kollari ve KAPININ KENDI ONERDIGI CARENIN ARACI olan isci.sh dahil — ana
# oturumdan da, cipten de kapali; yalnizca agent_id dolu isciyle erisilebilir.
# BOOTSTRAP KILIDI: kapi, cozum diye onerdigi araci calistirmayi yasakliyordu.
#
# 🔴 BU BIR AD LISTESI DEGILDIR — K319'un "serbest listeye <arac adi> ekle" ayagi
# DUSURULDU ve o yola DONULMEDI. Menzil CAGRI YERIYLE olculur
# ([[kapinin-menzili-cagri-yeridir]]) ve karar COZULMUS YOLDAN cikar, komut dizgesinden
# DEGIL ([[n2b-kapisi-dizge-olcer]]). Duzlemin koku de ELLE ikinci kez YAZILMAZ: zaten
# tek kaynak olan ISCI_SARMALAYICI_YOLU'ndan TURETILIR ([[ikiz-tanim-sessiz-ayrisma]]),
# yani alti kardes evin hepsinde AYNI duzlemi gosterir ve isci.sh tasinirsa birlikte
# tasinir.
#
# 🔴 GEVSETME DEGIL, KAPSAM DUZELTMESI — SINIRLAR (hepsi vaka ile cakili):
#   * ANA oturumda hicbir sey degismez: muafiyet 'cip' YUKLEMINE bagli, rol OLCULEMEDIYSE
#     (damga yok/kayitsiz/alt-dize) fail-closed ANA sayilir ve RED durur (vaka 816/820).
#   * YALNIZ R2 ve F kollarini, YALNIZ o cagri icin susturur. A2 (tehlikeli env),
#     C (satir-ici kod), AGENT-KAPISI, ISCI-SARMALAYICI kapisi (isci.sh claude sert blok)
#     ve emekli motor kalite kapisi AYNEN kosar (vaka 808/810/811 degismeden YESIL kalir).
#   * Cagrilan betik duzlemin ICINDE olacak VE disari cozulen HER token ya repo ICI ya
#     duzlem ICI olacak — 'dis_yol'un dondurdugu ILKI degil, HEPSI (vaka 818).
#   * COZUMLEME repo_ici ile AYNI kalibi kullanir (_coz = expanduser + normpath) ve onek
#     siniri '/' ile kapatilir: '..' kacisi (vaka 817) ve kardes dizin onek tuzagi
#     '<duzlem>-sahte' (vaka 819) ICERDE SAYILMAZ.
#   * SIMGESEL BAG (symlink) COZULMEZ — bilerek: repo_ici de cozmuyor, yani duzlemin
#     sinir modeli repo sinirinin MODELIYLE AYNI. Ikinci bir realpath okumasi yazmadim
#     cunku onu OLDUREBILECEK bir fikstur ortak altyapi duzlemine symlink yazmadan
#     kurulamiyordu; nobetcisiz kural yazmaktansa ([[kapi-disiplin-ilkesi]]) mevcut
#     modelle AYNI kalmak dogrudur. Sinir buradadir ve ADIYLA yazilidir.
ORTAK_ALTYAPI_KOKU = os.path.dirname(ISCI_SARMALAYICI_YOLU)


def _ortak_altyapi_ici(yol, cwd):
    """Cozulmus yol ORTAK ALTYAPI DUZLEMI'nin ICINDE mi? (repo_ici ile AYNI kalip)"""
    # Kok mutlak DEGILSE (HOME cozulemedi -> '~' oneki kalir, ya da kok bos) muafiyet
    # YOKTUR. Bos kok olsaydi startswith("/") HER mutlak yolu icerde sayardi.
    if not os.path.isabs(ORTAK_ALTYAPI_KOKU):
        return False
    hedef = _coz(yol, cwd)
    return (hedef == ORTAK_ALTYAPI_KOKU or
            hedef.startswith(ORTAK_ALTYAPI_KOKU + "/"))


def _ortak_altyapi_muaf(argumanlar, cwd, cip):
    """R2/F kollari icin ROL muafiyeti. True = bu CIP cagrisi ORTAK ALTYAPI DUZLEMI'ndeki
    bir araci kosturuyor ve argumanlarindaki repo-disi yollarin HEPSI o duzlemin icinde.

    MENZIL = CAGRI YERI: yuklem R2 ve F'nin cagri yerinde TUKETILIR; kurallarin govdesi
    DEGISMEZ. 'cip' parametresi K318 rol ekseninden gelir — dusurulurse (mutant MR6/MR7)
    cip yine RED alir."""
    if not cip:
        return False
    if not argumanlar:
        return False
    # 1) CAGRILAN BETIK duzlemin icinde olacak (ilk bayraksiz token).
    betik = None
    for t in argumanlar:
        if t.startswith("-"):
            continue
        betik = t
        break
    if betik is None or not _ortak_altyapi_ici(betik, cwd):
        return False
    # 2) DISARI COZULEN HER token ya repo ICI ya duzlem ICI olacak (ilki degil, HEPSI).
    #    Aday cikarimi dis_yol ile AYNI okumadir (bayraga bitisik / '='li formlar dahil).
    for t in argumanlar:
        adaylar = []
        if t.startswith("-"):
            if "/" in t:
                adaylar.append(t)
                adaylar.append(t[t.index("/"):])
            if "=" in t:
                adaylar.append(t.split("=", 1)[1])
        elif "/" in t or t.startswith("."):
            adaylar.append(t)
        for aday in adaylar:
            if not aday:
                continue
            if "/" not in aday and not aday.startswith("."):
                continue
            if repo_ici(aday, cwd):
                continue
            if not _ortak_altyapi_ici(aday, cwd):
                return False
    return True


# === 🔴🔴 19 EYL 2026 (K-KARDES-EV) — KARDES EV KOKLERI: ROL EKSENI R2/F'DE TUKETILIR =
# OLCULEN ARIZA (19 Eyl 2026, MaCiT cipleri; kutu: mimar-posta-kutusu.md):
#   CIP, pruvo/.claude/worktrees/... altinda acilmis (yani KraL GOVDESI kosar):
#     `python3 /Users/okan/dev/pruvo-hasat/olcum/hasat_gorsel_indir.py --marka ...`
#       -> DENY  (R2: "argumanlarda repo DISINA cozulen bir yol var")
#   AYNI GUN, AYNI SINIF IS — Sony pilot dilimi, oturum koku /Users/okan/dev/pruvo-hasat
#   (yani MaCiT SHIM'i kosar ve shim REPO_ONEKI'yi KENDI EVINE cevirir):
#     `python3 olcum/hasat_ekle.py ...`            -> ALLOW (hedef O EVDE repo ICI)
# Yani hukum ISE degil, OTURUMUN HANGI EVDE ACILDIGINA bagliydi. Tutarsizligin bedelini
# tam da KANONIK yol oduyordu: MaCiT'in urun-veri cipleri BILEREK pruvo altinda acilir
# (urunler.json pruvo'nundur — [[macit-urun-yazimi-cwd-pruvo-dogrudur]]), ve o cipler ya
# BLOKE kaldi (Panasonic/Fujifilm/Marin) ya da worktree-ici bir sarmalayici `.py` ile
# kapiyi ASTI ([[icra-kapisi-repo-disi-sarmalayici-ile-asilir]]) — yani kapi guvenligi
# AZALTTI: gorunur cagri yerine gorunmez sarmalayici.
#
# KURAL (K332/ORTAK-ALTYAPI ile AYNI KALIP — ikinci mekanizma YAZILMADI):
#   * YALNIZ CIP/ISCI rolunde acilir (`cip`); ANA oturumun reddi AYNEN DURUR.
#   * Cagrilan betik KAYITLI BIR EV KOKUNUN icinde olacak. Kume `kapi_dagitim.EVLER`den
#     TURER (`_kapi_dagitim_evreni`); burada IKINCI bir ev listesi TUTULMAZ
#     ([[tuketici-yazilirken-tum-okuyucular-sayilir]]). Ev eklenirse kural birlikte tasinir.
#   * DISARI COZULEN HER token (ilki degil, HEPSI) ya repo ICI ya kayitli ev koku icinde
#     olacak: `--spec /private/tmp/x.md` eki kolu KAPATIR.
#   * Onek siniri '/' ile cizilir: `<ev_koku>-sahte` ICERDE SAYILMAZ.
# SINIR (adiyla, gevsetme olmasin diye):
#   * `python3 -c` / satir-ici kod (C kolu), `curl|wget`, AGENT-KAPISI, ISCI-SARMALAYICI
#     ve A2 (env ile kod enjeksiyonu) bu yuklemden ETKILENMEZ — her rolde aynen kosar.
#   * A kolu (repo DISI betigi YORUMLAYICISIZ, dogrudan calistirma: `.../hasat.sh`)
#     muafiyeti TUKETMEZ; cipte de RED kalir. Acilsaydi kapsam duzeltmesi degil
#     gevsetme olurdu.
KARDES_EV_KURAL_SURUMU = "19eyl-1"


def _kardes_ev_kokleri():
    """KAYITLI ev kokleri (mutlak + normalize). TEK KAYNAK: tools/kapi_dagitim.py:EVLER.

    Fail-closed: kaynak okunamazsa BOS kume doner ve muafiyet ISLEMEZ (dar taraf)."""
    _araclar, kokler = _kapi_dagitim_evreni()
    return {os.path.normpath(k) for k in kokler if k and os.path.isabs(k)}


def _kardes_ev_ici(yol, cwd, kokler):
    """Cozulmus yol KAYITLI bir ev kokunun ICINDE mi? (repo_ici / _ortak_altyapi_ici kalibi)"""
    hedef = _coz(yol, cwd)
    for kok in kokler:
        if hedef == kok or hedef.startswith(kok + "/"):
            return True
    return False


def _kardes_ev_muaf(argumanlar, cwd, cip):
    """R2/F kollari icin ROL muafiyeti. True = bu CIP cagrisi KARDES BIR EVIN kokundeki
    araci kosturuyor ve argumanlarindaki repo-disi yollarin HEPSI kayitli ev koku icinde.

    MENZIL = CAGRI YERI: yuklem R2 ve F'nin cagri yerinde TUKETILIR; kollarin govdesi
    DEGISMEZ. 'cip' parametresi K318 rol ekseninden gelir — dusurulurse (mutant) cip
    yine RED alir; TRUE'ya civilenirse (mutant) ANA oturum ACILIR ve KONTROL vakasi
    KIRMIZI yanar."""
    if not cip:
        return False
    if not argumanlar:
        return False
    kokler = _kardes_ev_kokleri()
    if not kokler:
        return False
    # 1) CAGRILAN BETIK kayitli bir ev kokunun icinde olacak (ilk bayraksiz token).
    betik = None
    for t in argumanlar:
        if t.startswith("-"):
            continue
        betik = t
        break
    if betik is None or not _kardes_ev_ici(betik, cwd, kokler):
        return False
    # 2) DISARI COZULEN HER token ya repo ICI ya ev koku ICINDE olacak (ilki degil, HEPSI).
    #    Aday cikarimi dis_yol ile AYNI okumadir (bayraga bitisik / '='li formlar dahil).
    for t in argumanlar:
        adaylar = []
        if t.startswith("-"):
            if "/" in t:
                adaylar.append(t)
                adaylar.append(t[t.index("/"):])
            if "=" in t:
                adaylar.append(t.split("=", 1)[1])
        elif "/" in t or t.startswith("."):
            adaylar.append(t)
        for aday in adaylar:
            if not aday:
                continue
            if "/" not in aday and not aday.startswith("."):
                continue
            if repo_ici(aday, cwd):
                continue
            if not _kardes_ev_ici(aday, cwd, kokler):
                return False
    return True


# KAPALI KUME ortak mimar_kimlik.py kaynagindan gelir; burada ikinci tablo tutulmaz.
# Argument sayisi (motor DAHIL): 3 (<motor> <ev> <spec>) ya da 4 (+ <etiket>).
ISCI_ARGUMAN_SAYILARI = (3, 4)
# SURUM DAMGASI — tools/mimar-kapi-kur.py --isci-kapisi bu dizeyi arayarak "bu evde
# ISCI-SARMALAYICI kurali var mi" sorusunu MAKINE olarak yanitlar (idempotans + 6 ev
# dogrulamasi; --emekli-motor-kurali / --agent-kapisi / --mcp-kapisi ile AYNI kalip). Kurali
# degistirirsen damgayi da yukselt.
ISCI_KURAL_SURUMU = "e50b19892a39"
ISCI_MOTOR_LISTESI = " / ".join(ISCI_MOTORLARI)
# 19 AGU (K214): INSAN-OKUR metin CANLI kumeden turer. Eski hali "minimax-m3 /
# deepseek-pro / deepseek-flash" diye ELLE yazilmisti — yani kapi reddederken mimara
# EMEKLI iki kati ONERIYORDU. Oneri de dagitimdir; o da canli kumeden cikmali.
CANLI_MOTOR_LISTESI = " / ".join(CANLI_ISCI_MOTORLARI)
EMEKLI_MOTOR_LISTESI = " / ".join(EMEKLI_ISCI_MOTORLARI)
ISCI_GEREKCE_SONU = (
    " DOGRUSU: " + ISCI_SARMALAYICI_YOLU + " <MOTOR> <EV_KOKU> <SPEC_DOSYASI> [ETIKET] "
    "(m3 kisayolu: " + ISCI_M3_SARMALAYICI_YOLU + " <EV_KOKU> <SPEC_DOSYASI> [ETIKET]). "
    "Gecerli motor: " + ISCI_MOTOR_LISTESI + "."
)
# motor=claude reddinde IKI CIKISI net soyleyen kuyruk (AGENT-KAPISI ile AYNI doktrin).
ISCI_CLAUDE_GEREKCESI = (
    "ISCI-SARMALAYICI KAPISI (13 Ağu): sarmalayıcı 'claude' MOTORUYLA çağrılıyor ama SPEC "
    "DOSYASINDA 'isci-muafiyet:' BEYAN SATIRI YOK. Bu şart olmasaydı sarmalayıcı "
    "AGENT-KAPISI'nı atlatan bir ANAHTAR olurdu (mimar -> isci.sh claude -> sürtünmesiz "
    "Claude işçisi). İKİ ÇIKIŞ: (a) İŞİ UCUZ MOTORA VER (" + CANLI_MOTOR_LISTESI +
    "); VEYA (b) spec dosyasına şu satırı EKLE: "
    "'isci-muafiyet: <iş tanımı> — {ornek}' (geçerli sınıf jetonları: {liste} — "
    "isci-devri yasak listesi)."
)


def _isci_karari(tokenlar):
    """13 AGU — isci sarmalayicisi cagrisinin KARARI. _emekli_motor_karari ile AYNI bicim:
        None    → segmentin CALISTIRILAN programi sarmalayici DEGIL (kural uygulanmaz)
        "gecer" → izinli (isci dagitmak mimarliktir) — cagiran SEGMENTI KAPATIR
        str     → red gerekcesi

    KABA + FAIL-CLOSED (parser taklidi YASAK). Sira:
      1. YOL: tokenlar[0] TAM ESITLIKLE iki sarmalayici yolundan biri olacak
         (basename esitligi / goreli yol KABUL EDILMEZ).
      2. m3-isci.sh YONLENDIRME: imza motorsuz, motor minimax-m3'e CIVILI — basina o
         motor konmus gibi degerlendirilir (ikiz kural govdesi yazilmaz).
      3. ARGUMAN SAYISI (motor dahil) 3 ya da 4; disi RED.
      4. MOTOR kapali kumeden olacak; bilinmeyen motor VARSAYILAN RED.
      5. motor == 'claude' ise AGENT-KAPISI'nin BEYAN SARTI AYNEN gecerli: SPEC DOSYASI
         okunur ve MEVCUT AGENT_MUAFIYET_RE ile eslesmeli (IKIZ TANIM YOK — ayni regex).
      6. Spec dosyasi okunamiyorsa RED: "beyani olcemedim" YESIL DEGILDIR (fail-closed).

    KIMLIK EKSENI TASINMAZ (spec md. 9): ISCI (agent_id DOLU) main() basinda zaten muaf;
    burada ikinci bir 'isci mi' testi YOKTUR (memory/ikiz-tanim-sessiz-ayrisma.md)."""
    if not tokenlar:
        return None
    argv0 = tokenlar[0]
    if argv0 == ISCI_M3_SARMALAYICI_YOLU:
        argumanlar = [ISCI_M3_CIVILI_MOTOR] + list(tokenlar[1:])
    elif argv0 == ISCI_SARMALAYICI_YOLU:
        argumanlar = list(tokenlar[1:])
    else:
        return None

    if len(argumanlar) not in ISCI_ARGUMAN_SAYILARI:
        return (
            "isçi sarmalayıcısı YANLIŞ ARGÜMAN SAYISIYLA çağrılıyor (motor dahil " +
            str(len(argumanlar)) + "; beklenen 3 ya da 4). Eksik/fazla argüman = kurulmamış "
            "delegasyon: hangi ev, hangi spec koşacağı belirsiz kalır."
        )

    motor = argumanlar[0]
    if motor not in ISCI_MOTORLARI:
        return (
            "isçi sarmalayıcısının MOTORU kapalı kümede DEĞİL (" + motor[:24] + "). "
            "Bilinmeyen motor VARSAYILAN RED (fail-closed): yarın eklenecek bir motor bu "
            "kapıyı kendiliğinden AÇMAZ."
        )

    # 19 AGU (K214) SIKILASTIRMA — EMEKLI KAT: kapali kume KIMLIK icindir (emekli
    # motorlarin ESKI turleri isci sayilmali), DAGITIM icin degil. Emekli bir kata
    # YENI IS yollamak sessizce KABUL ediliyordu; artik ACIK GEREKCEYLE reddedilir.
    # 🔴 'claude' BU KOLUN DISINDADIR — YORUM DEGIL, KOSUL. Onceki hali "claude emekli
    # DEGILDIR" diye YORUMLA guvence veriyordu; yorum olcum degildir ve OLCULDU (K214, ucuncu
    # eksen): `claude` bir gun EMEKLI_ISCI_MOTORLARI'na girerse bu kol asagidaki claude
    # kolundan ONCE donuyordu ve Okan'in YETKILI CIKISI SESSIZCE KAPANIYORDU —
    #   Ⓑ claude emekli DEGIL + PRUVO_CLAUDE_ISCI_IZNI=OKAN -> allow   (taban)
    #   Ⓓ claude EMEKLI      + PRUVO_CLAUDE_ISCI_IZNI=OKAN -> deny/EMEKLI  (REGRESYON)
    # Taban Ⓑ 'allow' oldugu icin Ⓓ'nin reddi gercek davranis gerilemesiydi.
    # HUKUM: 'claude'un DAGITIMI kendi koluna aittir (sert blok + OKAN izni + beyan sarti);
    # emekli KATI listesi onu YONETMEZ. Vakalar: mimar-kilit-test.py 922/923/924 — bu kosul
    # kaldirilirsa dordu de KIRMIZI yanar ([[ad-iki-rolde-mutanti-golgeler]]).
    if motor != "claude" and emekli_motor_mu(motor):
        return emekli_gerekcesi(motor)

    # 🔴 11 Eyl 2026: burada `return _sert_blok_gerekcesi()` vardi (KOSULSUZ
    # RED). Artik yalnizca SAYILIR; cagri asagidaki BEYAN koluna devam eder.
    if (motor == "claude" and EV_ADI in SERT_BLOK_EVLER and
            os.environ.get("PRUVO_CLAUDE_ISCI_IZNI") != "OKAN"):
        _sert_blok_tanisi("isci.sh-claude")

    if motor == "claude":
        spec_yolu = argumanlar[2]
        try:
            with open(spec_yolu, encoding="utf-8") as f:
                spec_metni = f.read()
        except Exception:
            return (
                "isçi sarmalayıcısı 'claude' MOTORUYLA çağrılıyor ama SPEC DOSYASI "
                "OKUNAMADI (" + spec_yolu[:70] + "): beyanı ÖLÇEMEDİM. Ölçülemeyen beyan "
                "YEŞİL DEĞİLDİR (fail-closed)." + ISCI_CLAUDE_GEREKCESI.format(
                    ornek=AGENT_ORNEK_SINIF, liste=AGENT_SINIF_LISTESI)
            )
        if not AGENT_MUAFIYET_RE.search(spec_metni):
            return ISCI_CLAUDE_GEREKCESI.format(
                ornek=AGENT_ORNEK_SINIF, liste=AGENT_SINIF_LISTESI)

    return "gecer"


# '-m X' (python modul) DENETIMI KALDIRILDI (22 Tem). O gunun gerekcesi: PY_NODE
# ALLOWLIST'i python'i yalnizca iki tam komuta indirmisti, yani '-m pip'/'-m timeit'/
# '-m http.server' ZATEN allowlist tarafindan reddediliyordu; ayri bir -m ayristirmasi
# GEREKSIZ ve NOBETSIZ olurdu.
#
# 🔴 11 EYL 2026 — O GEREKCE COKTU, KOL BIRLIKTE DUSTU (olculdu, 19 vaka).
# Okan'in "tum tikayicilari kaldir" emriyle allowlist REDDETMEYI birakti ve RAPOR'a
# dondu. Allowlist'e YASLANAN -m korumasi da boylece sessizce kalkti: bugun
# `python3 -m pip install ...`, `-m http.server`, `-m pdb`, `-m pytest` HEPSI ALLOW
# (dogrudan olculdu). Oysa ayni emir `python3 -c` ve `curl/wget` kollarini ACIKCA
# KAPALI BIRAKTI — yani "disari acan / keyfi kod kosturan" sinif KAPANMAYA DEVAM
# EDECEKTI; -m ailesi o sinifin icindedir ve emir onu ADIYLA serbest BIRAKMADI.
#
# 🔴 KOL GERI GETIRILMEDI (RED DEGIL RAPOR): emir geri alinmaz. Bunun yerine -m
# cagrisi AYRI BIR SINIF ADIYLA ('PY-MODUL-ACIK') stderr'e basilir; boylece delik
# OLCULEBILIR kalir ve genel 'PY-ARAC-SERBEST' izinin icinde KAYBOLMAZ. Kapatma
# karari (kola geri donmek) OKAN/BaBa kalemidir, bu kapinin degil.
# Ders: [[fail-closed-kol-arkasindaki-kolu-maskeler]] · [[tuketici-yazilirken-tum-
# okuyucular-sayilir]] (bir kol baska bir kolun yan etkisine yaslanirsa, o kol
# degisince sessizce olur).
# (sh/bash icin -m yok; onlar satir-ici + repo-disi betik + dis_yol ile denetlenir.)


def modul_cagrisi(argumanlar):
    """python '-m X' cagrisinda MODUL ADINI dondurur, degilse None.

    TEK KAYNAK: hem ayrik ('-m', 'pip') hem BITISIK ('-mpip') bicim okunur — bitisik
    bicim 28 Agu'da olculmus bir kacis yoluydu (vaka 126/127). Karar VERMEZ, yalniz
    RAPOR kolu bunu cagirir.
    """
    for i, t in enumerate(argumanlar):
        if t == "-m":
            return argumanlar[i + 1] if i + 1 < len(argumanlar) else "(bos)"
        if t.startswith("-m") and len(t) > 2 and not t.startswith("--"):
            return t[2:]
    return None

# Yorumlayiciya disaridan kod enjekte eden ortam degiskenleri (VAR=deger python3 ...).
TEHLIKELI_ENV = {
    "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME", "PYTHONEXECUTABLE", "PYTHONWARNINGS",
    "NODE_OPTIONS", "NODE_PATH", "NODE_REPL_EXTERNAL_MODULE",
    "LD_PRELOAD", "LD_LIBRARY_PATH", "DYLD_INSERT_LIBRARIES", "DYLD_LIBRARY_PATH",
    "RUBYOPT", "PERL5OPT", "BASH_ENV", "ENV", "IFS", "PATH",
}

GEREKCE_BASI = "MİMAR İCRA KAPISI (20 Tem): "
GEREKCE_SONU = (
    " ÇÖZÜM: (a) BU İŞİ WORKTREE'DE ÇALIŞAN BİR İŞÇİYE VER — işçi çağrılarında "
    "(agent_id dolu) bu kapı hiçbir kural uygulamaz; kabul testini ona YAZDIR "
    "(ör. tools/mimar-kilit-test.py'ye vaka ekletip 'python3 tools/mimar-kilit-test.py' "
    "ile kapat). Uzun hali: işi MÜHENDİS/USTA/MARABA'ya ya da emekli motor'e DELEGE et (Agent aracı: "
    "model opus/sonnet + isolation worktree + background) ve kabul testini ona YAZDIR; "
    "(b) CANLI DOĞRULAMA koşumu (curl/wget) mimarın DEĞİL işçinin işidir — spec'e "
    "çalıştırılabilir KABUL TESTİ yaz, mühendis repoya koysun, işçi koştursun. "
    "SERBEST (mimar eliyle): git (status/diff/log/merge-base/merge/commit/push/worktree), "
    "gh, ls, grep, jq, echo, cat; "
    # 🔴 11 EYL 2026 — METIN KARARLA BIRLIKTE DEGISTI (K320 SINIF KURALI):
    # olcum komutlari (" + olcum_komut_metni() + ") ve python3/node ARAC kosumu
    # ARTIK REDDEDILMIYOR, o yuzden bu metinden de DUSTU. Metni guncellemeden
    # kararı gevsetmek tam olarak K320'nin olctugu arizaydi: makine izin verirken
    # metin "yasak" der, mimar METNE inanip yolu kullanmaz
    # ([[kapi-red-metni-ikinci-kopyadir]]).
    "ÖLÇÜM/TARAMA komutları (" + olcum_komut_metni() + ") ve python3/node ARAÇ "
    "koşumu 11 Eyl 2026'dan beri ANA oturumda da SERBESTTİR (Okan emri: "
    "\"tüm tıkayıcıları kaldır\") — kapı onları yalnızca stderr'e RAPOR eder. "
    "Referans olarak allowlist'teki kanonik çağrı şekilleri: " +
    serbest_python_metni() +
    "; /.claude/worktrees/ içinden çalışan işçi oturumları. "
    "(27 Ağu K318 — ROL EKSENİ ÖLÇÜLMEYE DEVAM EDER ve stderr'e yazılır; 11 Eyl'den "
    "sonra ölçüm/python kollarında rol KARAR DEĞİŞTİRMEZ, yalnızca RAPORLANIR. "
    "Rol, oturum damgasından okunur — `cd <worktree>` rolü DEĞİŞTİRMEZ.)"
)


# emekli motor reddinde GEREKCE_SONU KULLANILMAZ: o metin "bu isi isciye delege et" der, oysa
# emekli motor cagrisi ZATEN delegedir (26 Tem hukmu) — yanlis yol tarif ederdi. Yerine eksik
# olan TEK seyi soyleyen kisa kuyruk.
EMEKLI_MOTOR_GEREKCE_SONU = (
    " DOGRUSU: emekli motor exec -C /Users/okan/dev/pruvo -s workspace-write "
    "-o /<scratchpad>/son-mesaj.txt \"<spec>\" — sonra dosyayi oku, sayiyla kapat. "
    "(skill: isci-devri)"
)


# 27 AGU (K318) — ROL TESHISI. main() doldurur, reddet() gerekcenin SONUNA ekler.
# NEDEN VAR: rol ekseni FAIL-CLOSED'dur; olculemeyen bir baglam ANA sayilir ve REDDEDILIR.
# Teshis satiri olmasaydi "neden hala reddediliyorum" sorusu yine HAFTALAR surerdi — bu
# isin BEDELI zaten oydu. Satir yalniz TANI tasir, karar TASIMAZ.
ROL_TANI = ""


def reddet(neden, sonu=None, bas=None):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": (GEREKCE_BASI if bas is None else bas) + neden +
                                        (GEREKCE_SONU if sonu is None else sonu) +
                                        ROL_TANI,
        }
    }, ensure_ascii=False))
    sys.exit(0)


def segmentlere_ayir(komut):
    """Tirnak durumunu gozeterek ;, &&, ||, |, &, yeni-satir uzerinden bol."""
    segmentler = []
    parca = ""
    tirnak = None
    i = 0
    n = len(komut)
    while i < n:
        c = komut[i]
        if tirnak:
            parca += c
            if c == tirnak:
                tirnak = None
            i += 1
            continue
        if c in "'\"":
            tirnak = c
            parca += c
            i += 1
            continue
        if c == "\\" and i + 1 < n:
            parca += komut[i:i + 2]
            i += 2
            continue
        if komut[i:i + 2] in ("&&", "||", ";;"):
            segmentler.append(parca)
            parca = ""
            i += 2
            continue
        if c in ";|&\n":
            segmentler.append(parca)
            parca = ""
            i += 1
            continue
        parca += c
        i += 1
    segmentler.append(parca)
    return [s.strip() for s in segmentler if s.strip()]


def parcala(segment):
    try:
        return shlex.split(segment)
    except Exception:
        return segment.split()


# === 🔴🔴 16 EYL 2026 (K340①) — SARMALAYICI BAYRAK DEGERI ARGV0'I YUTUYORDU =====
# OLCULEN ARIZA (16 Eyl, dogrudan cagri, ANA oturum):
#   `env -C /private/tmp python3 x.py`                      -> allow (iz=MIMAR-kural-yok)
#   `env -C /Users/okan/dev/pruvo python3 tools/d1-sync.py` -> allow (iz=MIMAR-kural-yok)
# Sebep: eski dongu sarmalayiciyi ve ARDINDAKI '-' bayraklarini atliyor ama bayragin
# DEGERINI (`/private/tmp`) atlamiyordu; o deger argv0 sanilinca `ad` = 'tmp' olur, ne
# YORUMLAYICI'ya ne curl/wget koluna uyar ve SEGMENTIN TAMAMI sessizce dusardi. Yani
# `env -C <dizin> curl ...` curl yasagini da, `env -u FOO python3 -c ...` satir-ici kod
# yasagini da turluyordu. Bu, K340'in "kapi DIZGE olcuyor, dizgeyi degistirerek turlanir"
# sinifinin en ucuz halidir ([[n2b-kapisi-dizge-olcer]]).
#
# 🔴 COZUM TABLO DEGIL, 27 TEM'DEKI IKI OKUMA IDIOMUDUR ([[kapinin-menzili-cagri-yeridir]]):
# "hangi sarmalayicinin hangi bayragi deger alir" TABLOSU TUTULMAZ (27 Tem mimar hukmu,
# bu dosyanin bas yorumu madde 2). Onun yerine ADAY argv0 PROGRAM OLABILIR MI diye
# olculur: diskte DIZIN olan ya da salt SAYI olan bir token program DEGILDIR — o bir
# bayrak degeridir, atlanir ve (dizinse) ETKIN CWD ADAYI olarak kaydedilir. Bitisik/
# esitlikli bicim (`-C/private/tmp`, `--chdir=/private/tmp`) dis_yol'un zaten kullandigi
# IKI OKUMA ile ayni yerden okunur. Yeni program adi/whitelist EKLENMEZ.
def _cwd_adayi_ekle(adaylar, ham, cwd):
    """Bayrak token'indan cwd adayi cikarir (bitisik ve esitlikli bicim dahil)."""
    for aday in (ham, ham[ham.index("/"):] if "/" in ham else "",
                 ham.split("=", 1)[1] if "=" in ham else ""):
        if not aday or aday.startswith("-"):
            continue
        coz = _coz(aday, cwd)
        if os.path.isdir(coz) and coz not in adaylar:
            adaylar.append(coz)


def sarmalayici_soy(tokenlar, cwd=None):
    """Basa yapisan env atamalarini/sarmalayicilari soyar.
    Doner: (kalan_tokenlar, gorulen_env_atamalari, etkin_cwd_adaylari)."""
    atamalar = []
    adaylar = []
    cwd = cwd or REPO_ONEKI.rstrip("/")
    while tokenlar:
        ilk = os.path.basename(tokenlar[0])
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=", tokenlar[0])
        if m:
            atamalar.append(m.group(1))
            tokenlar = tokenlar[1:]
            continue
        if ilk in SARMALAYICI:
            tokenlar = tokenlar[1:]
            # env -i / -S gibi bayraklari da atla (bitisik/esitlikli dizin degeri
            # BURADA okunur: `env -C/private/tmp ...`, `env --chdir=/private/tmp ...`)
            while tokenlar and tokenlar[0].startswith("-"):
                _cwd_adayi_ekle(adaylar, tokenlar[0], cwd)
                tokenlar = tokenlar[1:]
                # IKINCI OKUMA: bayragin AYRIK degeri program olamaz (dizin ya da
                # salt sayi) -> o da atlanir; dizinse etkin cwd adayidir.
                while tokenlar and not tokenlar[0].startswith("-"):
                    aday = tokenlar[0]
                    coz = _coz(aday, cwd)
                    if os.path.isdir(coz):
                        if coz not in adaylar:
                            adaylar.append(coz)
                    elif not re.match(r"^\d+$", aday):
                        break
                    tokenlar = tokenlar[1:]
            continue
        break
    return tokenlar, atamalar, adaylar


def _coz(yol, cwd):
    """Token'i mutlak yola cozer (goreli ise cwd'ye gore)."""
    yol = os.path.expanduser(yol)
    if not os.path.isabs(yol):
        yol = os.path.join(cwd, yol)
    return os.path.normpath(yol)


# === 🔴🔴 16 EYL 2026 (K340①) — ETKIN CWD (komutun ETKISI, dizgesi DEGIL) ======
# OLCULEN ARIZA (16 Eyl, ANA oturum, dogrudan cagri):
#   `cd /private/tmp && python3 x.py`        -> allow   (x.py repo ICI sanildi)
#   `env --chdir=/private/tmp python3 x.py`  -> allow   (ayni sebep)
# Kapi goreli yolu HER ZAMAN kancanin bildirdigi cwd'ye cozuyordu; oysa komutun kendisi
# cwd'yi kaydirir. Yani "repo ICINDEKI betik kosar" kurali, betigin GERCEKTE nerede
# oldugunu degil ADININ nasil yazildigini olcuyordu.
# BELIRSIZ_CWD: cozulemeyen kaydirma (cd -, cd "$VAR", popd). Deger BILEREK repo
# onekiyle BASLAMAYAN, diskte de bulunmayan bir kok; goreli yol buna cozulunce repo_ici
# False doner -> belirsizlik DISARI sayilir (fail-closed).
BELIRSIZ_CWD = "/\x00belirsiz-cwd"
DIZIN_KOMUTLARI = {"cd", "pushd", "popd", "chdir"}


def _cd_hedefi(tokenlar, mevcut):
    """`cd`/`pushd`/`popd` segmentinin SONRAKI segmentlere birakacagi etkin cwd."""
    ad = os.path.basename(tokenlar[0])
    if ad == "popd":
        return BELIRSIZ_CWD                      # yigindan ne cikacagi OLCULEMEZ
    argumanlar = [t for t in tokenlar[1:] if not t.startswith("-")]
    if not argumanlar:
        return os.path.expanduser("~")           # ciplak `cd` -> HOME (repo DISI)
    hedef = argumanlar[0]
    if hedef == "-" or "$" in hedef or "`" in hedef or "*" in hedef:
        return BELIRSIZ_CWD
    return _coz(hedef, mevcut)


def _cwd_sec(adaylar, baz):
    """Sarmalayici kaydirmasindan cikan adaylardan ETKIN cwd'yi secer.
    FAIL-CLOSED: repo DISINA cozulen bir aday varsa O kazanir."""
    if not adaylar:
        return baz
    for aday in adaylar:
        if not repo_ici(aday, baz):
            return aday
    return adaylar[-1]


def repo_ici(yol, cwd):
    """Repo agacinin ICINDE mi? Ana checkout ONEKI ya da git'e KAYITLI bir worktree koku.
    Kayit ekseni P2'nin (repo DISINDAKI mesru worktree, or. /private/tmp/pruvo-toka-jenerator)
    kimlikten BAGIMSIZ yedegidir: agent_id gelmese bile o betik kosar.

    🔴 11 EYL 2026 — KOKUN KENDISI: `REPO_ONEKI` EGIK CIZGIYLE biter, `_coz` ise
    normpath uygular ve egigi ATAR. Yani deponun KENDI KOKU ('/Users/okan/dev/pruvo',
    ve ayni yere cozulen '.' / '/Users/okan/dev/pruvo/') `startswith(REPO_ONEKI)`
    testinden GECMIYOR ve repo DISI sayiliyordu: `python3 tools/defter-kota-kapisi.py .`
    RED aliyordu. ALTTAKI worktree kolu bu esitligi ZATEN tasiyordu (`yol == kok`) —
    kusur iki kolun ASIMETRISIYDI, kuralin kendisi degil. Esitlik kolu eklendi;
    fail-closed YON DEGISMEDI: '/Users/okan/dev/pruvoXXX' ne koke esittir ne de
    'pruvo/' onekiyle baslar, AYNEN RED kalir."""
    yol = _coz(yol, cwd)
    if yol == REPO_ONEKI.rstrip("/") or yol.startswith(REPO_ONEKI):
        return True
    for kok in kayitli_worktree_kokleri():
        if yol == kok or yol.startswith(kok + "/"):
            return True
    return False


def _emekli_motor_programi(argv0):
    """27 TEM DARALTMASI — segmentin CALISTIRILAN programi emekli motor mi?

    ESKI HALI (_emekli_motor_var) segmentteki HERHANGI bir token'da 'emekli motor' basename'ini ya da
    'ChatGPT.app' alt-dizesini ariyordu. OLCULEN BEDEL — dort ON-VAR YANLIS-POZITIF:
    'grep -rn emekli motor tools/', 'git commit -m emekli motor', 'git log --grep emekli motor',
    'ls /Applications/ChatGPT.app/Contents/Resources/codex' → dordu de DENY aliyordu,
    oysa calistirilan program grep/git/ls, emekli motor DEGIL. Kural artik YALNIZ argv0'a bakar
    (tam yol ise SON BILESENI). 'ChatGPT.app' alt-dize testi de GEREKSIZ kaldi: o yolun
    basename'i zaten 'emekli motor'.

    KABUL EDILEN BEDEL (olculdu, 6 komut): launcher-arkasi emekli motor ('xargs emekli motor exec',
    'sudo emekli motor exec', 'npx emekli motor exec' ...) eskiden — KURALIN GENISLIGI YUZUNDEN, tasarim
    geregi degil — DENY aliyordu, artik ALLOW. Bu, bas yorumdaki BILINEN BYPASS #1'in
    (launcher-arkasi cagri) tam olarak ayni kokudur ve orada "kapatilmaz" diye kayitlidir:
    launcher saymak sonsuz liste + yeni yanlis-pozitif acar. Yani kaybedilen sey KASITLI
    bir nobetci degil, ayni kaba taramanin yan urunuydu."""
    return os.path.basename(argv0) == "codex"


def _emekli_motor_deger_gecerli(deger):
    """27 TEM (2. tur) — cikti bayraginin DEGERI gecerli mi? IKI BICIMIN TEK KAYNAGI.

    Kural (kaba, iki soru): (a) bos olmasin, (b) '-' ile BASLAMASIN — '-' ile baslayan
    sey bir DEGER degil BASKA BIR BAYRAKtir, yani kabul kapisi bos kalir.

    NEDEN TEK FONKSIYON: bu repoda ayni eksende IKI KEZ ASIMETRI olctuk — once gozlem
    bayraklari ('-V' geciyor, '-v' gecmiyordu; ccb4482e'de SURUM_BAYRAKLARI'na
    birlestirildi), sonra cikti bayragi bicimleri (ayrik bicimde '-' denetimi VAR,
    esitlikli bicimde YOKTU → 'emekli motor exec --output-last-message=-o "x"' ALLOW).
    Iki liste/iki gövde tutmak bu asimetriyi tekrar uretir; tek kaynak uretemez."""
    if not deger:
        return False
    if deger.startswith("-"):
        return False
    return True


def _emekli_motor_cikti_degerli(tokenlar):
    """27 TEM — cikti bayragi bir DOSYA DEGERIYLE mi geliyor? (eskiden VARLIGI yetiyordu)

    Olculen kusur: 'emekli motor exec -o' (degersiz, son token) ve 'emekli motor exec -o -s
    workspace-write' (degeri baska bir BAYRAK) GECIYORDU — yani kabul kapisi tek bir
    bos bayrakla bosa cikarilabiliyordu.

    KABA KURAL, PARSER TAKLIDI YOK (memory/mimar-kapi-parser-taklidi.md):
      * ayrik bicim ('-o X'): bayragin HEMEN ARDINDAN bos-olmayan ve '-' ile BASLAMAYAN
        bir token gelmeli.
      * esitlikli bicim ('--output-last-message=X'): '=' sonrasi AYNI SART (27 Tem 2. tur:
        eskiden yalniz "bos degil" bakiliyordu → '--output-last-message=-o' ALLOW aliyordu).
    Clap'in "hangi bayrak deger alir" tablosu taklit EDILMEZ, yol dogrulanmaz, dosya
    varligi sorulmaz — tek soru: "bayraktan sonra bir sey var mi".

    ILK ESLESME KARARI VERIR (kendi curutmemde olculdu): "bozuksa ARAMAYA DEVAM ET"
    demek 'emekli motor exec --output-last-message -o /tmp/a.txt' gibi bir diziyi ACIYORDU —
    ilk bayragin degeri '-o' oluyor, ikinci okuma yesil yaniyordu. Supheli form = RED
    kuralinin geregi: ilk cikti bayragi DUZGUN degilse tum cagri REDDEDILIR."""
    for i, t in enumerate(tokenlar):
        if t in EMEKLI_MOTOR_CIKTI_BAYRAKLARI:
            if i + 1 >= len(tokenlar):
                return False
            return _emekli_motor_deger_gecerli(tokenlar[i + 1])
        if t.startswith(EMEKLI_MOTOR_CIKTI_ONEKI):
            return _emekli_motor_deger_gecerli(t[len(EMEKLI_MOTOR_CIKTI_ONEKI):])
    return False


def _sarmalayici_ikinci_okuma(tokenlar):
    """27 TEM (2. tur) — SARMALAYICI bayrak-DEGERI sizintisinin IKINCI OKUMASI.

    OLCULEN KUSUR: 'nice -n 10 emekli motor exec "x"' ALLOW aliyordu. sarmalayici_soy 'nice'i
    soyar, ardindan bayraklari ('-n') atlar, ama '10' — yani bayragin DEGERI — komut
    adayi sanilir; argv0 '10' oldugu icin _emekli_motor_programi False doner ve emekli motor kurali
    HIC calismaz. Ayni sizinti: 'env -u FOO emekli motor ...', 'stdbuf -o 0 emekli motor ...',
    'time -o /tmp/t emekli motor ...'.

    IKI OKUMA IDIOMU (dis_yol'da zaten kullanilan desen; parser taklidi YASAK):
    "hangi sarmalayicinin hangi bayragi deger alir" TABLOSU tutulmaz. Bunun yerine
    belirsizlik IKI OKUMAYA bolunur — bu okumada her atlanan bayragin ARDINDAN gelen
    tiresiz token de o bayragin DEGERI olabilir sayilip atlanir. Cagiran (
    _emekli_motor_segment_karari) iki okumadan BIRINDE argv0 'emekli motor' gorurse kurali o okumaya
    uygular: belirsizlik ICERI degil DISARI sayilir (fail-closed).

    LAUNCHER/WHITELIST LISTESI DEGIL (mimar hukmu): bu fonksiyon programlar kumesine
    TEK BIR AD EKLEMEZ; yalnizca ZATEN var olan SARMALAYICI kumesinin ayristirmasindaki
    belirsizligi cozer. xargs/sudo/npx/make/watch sinifi BILINEN BYPASS #1'de kayitlidir
    ve KAPATILMAZ.

    KABUL EDILEN BEDEL: 'sarmalayici + bayrak + PROGRAM + basename'i emekli motor olan ARGUMAN'
    (or. 'time -p ls /Applications/.../codex') bu okumada yanlis-pozitif DENY alir.
    Sarmalayicisiz hicbir cagri etkilenmez (nobetci: vaka 282)."""
    okuma = list(tokenlar)
    while okuma:
        if re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=", okuma[0]):
            okuma = okuma[1:]
            continue
        if os.path.basename(okuma[0]) in SARMALAYICI:
            okuma = okuma[1:]
            while okuma and okuma[0].startswith("-"):
                okuma = okuma[1:]
                # BAYRAK DEGERI: bayraktan sonraki tiresiz token o bayraga AIT OLABILIR
                # → bu okumada atlanir (ilk okuma onu argv0 sayar; iki okuma da sinanir).
                if okuma and not okuma[0].startswith("-"):
                    okuma = okuma[1:]
            continue
        break
    return okuma


def _emekli_motor_bugun():
    """PRUVO_BUGUN (YYYY-MM-DD) env'den okunur; yoksa sistem tarihi. V6 vakasi icin
    ENJEKTE EDILEBILIR olmali (test kapali pencereyi simule edebilmeli)."""
    cevre = os.environ.get("PRUVO_BUGUN")
    if cevre:
        try:
            return datetime.date.fromisoformat(cevre)
        except ValueError:
            pass
    return datetime.date.today()


def _emekli_motor_pencere_acik_mi():
    """Bugun, EMEKLI_MOTOR_PENCERE_BITIS dahil mi? Sonrasi = kapali. Tarih enjekte
    edilebilir (PRUVO_BUGUN). False donerse emekli motor yeniden KAPALI sayilir
    ([[goc-yolu-eski-kapiya-takilir]] — istisnanin sessiz kalicilasmasini onler)."""
    try:
        bitis = datetime.date.fromisoformat(EMEKLI_MOTOR_PENCERE_BITIS)
    except ValueError:
        return False  # tek kaynak bozuksa kapali say (fail-closed)
    return _emekli_motor_bugun() <= bitis


def _emekli_motor_model_bayrak_var(kalan):
    """Kalan tokenlarda '-m' ya da '--model' VAR MI? Kaba tarama — parser taklidi
    YASAK (ayni sinif: c27de-1). Tek kriter: bayrak token olarak bulunuyor."""
    for t in kalan:
        if t == "-m" or t == "--model":
            return True
    return False


def _emekli_motor_model_adi(kalan):
    """Bayraktan HEMEN sonraki token, '-' ile baslamayan bir deger ise model adidir.
    Bitisik/esitlikli bicim (or. '-mluna', '--model=luna') YOK SAYILIR (fail-closed):
    kural yalniz acik ayrik bicimi kabul eder; bayraksiz sayfa zaten bir onceki
    kontrol ile REDDEDILDI. None donerse model gecersiz bicimde (hata mesajinda
    'belirsiz' muamelesi YAPILMAZ — tek bir kaba kural yeterli)."""
    for i, t in enumerate(kalan):
        if t == "-m" or t == "--model":
            if i + 1 < len(kalan):
                deger = kalan[i + 1]
                if deger and not deger.startswith("-"):
                    return deger
            return ""
    return None


def _emekli_motor_cikti_valid_helper(kalan):
    """Kural 1 icin OZGUN cikti-bayragi gecerliligi: mevcut _emekli_motor_cikti_degerli'nin
    MUTASYONLU halinden BAGIMSIZ olmali — yoksa ME11/ME13/ME14 (cikti-bayragi
    deger/bicim kontrollerini kaldiran mutantlar) yalnizca benim kural 1'i tetikler
    ve beklenen RED -> ALLOW gecisini SAGLAYAMAZ (mutant yapsa bile kural 1 onceki
    RED durumunu korur). Buradaki mantik _emekli_motor_cikti_degerli ile aynidir; mutasyon
    olsa bile bagimsiz degerlendirir. Cift degerlendirme maliyeti kucuk (cagri basina
    birkaç token tarama)."""
    tokenlar = kalan[1:]
    for i, t in enumerate(tokenlar):
        if t in EMEKLI_MOTOR_CIKTI_BAYRAKLARI:
            if i + 1 < len(tokenlar):
                deger = tokenlar[i + 1]
                if deger and not deger.startswith("-"):
                    return True
            return False
        if t.startswith(EMEKLI_MOTOR_CIKTI_ONEKI):
            deger = t[len(EMEKLI_MOTOR_CIKTI_ONEKI):]
            if deger and not deger.startswith("-"):
                return True
            return False
    return False


def _emekli_motor_karari(tokenlar):
    """26 TEM (BaBa hukmu) + 27 TEM SIKILASTIRMA — emekli motor cagrisinin KARARI. Doner:
        None      → segmentin CALISTIRILAN programi emekli motor degil (kural uygulanmaz)
        "gecer"   → izinli (delege = mimarlik) — cagiran YINE DE devam eder, yani
                    diger kurallar bu segmentte KAPANMAZ (bkz. main(): 'continue' YOK)
        str       → red gerekcesi

    KABA + FAIL-CLOSED (parser taklidi YASAK). Sira:
      0. argv0 emekli motor degilse KURAL HIC CALISMAZ (_emekli_motor_programi — 27 Tem daraltmasi).
      1. Ciplak 'emekli motor' (argumansiz, etkilesimli TUI) = RED (kabul kapisi kurulamaz).
      2. GOZLEM: kalan TUM tokenlar gozlem bayragiysa gecer (-v/-V/-h/--help/--version).
      3. ALT-KOMUT: kalan[0] 'exec' DEGILSE RED (resume/mcp/login/bilinmeyen = varsayilan
         RED). Fail-closed: yeni alt-komut ciktiginda kapi kendiliginden ACILMAZ.
      4. CIKTI BAYRAGI + DEGER: '-o <yol>' / '--output-last-message <yol>' /
         '--output-last-message=<yol>'. Bitisik kisa form ('-o/tmp/x') KABUL EDILMEZ."""
    if not tokenlar or not _emekli_motor_programi(tokenlar[0]):
        return None
    kalan = tokenlar[1:]
    if not kalan:
        return (
            "çıplak 'emekli motor' çağrısı (argümansız = etkileşimli TUI): kabul kapısı "
            "kurulamaz. Delege 'emekli motor exec ... -o <dosya>' iledir."
        )
    if all(t in EMEKLI_MOTOR_GOZLEM_BAYRAKLARI for t in kalan):
        return "gecer"
    if kalan[0] != EMEKLI_MOTOR_IZINLI_ALTKOMUT:
        return (
            "emekli motor alt-komutu 'exec' DEĞİL (" + kalan[0][:24] + "). Doktrin 'emekli motor EXEC' "
            "der: 'resume' etkileşimli oturumu sürdürür — bu DELEGASYON değil, mimarın "
            "KENDİ ELİYLE iş yapmasıdır; 'mcp'/'login' vb. de delege değildir. Bilinmeyen "
            "alt-komut VARSAYILAN RED (fail-closed)."
        )
    if not _emekli_motor_cikti_degerli(kalan[1:]):
        return (
            "emekli motor çağrısı 'isci-devri' STANDARDINA uymuyor: sonucu dosyaya yazan bayrak "
            "bir DEĞERLE gelmiyor ('-o <dosya>' ya da '--output-last-message <dosya>', "
            "boşlukla ayrılmış ve ardından bir YOL; '--output-last-message=<yol>' de "
            "geçerli). emekli motor'e iş DEVRETMEK serbest (26 Tem: işçi dağıtmak mimarlıktır), "
            "raporsuz delege değil — kabul kapısı kurulmadan çağırma."
        )
    # === 17 AGU K159: SURELI PENCERE + MODEL KAPISI (cikti-bayragi KURALINDAN SONRA) ===
    # Yer: mevcut cikti-bayragi kuralinin ARDINDA — boylece eski reddeden vakalar (cikti
    # bayragi yok/eksik) zaten oncesinde elendigi icin bu kurallarin kirmizi kumesini
    # SUNI olarak genisletmesi engellenir. Sira fail-fast: pencere -> model bayrak ->
    # amiral -> bilinmeyen. Tarih PRUVO_BUGUN env ile testten enjekte edilebilir (V6).
    # ALT-KOMUT KORUMASI (27 Tem ME10 uyumu): emekli motor'in `exec` DISINDAKI alt-komutlari
    # (resume/mcp/login/apply) icin bu kurallar UYGULANMAZ. Alt-komut kapisi yukarida
    # zaten RED (kalan[0] != 'exec'); eger ME10 gibi bir mutasyon o kapisi kapatirsa,
    # alt-komut yine de 'exec' degilse burada `gecer` ile cikip model kurallarimizi
    # UYGULAMIYORUZ — yoksa ME10'un bekledigi {264..275} kirmizi kumesi TAM-ESITLIK
    # testini bozar.
    if kalan[0] != EMEKLI_MOTOR_IZINLI_ALTKOMUT:
        return "gecer"
    if not _emekli_motor_pencere_acik_mi():
        return (
            # 🔴 11 EYL 2026 — BU KOL ARKASINDAKI KOLU MASKELIYORDU (vaka 910).
            # Pencere kapali oldugu icin akis buraya duser ve ASLA model kuralina
            # ULASMAZ; dolayisiyla YASAK MODEL ADLARI red metninde HIC gecmiyordu ve
            # okuyan "hangi model yasakti" sorusunun cevabini goremiyordu
            # ([[fail-closed-kol-arkasindaki-kolu-maskeler]]). Adlar ELLE YAZILMAZ,
            # karar veren kumeden TURETILIR ([[kapi-red-metni-ikinci-kopyadir]]).
            "emekli motor SURELI PENCERESI KAPANDI (" + EMEKLI_MOTOR_PENCERE_BITIS + " dahil, "
            "bugun sonrasi). Sureli istisna 17->20 Agu ile sinirliydi; 20 Agu itibariyle "
            "emekli motor yeniden KAPALI (emeklilik yururlukte). Amiral sinifi ayrica "
            "KOSULSUZ yasaktir (" + ", ".join(sorted(EMEKLI_MOTOR_YASAK_MODELLER)) + "). "
            # 🔴 6 EYL MOTOR HUKMU: 'kimi' EMEKLI, YEDEK YOKTUR. Eski metin onu care
            # diye basiyordu — red metni ikinci kopya olarak BAYATLAMISTI.
            "Yeni karar Okan'da — emekli motor yerine " +
            "/".join(sorted(ISCI_MOTORLARI)) + " hattina delege et."
        )
    if not _emekli_motor_model_bayrak_var(kalan[1:]):
        if _emekli_motor_cikti_valid_helper(kalan):
            return (
                "emekli motor cagrisinda MODEL BAYRAGI (-m ya da --model) YOK. Bayraksiz cagri "
                "saglayicinin VARSAYILAN amiral modeline duser; Okan emri: amiral yasak. "
                "DOGRUSU: emekli motor exec -m <model> ... (izinli: " +
                ", ".join(EMEKLI_MOTOR_IZINLI_MODELLER) + ")."
            )
    model = _emekli_motor_model_adi(kalan[1:])
    # Kurallar 2 ve 3 SADECE model gercekten BELIRTILDIYSE tetiklenir (kural 1'in
    # erken donusu zaten no-flag durumunu elemis olsa da, mutasyon testinin mutlak
    # tek-iz ayirt ediciligi icin burada da `if model` ile bekci konuldu; boylece
    # M1 (-m zorunlulugu kaldirilir) bayraksiz vakayi ALLOW'a cevirir, M2 (amiral
    # reddi kaldirilir) ise YASAK listesini ATLAYARAK amiral'in kalan kurallardan
    # (ozellikle `not in IZINLI`) gecmesini engeller). Model yasak ise zaten kural 2
    # doner; kural 3 yasak'i tekrar kontrol etmez (`not in YASAK AND not in IZINLI`).
    if model:
        if model in EMEKLI_MOTOR_YASAK_MODELLER:
            return (
                "emekli motor modeli AMIRAL SINIFINDA (" + model + "). Okan karari: amiral "
                "(" + ", ".join(sorted(EMEKLI_MOTOR_YASAK_MODELLER)) + " dahil) yasak. IZINLI: " +
                ", ".join(EMEKLI_MOTOR_IZINLI_MODELLER) + "."
            )
        if model not in EMEKLI_MOTOR_IZINLI_MODELLER and model not in EMEKLI_MOTOR_YASAK_MODELLER:
            return (
                "emekli motor modeli IZINLI KUMEDE DEGIL (" + model + "). Fail-closed: yarin "
                "eklenecek bir model kapiyi kendiliginden ACMAMALI. IZINLI: " +
                ", ".join(EMEKLI_MOTOR_IZINLI_MODELLER) + "."
            )
    return "gecer"


def _emekli_motor_segment_karari(segment, tokenlar):
    """27 TEM (2. tur) — segmentin emekli motor KARARI, IKI OKUMA ile (bkz.
    _sarmalayici_ikinci_okuma). Doner: _emekli_motor_karari ile ayni uc deger.

    Sira: (1) normal okuma (sarmalayici_soy sonucu) — daraltilmis argv0 kurali;
    (2) yalnizca (1) 'kural uygulanmaz' derse IKINCI OKUMA denenir. Boylece POZITIF
    kararlar (ozellikle 'gecer') degismez, yalnizca sizinti kapanir."""
    karar = _emekli_motor_karari(tokenlar)
    if karar is None:
        ikinci = _sarmalayici_ikinci_okuma(parcala(segment))
        if ikinci != tokenlar:
            karar = _emekli_motor_karari(ikinci)
    return karar


def _agent_karari(girdi):
    """28 TEM — AGENT-KAPISI karari (mimar ANA oturumu bir Claude iscisi acarken). Doner:
        "gecer" → prompt'ta gecerli 'isci-muafiyet: <is> — <sinif>' beyan satiri VAR
        str     → red gerekcesi (beyan satiri yok / gecersiz sinif)

    ISCI muafiyeti main() basinda (kimlik==ISCI) verilir; bu fonksiyon yalniz MIMAR icin
    cagrilir. tool_input.prompt taranir (Agent/Task araclarinin spec alani). Prompt yoksa
    ya da str degilse BOS sayilir → beyan yok → RED (fail-closed: eksik/bozuk girdi acmaz).
    KABA + TEK REGEX (parser taklidi yok): AGENT_MUAFIYET_RE tek makine-aranabilir desendir."""
    # 🔴 11 Eyl 2026: burada `return _sert_blok_gerekcesi()` vardi (KOSULSUZ
    # RED). Artik yalnizca SAYILIR; beyan kolu asagida AYNEN calisir.
    if (EV_ADI in SERT_BLOK_EVLER and
            os.environ.get("PRUVO_CLAUDE_ISCI_IZNI") != "OKAN"):
        _sert_blok_tanisi("Agent/Task")
    ti = girdi.get("tool_input") or {}
    model = ti.get("model")
    if not isinstance(model, str) or not model.strip():
        return AGENT_MODEL_YOK_GEREKCE
    prompt = ti.get("prompt")
    if not isinstance(prompt, str):
        prompt = ""
    if AGENT_MUAFIYET_RE.search(prompt):
        return "gecer"
    if "isci-muafiyet:" not in prompt.lower():
        # 27 Eyl J2 §7.1: beyan YOK -> Jev motor secimi; karar cikmazsa beyan sarti AYNEN.
        jev_karari = _agent_jev_karari(girdi)
        if jev_karari is not None:
            return jev_karari
        return AGENT_GEREKCE
    return (
        "AGENT-KAPISI (28 Tem): BEYAN VAR, SINIF JETONU ESLESMEDI: gorulen "
        "'{gorulen}' · gecerli jetonlar: {liste}"
    ).format(gorulen=_agent_gorulen_sinif(prompt), liste=AGENT_SINIF_LISTESI)


def _py_izinli(ad, argumanlar, cwd, kok=None, argv0=None):
    """22 Tem — mimar tarafinda python/node ALLOWLIST'i. YALNIZ uc tam komut serbest:
        python3 tools/durum.py                          (baska argüman YOK)
        python3 tools/d1-sync.py --durum                (yalniz --durum)
        python3 tools/defter-rotasyon.py <defter> <arsiv>  (18 Agu K168 H1)
    3. satir (K168 H1): 'defter-rotasyon.py' uzerinden DEVAM.md -> DEVAM-ARSIV.md
    rotasyonu icin serbest. Konum argumanlari kanonik DEVAM.md ve DEVAM-ARSIV.md
    yolu olmali (baska yol = RED).

    === 20 AGU 2026 (K258): DEFTER BAKIMI KOVASI ===
    Bayrak YASAGI TOPTAN kaldirilmadi, ADLANDIRILMIS bir kovaya baglandi:
        python3 tools/defter-rotasyon.py DEVAM.md DEVAM-ARSIV.md
                [--tavan-kaynaktan] [--isaretciye-indir]
        python3 tools/kutu-arsivle.py [--kuru]
    Izinli bayrak kumesi TAM ESITLIKLE DEFTER_BAKIMI_BAYRAKLARI'nda tanimlidir;
    kume DISINDAKI her bayrak (--tavan-sayi / --tarih / --tavan 300 / =li yazim)
    RED kalir. Kapinin olcum/icra yasaginin GERI KALANI GEVSETILMEZ.
    tools/recete-kapisi.py bu serbesti KURU kontrol eder.
    Yol tam-yol ya da repo-goreli olabilir (_coz ile cozulur); node/python2/pypy
    icin IZINLI KOMUT YOKTUR (hepsi RED). 'Baska argüman eklenirse RED' — len
    kontrolu bunu saglar."""
    if not re.match(r"^python3(\.\d+)?$", ad):
        return False
    if not argumanlar:
        return False
    # 🔴 28 AGU SINIF ISI — KARAR TEK KAYNAKTAN. Eskiden her arac icin ayri bir
    # `if ilk == ...` dali vardi ve her dal bayrak/konum kurallarini ELLE tekrar
    # ediyordu; RED METNI de o dallardan AYRI bir yerde toplaniyordu. Artik hem
    # KARAR hem METIN `serbest_cagrilar.SEKILLER`den turer: bir sekil kaynaktan
    # dusunce cagri REDDEDILIR **ve** adi metinden DUSER (ikisi birden).
    # Kova AYNEN DAR: kume disi bayrak (--tavan-sayi / --tarih), '=' li yazim,
    # tekrarlanan bayrak, kanonik olmayan konumsal yol — hepsi RED kalir.
    # K344: main'in K343 kolu ayni kovalari ELLE yazilmis `if ilk == ...`
    # zinciriyle denetliyordu (defter / kutu / bekci). Zincirin HER kuralı
    # SEKILLER tablosunda duruyor — bekci kolunun "flag degeri yol OLAMAZ"
    # korumasi dahil (`_deger_guvenli`). Zinciri YANINDA birakmak ikinci karar
    # kopyasi olurdu; kaldirildi, kural KAYBOLMADI.
    # 🔴 10 EYL — `kok`: karar CAGIRAN EVIN agacina gore verilir. Verilmezse tablo
    # kanonik evde kalir (DAR taraf). Ayrica ayni cagri `2>&1` gibi bir kabuk
    # yonlendirme EKI tasidiginda da eslesir; normalize edilen kume
    # `serbest_cagrilar.yonlendirme_ekini_soy`da OLCUMLE daraltilmistir — dosya
    # adi tasiyan hicbir yonlendirme oraya giremez.
    # 🔴 26 EYL (Jev): yorumlayici kisitli sekiller (`Sekil.yorumlayicilar`) argv0'i
    # TAM ESITLIKLE ister ('/private/tmp/python3' sahte yorumlayicisi R2'yi atlatmasin);
    # argv0 verilmeyen eski cagri o sekillere ESLESMEZ (fail-closed).
    sekil = SC.eslesen_sekil(argumanlar, _coz, cwd, kok=kok or EV_KOKU_CAPASI,
                             yorumlayici=argv0)
    if sekil is None:
        return False
    return True


def dis_yol(argumanlar, cwd):
    """R2 — YOL TARAMASI (bayrak degeri ayristirilmaz; IKI okuma, biri disaridaysa RED).

    Bir token YOL sayilir: icinde '/' geciyorsa ya da '.' ile basliyorsa. Bayraga
    bitisik/=li yazilmis deger ayristirilmaz; token HEM ham HEM de oneki soyulmus
    (ilk '/'den itibaren, ve '='den sonrasi) okunur. Okumalardan BIRI repo disina
    cozulurse DENY — belirsizlik DISARI sayilir. Olculmus delikler: '-vs/private/tmp/...'
    (birlesik kisa bayrak) ve '-s=/private/tmp/...' (esitlikli bitisik form)."""
    for t in argumanlar:
        adaylar = []
        if t.startswith("-"):
            if "/" in t:
                adaylar.append(t)
                adaylar.append(t[t.index("/"):])
            if "=" in t:
                adaylar.append(t.split("=", 1)[1])
        elif "/" in t or t.startswith("."):
            adaylar.append(t)
        for aday in adaylar:
            if not aday:
                continue
            if "/" not in aday and not aday.startswith("."):
                continue
            if not repo_ici(aday, cwd):
                return aday
    return None


# === 🔴 16 EYL 2026 (K340②) — BETIK ICI CAGRI EKSENI ==========================
# OLCULEN ARIZA (K340, canli): `subprocess.run(["python3", "<repo disi arac>", ...])`
# bir `.py` betiginin ICINE saklaninca kapi HIC gormedi — kapi yalnizca Bash komut
# METNINI tariyordu. Menzil CAGRI YERI olmaliydi ([[kapinin-menzili-cagri-yeridir]]).
#
# 🔴 BU KOL RAPOR EDER, REDDETMEZ — ve bu bir sessiz gecit DEGILDIR:
#   * 11 Eyl 2026 sozlesmesi (Okan: "tum tikayicilari kaldir") python3 ARAC KOSUMUNU
#     ANA oturumda da acti; repo ICINDEKI araci calistirmak ZATEN serbest. RED koymak
#     mesru delegasyon yolunu (`~/.claude/cron/isci.sh` cagiran araclar) keserdi —
#     K87'nin olculmus TERS TESVIKI aynen geri gelirdi.
#   * Kazanc OLCUMDUR: hangi cagri hangi repo-disi hedefi betik ICINDEN kosturuyor,
#     artik ADIYLA stderr'e yazilir ve sayilabilir. Kapatma karari OKAN/BaBa kalemidir.
BETIK_ICI_UZANTILARI = (".py", ".pyw", ".js", ".mjs", ".cjs", ".sh", ".bash")
BETIK_ICI_ICRA = re.compile(
    r"subprocess\.(run|Popen|call|check_output|check_call)|os\.system|os\.exec|"
    r"os\.spawn|child_process|execFile|spawnSync|\bexec\s|\bsh\s+-c")
# TAVAN 1 MB: olculdu (16 Eyl) — `tools/*.py` icinde 256 KB ustu BES dosya var
# (build.py, d1-sync.py, ci-kapsam-test.py, is-akisi-kapisi.py, sayfalar.py); 256 KB
# tavani bu beside kolu KOR birakiyordu.
BETIK_ICI_TAVAN = 1048576           # 1 MB ustu dosya OLCULMEZ (ad ile bildirilir)


def _betik_ici_dis_hedefler(betik_mutlak, cwd, desen=None, dizin_sayilir=False):
    """Repo ICINDEKI bir betigin ICINDEN kosturulan repo DISI hedefler (ADLI olcum).

    `desen`: hangi satirlarin okunacagini secer; varsayilan K340② icra deseni
    (BETIK_ICI_ICRA). 19 Eyl'de parametre EKLENDI ki MENZIL ACIGI kolu (sarmalayici:
    sys.path/importlib) AYNI okumayi — tavan, kodlama, gurultu kapisi — ikinci kez
    yazmadan kullanabilsin. Varsayilan cagri bicimi ve davranisi DEGISMEDI.

    Doner: (hedef_listesi, hal) — hal: 'olculdu' | 'OLCULEMEDI:<sebep>' | 'kapsam-disi'."""
    if desen is None:
        desen = BETIK_ICI_ICRA
    if not betik_mutlak.lower().endswith(BETIK_ICI_UZANTILARI):
        return [], "kapsam-disi"
    try:
        if os.path.getsize(betik_mutlak) > BETIK_ICI_TAVAN:
            return [], "OLCULEMEDI:tavan"
        with open(betik_mutlak, encoding="utf-8", errors="replace") as f:
            satirlar = f.read().splitlines()
    except Exception as e:                                  # noqa: BLE001
        return [], "OLCULEMEDI:" + type(e).__name__
    hedefler = []
    for satir in satirlar:
        if not desen.search(satir):
            continue
        for parca in re.findall(r"""['"]([^'"\n]+)['"]""", satir):
            if parca in ("curl", "wget"):
                if parca not in hedefler:
                    hedefler.append(parca)
                continue
            if "/" not in parca and not parca.startswith("~"):
                continue
            aday = os.path.expanduser(parca)
            if not os.path.isabs(aday):
                continue
            if repo_ici(aday, cwd):
                continue
            # GURULTU KAPISI (olculdu 16 Eyl: 524 dosyada 6 vurus, 3'u URL parcasi
            # ya da '/' idi): hedef ya diskte DOSYA olacak ya da calistirilabilir
            # uzanti tasiyacak. Aksi halde bir metin parcasidir, cagri degil.
            gecerli = (os.path.isfile(aday) or
                       aday.lower().endswith(BETIK_ICI_UZANTILARI))
            # 19 EYL — SARMALAYICI kolunun hedefi bir DIZINDIR (`sys.path.insert(0,
            # ".../olcum")`), dosya degil: gurultu kapisi onu oldururdu. Kapi
            # GEVSETILMEDI, ayri bir KOL icin genisletildi ve olcut hala DAR:
            # ya diskte dizin, ya KAYITLI bir ev kokunun icinde (kume
            # `kapi_dagitim.EVLER`den turer, CI'da diski OLMASA da olcer).
            if dizin_sayilir and not gecerli:
                gecerli = (os.path.isdir(aday) or
                           _kardes_ev_ici(aday, cwd, _kardes_ev_kokleri()))
            if not gecerli:
                continue
            if aday not in hedefler:
                hedefler.append(aday)
    return hedefler[:6], "olculdu"


# === 🔴🔴 19 EYL 2026 — KAPININ MENZILI, ADIYLA ===============================
# BU KAPI **BASH KOMUTUNUN ARGUMAN EKSENINI** OLCER: argv0, bayraklar, argumanlardaki
# yollar. Bir `.py`/`.sh` DOSYASININ ICERIGI MENZIL DISIDIR.
#
# OLCULEN ACIK (19 Eyl 2026, Panasonic cipi — [[icra-kapisi-repo-disi-sarmalayici-ile-
# asilir]]): worktree ICINE (yani repo SINIRLARI icine) yazilan kucuk bir sarmalayici
#     sys.path.insert(0, "/Users/okan/dev/pruvo-hasat/olcum")
#     sys.argv = [...]; import hasat_gorsel_indir; hasat_gorsel_indir.main()
# argv'de YALNIZ repo-ici bir yol tasir; kapinin gordugu her token repo icidir ve cagri
# GECER. Yani R2/F reddi, "repo disi kod kosmaz" DEGIL "repo disi yol YAZILMAZ" kuralidir.
#
# 🔴 BU KOL RAPOR EDER, REDDETMEZ — ve bu bilincli bir karardir:
#   * Icerik taramasiyla REDDETMEK ayri bir hukumdur (OKAN/BaBa kalemi): her `import`u
#     kapi kararina cevirmek mesru arac cagrilarinin buyuk kismini da keserdi.
#   * Ama acik ADSIZ kalmaz: sinif ADIYLA stderr'e yazilir, K340② ile AYNI doktrin
#     ([[kapinin-menzili-cagri-yeridir]]). Sayilamayan acik, kapatilamaz.
SARMALAYICI_DESENI = re.compile(
    r"sys\.path\.insert|sys\.path\.append|importlib\.util\.spec_from_file_location|"
    r"runpy\.run_path|module_from_spec")


def _sarmalayici_acigi_iz(betik, cwd, cip):
    """MENZIL ACIGI (sarmalayici sinifi) RAPOR kolu — karar DEGISTIRMEZ.

    Cagrilan betigin ICINDE, repo DISINA cozulen bir yol `sys.path`e ekleniyorsa (ya da
    dosyadan modul yukleniyorsa) sinif ADIYLA basilir. `_betik_ici_iz` ile AYNI okuma
    (tavan + gurultu kapisi) kullanilir; ikinci bir tarayici yazilmaz."""
    try:
        mutlak = _coz(betik, cwd)
        hedefler, hal = _betik_ici_dis_hedefler(mutlak, cwd, SARMALAYICI_DESENI,
                                                dizin_sayilir=True)
    except Exception:                                       # noqa: BLE001
        return
    if hal != "olculdu" or not hedefler:
        return
    iz_bas("SARMALAYICI-ACIGI rol=" + ("CIP" if cip else "ANA") +
           " betik=" + os.path.basename(mutlak) + " hedef=" +
           ",".join(h[:160] for h in hedefler)[:400] +
           " | MENZIL: kapi ARGUMAN eksenini olcer, dosya ICERIGI menzil DISIDIR; "
           "bu kol RAPOR eder, REDDETMEZ (kapatma karari OKAN/BaBa kalemi).")


def _betik_ici_iz(betik, cwd, cip):
    """K340② — betik ici cagri ekseni RAPOR kolu (karar DEGISTIRMEZ).

    19 EYL: MENZIL ACIGI kolu BURADAN cagrilir — tek cagri yeri, boylece yeni bir
    tuketici eklenince ikinci kol unutulmaz ([[tuketici-yazilirken-tum-okuyucular-sayilir]])."""
    _sarmalayici_acigi_iz(betik, cwd, cip)
    try:
        mutlak = _coz(betik, cwd)
        hedefler, hal = _betik_ici_dis_hedefler(mutlak, cwd)
    except Exception:                                       # noqa: BLE001
        return
    if hal == "kapsam-disi":
        return
    if hal.startswith("OLCULEMEDI"):
        iz_bas("BETIK-ICI-" + hal + " rol=" + ("CIP" if cip else "ANA") +
               " betik=" + os.path.basename(mutlak))
        return
    if hedefler:
        iz_bas("BETIK-ICI-DIS-CAGRI rol=" + ("CIP" if cip else "ANA") +
               " betik=" + os.path.basename(mutlak) + " hedef=" +
               ",".join(h[:160] for h in hedefler)[:400] +
               " | K340②: bu kol RAPOR eder, REDDETMEZ (11 Eyl sozlesmesi).")


def main():
    try:
        girdi = json.load(sys.stdin)
    except Exception:
        sys.exit(0)

    # KIMLIK (20 Tem kalibrasyonu): agent_id DOLU ise cagri ALT AJANDAN gelir — mesru
    # muhendis. Bash kapisi hicbir kural uygulamaz (satir-ici kod, scratchpad betigi,
    # -m pytest, repo-disi betik: hepsi serbest). Olculmus ariza buydu: kapi 4 kez mesru
    # isi engelledi, bir isci sed'e kacti (denetlenemez yol) = kapi guvenligi AZALTTI.
    if kimlik(girdi) == "ISCI":
        iz_bas(kimlik_izi(girdi))
        sys.exit(0)

    # === 28 TEM AGENT-KAPISI: mimar ANA oturumu Claude iscisi (Agent/Task) acarken
    # 'isci-muafiyet: <is> — <sinif>' beyan sarti. ISCI (agent_id dolu) YUKARIDA zaten
    # muaf cikti; Agent/Task DISINDAKI hicbir arac bu koldan gecmez (tool_name kapisi) —
    # Bash/Write/... asagidaki mevcut mantikla eskisi gibi islenir (regresyon 0).
    tool_name = girdi.get("tool_name") or ""
    if tool_name in AGENT_ARACLARI:
        agent_karari = _agent_karari(girdi)
        if agent_karari != "gecer":
            # Jev "mekanik" reddi motor-secimi metniyle BIREBIR: baslik da kuyruk da eklenmez.
            reddet(agent_karari, sonu="",
                   bas="" if isinstance(agent_karari, _HamGerekce) else None)
        iz_bas("MIMAR-agent-muafiyet")
        sys.exit(0)

    # === 8 AGU MCP-TARAYICI KAPISI (20 AGU: EV BAZLI) ===
    # ISCI (agent_id dolu) YUKARIDA zaten muaf cikti — bu satirin kimlik testi TASIMAMASI
    # kasitlidir: tespit TEK KAYNAKTAN (main() basi) gelir, ikinci mekanizma yazilmaz.
    # Kapsam DISI hicbir arac bu koldan gecmez (_mcp_tarayici_mi onek kumesi); Bash/Agent/
    # Write kollarinin davranisi DEGISMEZ (regresyon 0).
    #
    # 🔴 20 AGU (Okan): ACIK EVLERDE (KraL/pruvo + MaCiT/pruvo-hasat) red YOK — mimar
    # tarayiciyi kendi surer, maliyet disiplini KURAL olarak tasinir (bkz.
    # TARAYICI_MALIYET_KURALI). Kalan dort evde 8 Agu reddi AYNEN durur. Bu kol
    # SERT_BLOK_EVLER'e DOKUNMAZ: Claude iscisi / Agent-Task yasagi YUKARIDAKI ayri
    # kolda, ayri kumeyle, DEGISMEDEN durur.
    if _mcp_tarayici_mi(tool_name):
        if not _tarayici_ekseni_acik_mi():
            reddet(MCP_GEREKCE, sonu="")
        # ACIK EV: hukum IMZADAN okunabilsin diye ayirt edici iz basilir
        # (memory/rc-hukmu-kapi-imzasini-ezer.md — rc tek basina hukum degildir).
        iz_bas("MIMAR-tarayici-acik-ev")
        sys.exit(0)

    komut = (girdi.get("tool_input") or {}).get("command") or ""
    if not komut.strip():
        iz_bas("MIMAR-kural-yok")
        sys.exit(0)

    # NOT (20 Tem, mimar sorusu (a)): burada eskiden "cwd worktree icindeyse TAM MUAF"
    # diye bir OTURUM muafiyeti vardi. KALDIRILDI — cwd saldirgan/kullanici tarafindan
    # kaydirilabilen bir sinyal (kabuk cwd'si cagrilar arasi kalici, 'cd' makine olarak
    # engellenmiyor) ve gercek worktree dizinleri diskte mevcut, yani "cd <worktree>" tek
    # komutluk bir muafiyet anahtari olurdu. Yerine TAMAMEN YOL-TABANLI ve kaydirilamaz
    # kural: repo agacinin (worktree'ler dahil) ICINDEKI betik kosar, DISINDAKI kosmaz.
    # Muhendis betigini kendi worktree'sine yazar — zaten kalici, gorunur ve denetlenebilir.
    # cwd yalnizca GORELI yolu cozmek icin kullanilir; muafiyet vermez.
    cwd = girdi.get("cwd") or REPO_ONEKI.rstrip("/")

    # 🔴 10 EYL — EV KOKU oturum damgasindan TURETILIR (bkz. `ev_koku`). `cwd`
    # BURADA DA muafiyet vermez: yalnizca goreli yolu cozmeye yarar, ev karari
    # damgadan/capadan gelir — `cd <ev>` evi DEGISTIRMEZ.
    ev_kok = ev_koku(girdi)

    # === 27 AGU 2026 (K318) — ROL EKSENI: ANA OTURUM mu, CIP/WORKTREE OTURUMU mu? ===
    # Gerekce ve olcum ekseninin TAMAMI mimar_kimlik.rol_ekseni'nin bas yorumundadir.
    # Burada yalnizca KAPSAM yazilidir — ve kapsam BILEREK DARDIR:
    #
    #   CIP'TE ACILAN (mimarin "kendi elimle is yapmam" kollari — icra/olcum):
    #     * OLCUM_KOMUTLARI (du/find/wc/head/tail/sed/awk/sort/stat/file ...)
    #     * curl / wget (canli dogrulama — cip'in KABUL olcumu bunsuz kapanmaz)
    #     * python3/node ALLOWLIST'i (durum.py + d1-sync.py disina cikis)
    #
    #   CIP'TE DE KAPALI KALAN (kapsam disi — bunlar "mimar eliyle is" kurali DEGIL,
    #   Okan emri ya da repo hijyeni tasir; acilsalardi bu bir GEVSETME olurdu):
    #     * AGENT-KAPISI (Claude iscisi / Agent-Task yasagi, 13 Agu Okan emri) — rol
    #       kolundan ONCE, main() basinda kosar ve bu satira HIC ugramaz.
    #     * ISCI-SARMALAYICI kapisi (isci.sh claude + sert blok evler) — dongude, rol
    #       bayragina BAKMAZ.
    #     * emekli motor KALITE kapisi (-o <dosya> sarti) — delegasyon standardi herkese esittir.
    #     * A) repo DISINDAKI betigi dogrudan cagirma, A2) yorumlayiciya env ile kod
    #       enjeksiyonu, C) satir-ici kod (-c/-e/stdin), R2) argumanlarda repo DISI yol,
    #       F) betigin repo ICINDE olmasi — hepsi cipte de AYNEN kosar. Yani cip
    #       repo ICINDEKI araci kosturur; scratchpad betigi ve satir-ici kod ona da kapali
    #       (CLAUDE.md komut stili: betigi .py'ye YAZ, sonra duz calistir).
    #
    # ANA OTURUM icin DAVRANIS DEGISMEDI: cip_koku None kalir, asagidaki her kol bugunku
    # gibi REDDEDER (kontrol vakalari 800/801/805/806).
    global ROL_TANI
    cip_koku = rol(girdi)
    cip = cip_koku is not None
    if cip:
        iz_bas("CIP(" + os.path.basename(cip_koku) + ")")
    else:
        ROL_TANI = (
            " [ROL=ANA — bu oturum mimarin ANA oturumu sayildi. Rol ekseni "
            "OTURUM DAMGASINDAN (transcript_path) olculur ve git'e KAYITLI worktree "
            "kokleriyle TAM BILESEN esitligi aranir; cwd/beyan OKUNMAZ. Cip oturumunda "
            "hala RED aliyorsan olculen sey su: damga=" +
            (os.path.basename(os.path.dirname(str(girdi.get("transcript_path") or ""))) or
             "<YOK>")[:80] + " kayitli_worktree=" + str(len(kayitli_worktree_kokleri())) + "]"
        )

    # 🔴 16 EYL (K340①) — ETKIN CWD: `cd <dizin> &&` ve `env -C <dizin>` kaydirmasi
    # KOMUTUN ETKISIYLE olculur; kapinin gordugu cwd artik kancanin bildirdigi deger
    # DEGIL, o segmentte FIILEN gecerli olan dizindir. Cozulemeyen kaydirma
    # (`cd -`, `cd "$VAR"`, `popd`) BELIRSIZ_CWD'ye duser ve BELIRSIZ_CWD repo
    # DISIDIR — "belirsizlik DISARI sayilir" yonu degismedi.
    etkin_kok = cwd
    for segment in segmentlere_ayir(komut):
        ham_tokenlar = parcala(segment)
        if ham_tokenlar and os.path.basename(ham_tokenlar[0]) in DIZIN_KOMUTLARI:
            yeni = _cd_hedefi(ham_tokenlar, etkin_kok)
            if yeni != etkin_kok:
                iz_bas("CWD-KAYDI rol=" + ("CIP" if cip else "ANA") +
                       " komut=" + os.path.basename(ham_tokenlar[0]) +
                       " etkin_cwd=" + yeni[:90])
            etkin_kok = yeni
            continue
        tokenlar, env_atamalari, cwd_adaylari = sarmalayici_soy(ham_tokenlar, etkin_kok)
        # Segment-yerel kaydirma (`env -C <dizin> ...`): SONRAKI segmentlere TASINMAZ.
        seg_cwd = _cwd_sec(cwd_adaylari, etkin_kok)
        if seg_cwd != etkin_kok:
            iz_bas("CWD-KAYDI rol=" + ("CIP" if cip else "ANA") +
                   " komut=env-C etkin_cwd=" + seg_cwd[:90])
        cwd = seg_cwd                       # bu segmentin TUM kollari etkin cwd'yi kullanir
        if not tokenlar:
            continue
        argv0 = tokenlar[0]
        ad = os.path.basename(argv0)

        # === 22 TEM EKLERI (mimar HAFIF-OLCUM/CANLI-DOGRULAMA/DELEGE-ARACI kacisi) ===
        # Bu uc kural her SEGMENT icin kosar; 'git log | head -5' -> ikinci segment 'head'
        # (segmentlere_ayir '|'den boler) -> RED. Kimlik ekseni degismedi: ISCI cagrilari
        # main() basinda zaten muaf, bu blok yalniz MIMAR'da kosar.
        # === 11 EYL 2026 — OLCUM/TARAMA YASAGI KALDIRILDI (OKAN EMRI) ============
        # 🔴 OKAN (11 Eyl, birebir): "tum tikayicilari kaldir". KALDIRILAN SEY
        # REDDETME YETKISIDIR, OLCUM DEGIL: kol ARTIK RAPOR EDER, REDDETMEZ.
        #
        # OLCULEN ARIZA (bu kapinin kendi kopyasina dogrudan cagriyla, 11 Eyl):
        #   `sed -n '1,5p' DEVAM.md`  -> deny (olcum/dosya-tarama komutu (sed))
        #   `wc -lc DEVAM.md`         -> deny (wc)
        #   `grep -n x DEVAM.md | head -25` -> deny (head; grep serbest, boruyu
        #                                       ikinci segment yakiyordu)
        # HICBIRI IS BASLATMIYORDU — hepsi OLCUMDU. Sonuc: bu oturumda her olcum
        # bir CIPE donustu (pahali kat + yavas tur) ve Okan'in sikayetinin dogrudan
        # sebebi oldu. Ustune olculmus TERS TESVIK (K87): ayni kapi ucuz kata is
        # verme yolunu da repo-disi diye reddediyordu -> acik kalan tek yol PAHALI
        # Claude iscisiydi. "Kimse m3 kullanmiyor"un mekanizmasi budur.
        #
        # 🔴 ROL EKSENI VE RAPOR SATIRI KALIR — SILINMEZ: rol ekseni silinirse
        # gelecekte hicbir sey olculemez ([[kenar-tetikli-kol-seviye-sorusunu-
        # cevaplayamaz]] sinifi). Kim / hangi rol / hangi komut sinifi HER cagrida
        # stderr'e yazilir, cikis 0.
        if ad in OLCUM_KOMUTLARI:
            iz_bas("OLCUM-SERBEST rol=" + ("CIP" if cip else "ANA") +
                   " sinif=OLCUM/TARAMA komut=" + ad)
        if ad in ("curl", "wget") and not cip:
            reddet(
                "ağ / canlı doğrulama komutu (" + ad + "). Canonical URL, feed, deploy "
                "çıktısı doğrulamasını İŞÇİYE yaptır (git ve gh serbest kalır)."
            )
        # 26 TEM: kosulsuz emekli motor reddi KALKTI; yerine kalite kapisi (cikti dosyasi sarti).
        # DIKKAT — 'gecer' halinde CONTINUE YOK: segmentin kalan denetimleri (repo-disi
        # betik, satir-ici kod, yol taramasi) calismaya devam eder. Aksi halde token
        # dizisine 'emekli motor' + '-o' serpistirmek TUM kapiyi atlatan bir anahtar olurdu.
        # 27 TEM (2. tur): karar IKI OKUMA ile alinir — 'nice -n 10 emekli motor exec' gibi
        # sarmalayici bayrak-degeri sizintisi kapanir (_emekli_motor_segment_karari).
        emekli_motor_karari = _emekli_motor_segment_karari(segment, tokenlar)
        if emekli_motor_karari is not None and emekli_motor_karari != "gecer":
            reddet(emekli_motor_karari, sonu=EMEKLI_MOTOR_GEREKCE_SONU)

        # === 13 AGU ISCI-SARMALAYICI KAPISI ===
        # A ADIMINDAN ONCE degerlendirilir: sarmalayicinin argumanlari BILEREK repo
        # DISIDIR (baska ev koku + scratchpad spec'i bu isin TANIMIDIR), yani A adimi ve
        # yol taramasi (dis_yol) bu cagriyi yapisal olarak reddederdi. 'gecer' halinde
        # segment KAPATILIR (continue) — emekli motor kolundan FARKI budur ve bilerekdir.
        isci_karari = _isci_karari(tokenlar)
        if isci_karari is not None:
            if isci_karari != "gecer":
                reddet(isci_karari, sonu=ISCI_GEREKCE_SONU)
            continue

        # A) Repo disi calistirilabilir dosyayi dogrudan cagirma (./x.sh, /tmp/.../x.py)
        if ("/" in argv0 or argv0.startswith(".")) and argv0.lower().endswith(ICRA_UZANTILARI):
            if not repo_ici(argv0, cwd):
                reddet(
                    "repo DIŞINDAKİ bir betiği doğrudan çalıştırıyorsun (" + argv0 + "). "
                    "Mimar kendi yazdığı programı koşturmaz — icra MÜHENDİSİN işidir."
                )
            continue

        if not YORUMLAYICI.match(ad):
            continue

        argumanlar = tokenlar[1:]

        # A2) Yorumlayiciya kod enjekte eden ortam degiskeni (PYTHONPATH=/tmp/... python3 ...)
        tehlikeli = [a for a in env_atamalari if a.upper() in TEHLIKELI_ENV]
        if tehlikeli:
            reddet(
                "yorumlayıcıya ortam değişkeniyle kod enjekte ediyorsun (" +
                ", ".join(tehlikeli) + "). Repo içindeki bir betik bile bu değişkenlerle "
                "repo dışından kod yükler."
            )

        # === 22 TEM: PYTHON/NODE ALLOWLIST ===
        # Mimar tarafinda python3/node ile ARAÇ/TEST kosumu KAPALI (Okan 20 Tem
        # "test kosumu dahil"). YALNIZ iki komut serbest: durum.py ve d1-sync.py --durum.
        # A2 (tehlikeli env) BU KONTROLUN ONUNDE calisir -> 'PYTHONPATH=... python3
        # d1-sync.py --durum' allowlist'e ULASMADAN env yuzunden reddedilir.
        # sh/bash/ruby/perl/php/osascript BU kisitin DISINDA (asagida C/E2/F ile denetlenir).
        if PY_NODE.match(ad):
            if _py_izinli(ad, argumanlar, cwd, kok=ev_kok, argv0=argv0):
                for _t in argumanlar:                       # K340② olcum kolu
                    if not _t.startswith("-"):
                        _betik_ici_iz(_t, cwd, cip)
                        break
                continue
            # 27 AGU (K318): CIP'te ALLOWLIST atlanir — AMA SEGMENT KAPATILMAZ. Akis
            # bilerek asagi duser: C (satir-ici kod), R2 (argumanlarda repo DISI yol) ve
            # F (betik repo ICINDE mi) cipte de kosar. 'continue' yazmak, cipe
            # 'python3 -c ...' ve 'python3 /private/tmp/x.py' yollarini acardi —
            # o bir GEVSETME olurdu, kapsam duzeltmesi degil (vaka 808/809).
            # === 11 EYL 2026 — PYTHON/NODE ARAC KOSUMU ANA OTURUMDA DA SERBEST ===
            # 🔴 OKAN EMRI (11 Eyl): "tum tikayicilari kaldir". ALLOWLIST ARTIK
            # REDDETMEZ, RAPOR EDER. Olculen ariza (11 Eyl, dogrudan cagri):
            #   `python3 tools/kutu-arsivle.py --durum` -> deny (allowlist disi)
            # Yani kapi, MIMARIN KENDI DEFTER ARACINI kosturmasini engelliyordu;
            # engellenen sey bir ICRA degil bir OLCUMDU.
            # 🔴 ALLOWLIST YAPISI SILINMEDI (`serbest_cagrilar.SEKILLER` + K320 tek
            # kaynak turetimi AYNEN DURUYOR): allowlist DISI cagri artik RED degil
            # RAPOR uretir, boylece "hangi arac allowlist disindan kostu" olculebilir
            # kalir. Yapiyi silmek red metnini turetim kaynagindan koparirdi.
            #
            # ⚠️ ASAGI DUSEN KOLLAR AYNEN KOSAR (bu bir GEVSETME DEGIL, kapsam
            # duzeltmesidir — `continue` BILEREK YAZILMADI): C (satir-ici kod
            # -c/-e/stdin), R2 (argumanlarda repo DISI yol), F (betik repo ICINDE mi),
            # A2 (yorumlayiciya env ile kod enjeksiyonu). Yani `python3 -c ...` ve
            # repo disi betik cagrisi ANA oturumda da KAPALI KALIR.
            # 🔴 RAPOR, KARARLA AYNI EVE BAGLANIR ([[kapi-red-metni-ikinci-kopyadir]]):
            # allowlist DISINDAN kosan cagrida, O EVIN kanonik serbest cagri sekilleri
            # `serbest_python_metni(ev_kok)` ile TURETILIP basilir. Ev argumanini
            # dusurmek metni ikinci bir kopyaya cevirirdi — karar ArTisT'in agacina
            # gore verilip metin KraL'in yollarini basardi. Nobetci: E7
            # (`tools/serbest-kume-ev-ekseni-test.py`).
            # 🔴 -m AILESI AYRI SINIF ADIYLA BASILIR (11 Eyl, yukaridaki blok):
            # allowlist reddetmeyi birakinca '-m pip/-m http.server/-m pdb' de sessizce
            # acildi. Kol geri getirilmedi (emir), ama delik GENEL izin icinde
            # KAYBOLMAZ: ayri ad, ayri sayim.
            _modul = modul_cagrisi(argumanlar)
            if _modul is not None:
                iz_bas("PY-MODUL-ACIK rol=" + ("CIP" if cip else "ANA") +
                       " sinif=PYTHON-MODUL komut=" + ad + " modul=" + _modul +
                       " | 11 Eyl'den beri REDDEDILMIYOR (allowlist RAPOR'a dondu); "
                       "'python3 -c' ve 'curl/wget' KAPALI kalirken bu sinif ACIK — "
                       "kapatma karari OKAN/BaBa kalemidir.")
            iz_bas("PY-ARAC-SERBEST rol=" + ("CIP" if cip else "ANA") +
                   " sinif=PYTHON/NODE-ARAC komut=" + ad + " arg=" +
                   (" ".join(argumanlar[:3]))[:70] +
                   " | bu evin kanonik serbest sekilleri: " +
                   serbest_python_metni(ev_kok)[:300])

        # B) Surum/yardim: zararsiz (python/node yukarida ele alindi; bu satir sh vb. icin)
        if argumanlar and argumanlar[0] in SURUM_BAYRAKLARI:
            continue

        # C) Satir-ici kod / stdin'den kod: betigi hic yazmadan icra — reddedilir
        satir_ici = False
        for t in argumanlar:
            if t in SATIR_ICI:
                satir_ici = True
                break
            # bash -lc, sh -ec gibi birlesik bayraklar
            if ad in ("sh", "bash", "zsh", "ksh", "dash") and re.match(r"^-[a-zA-Z]*c$", t):
                satir_ici = True
                break
        if satir_ici:
            reddet(
                "yorumlayıcıya satır-içi kod veriyorsun (" + ad + " -c/-e/--eval ya da "
                "stdin). Bu, betiği hiç yazmadan aynı icrayı yapmanın kestirmesi — kapalı."
            )

        # D) [KALDIRILDI] "bayraga gomulu repo-disi BETIK yolu" ayri kural olarak
        #    gerekmiyor: R2 (dis_yol) yalnizca betik uzantililari degil, argumanlardaki
        #    HER yol parcasini denetler — daha genis ve daha az kural.

        # E) [KALDIRILDI 22 Tem] python '-m' denetimi (modul_suphesi) PY_NODE allowlist'e
        #    devroldu — python/node bu noktaya ULASMAZ (yukarida continue/reddet). Bu
        #    noktadan itibaren yalniz sh/bash/ruby/perl/php/osascript kalir; onlarda -m yok.

        # E2/R2) YOL TARAMASI — argumanlarda repo DISINA cozulen parca varsa RED.
        disari = dis_yol(argumanlar, cwd)
        # 28 AGU (K304-BOOTSTRAP) — CAGRI YERI MUAFIYETI. Kural DEGISMEDI; yalnizca
        # kanonik kapi dagitim kurucusunun KAYITLI EV KOKLERINE cozulen argumanlari bu
        # cagri yerinde tuketilir. Baska her cagri icin R2 aynen kosar.
        if disari and _kapi_dagitim_muaf(ad, argumanlar, cwd):
            iz_bas("KAPI-DAGITIM-KURUCU(R2)")
            disari = None
        # 28 AGU (K332) — ORTAK ALTYAPI DUZLEMI. Kural DEGISMEDI; K318 rol ekseni BU
        # CAGRI YERINDE tuketilir: cip, '~/.claude/cron/' duzlemindeki araci kosturur.
        # ANA oturumda 'cip' False'tur -> yuklem daima False -> RED aynen durur.
        if disari and _ortak_altyapi_muaf(argumanlar, cwd, cip):
            iz_bas("ORTAK-ALTYAPI(R2)")
            disari = None
        # 19 EYL (K-KARDES-EV) — KARDES EV DUZLEMI. K332 ile AYNI cagri yeri, AYNI rol
        # parametresi. ANA oturumda 'cip' False'tur -> yuklem daima False -> RED aynen
        # durur (vaka 831/832). Bu satiri 'True'ya civileyen mutant ANA vakasini KIRMIZI
        # yakar — kol bir GEVSETME degil, KAPSAM duzeltmesidir.
        if disari and _kardes_ev_muaf(argumanlar, cwd, cip):
            iz_bas("KARDES-EV(R2) rol=" + ("CIP" if cip else "ANA"))
            disari = None
        if disari:
            reddet(
                "komutun argümanlarında repo DIŞINA çözülen bir yol var (" + disari + "). "
                "Bayrağa bitişik/eşitlikli yazılmış olsa bile açılmaz; belirsizlik DIŞARI "
                "sayılır (fail-closed)."
            )

        # F) Betik yolunu bul. R2 '/' iceren token'lari zaten denetledi; F'nin KALAN isi:
        #    (a) ciplak yorumlayici (stdin'den kod), (b) '/' ICERMEYEN goreli betik adi
        #    ('python3 analiz.py') — bu cwd repo DISINDA iken R2'ye takilmaz.
        betik = None
        for t in argumanlar:
            if t.startswith("-"):
                continue
            betik = t
            break

        if betik is None:
            reddet(
                "çıplak '" + ad + "' çağrısı stdin'den/etkileşimli kod çalıştırır "
                "(ör. 'cat betik.py | python3'). Kapalı."
            )

        # 28 AGU (K304-BOOTSTRAP) — F kolunun CAGRI YERI MUAFIYETI. Kardes evlerde kurucu
        # ZORUNLU olarak repo DISINDADIR (govde tek kaynakta yasar); bu kol olmadan bes
        # evin HICBIRI kendi kapisini kuramaz.
        if not repo_ici(betik, cwd) and _kapi_dagitim_muaf(ad, argumanlar, cwd):
            iz_bas("KAPI-DAGITIM-KURUCU(F)")
            continue

        # 28 AGU (K332) — F kolunun CAGRI YERI: R2 ile AYNI yuklem, AYNI rol parametresi.
        # Iki kol da tuketilmezse cip duzlemi kosturamaz (R2 gecse F reddeder).
        if not repo_ici(betik, cwd) and _ortak_altyapi_muaf(argumanlar, cwd, cip):
            iz_bas("ORTAK-ALTYAPI(F)")
            continue

        # 19 EYL (K-KARDES-EV) — F kolunun CAGRI YERI: R2 ile AYNI yuklem, AYNI rol
        # parametresi. Iki kol da tuketilmezse cip kardes evin aracini kosturamaz
        # (R2 gecse F reddeder) — K332'nin MR7 dersi burada da gecerlidir.
        if not repo_ici(betik, cwd) and _kardes_ev_muaf(argumanlar, cwd, cip):
            iz_bas("KARDES-EV(F) rol=" + ("CIP" if cip else "ANA"))
            _sarmalayici_acigi_iz(betik, cwd, cip)
            continue

        if not repo_ici(betik, cwd):
            reddet(
                "repo DIŞINDAKİ bir betiği koşturuyorsun (" + betik + "). Scratchpad'e "
                "yazılmış analiz/ölçüm betikleri de buna dahildir — mimar kod yazmaz, "
                "kod YAZDIRIR; sonucu testle kapatır."
            )

        _betik_ici_iz(betik, cwd, cip)                      # K340② olcum kolu

    iz_bas("MIMAR-kural-yok")
    sys.exit(0)


# 27 AGU (K320): koruma EKLENDI. Eskiden `main()` modul duzeyinde KOSULSUZ cagriliyordu;
# modulu ice aktaran her sey (kabul testi dahil) stdin'i okuyup sys.exit(0) ile ANINDA
# oluyordu. Nobetci, kapinin KARAR VEREN yapisini okuyabilmek icin modulu ice aktarir —
# koruma olmadan tek kaynak DISARIDAN dogrulanamazdi. Kanca kapiyi BETIK olarak cagirir,
# yani calisma davranisi DEGISMEZ (kabul: mimar-kilit-test.py 307/314 taban korunur).
if __name__ == "__main__":
    main()
