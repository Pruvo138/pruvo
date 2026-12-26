#!/usr/bin/env python3
"""BAGLAM KOTASI KAPISI — PreToolUse (BaBa emri, 4 Eyl 2026).

NEDEN VAR — OLCULDU, TAHMIN DEGIL (BaBa filo olcumu, her evin son transkripti):
  zirve/tur — KraL 316K/257 · MaCiT 370K/310 · TeKiN 477K/284 · ArTisT 174K/70 ·
  HocA 346K/170 · FaR 446K/442. **Bes evin dordu 250K esiginin USTUNDE calisti.**
  Acilis baglami her evde 84-89K (makine geneli taban; harness + arac semalari).
  Her tur TUM baglami yeniden faturalar -> uzun oturum katlanarak pahalilasir ve
  mimar "bir sey daha bakayim" diyerek kapanisi ERTELER.

NE YAPAR (TEK EKSEN: baglam jetonu; tur sayisi HUKUM VERMEZ, yalniz basilir):
  UYARI  (>=600K): kol DURUYOR ama ERISILMEZ — Okan 6 Eyl "ayri esik
         istemiyorum" dedi, esik RED ile AYNI noktaya cekildi; ayrintisi ESIKLER blogunda.
  RED    (>=600K): YALNIZ KAPANIS-SINIFI arac gecer; gerisi RED
         "ONCE kapanis + /clear". Kapanis sinifi = defteri/kutuyu yazmak, commit/push
         etmek, okuma/olcme (grep/ls/git status) ve oz-devir (ToolSearch ·
         send_message · kendi oturumuna clear_session; Okan onayi 7 Eki) — yani oturumu KAPATMAYA yarayan
         her sey. Boylece kapi, kapanmasini istedigi seyi ENGELLEMEZ
         ([[koruma-kurali-korudugunu-durdurur]]).
  MEKANIK (kod/test dosyasina >=15 Write): RED "mekanik is m3'e" — hacim isi ucuz kata.

🔴 FAIL-OPEN, SESSIZ DEGIL: transkript okunamazsa/bicim degisirse kapi ISI DURDURMAZ
  (yanlis pozitif tum filoyu kilitler) ama `OLCULEMEDI` satirini stderr'e basar —
  [[olculemedi-bypass-degil-menzil-daraltmasi]]. Bypass DEGIL, menzil daraltmasidir.

🔴 OLCUM EKSENI TEK: baglam boyu = SON asistan mesajinin `usage` toplamidir
  (input + cache_read + cache_creation). "Toplam uretilen jeton" DEGIL — faturalanan
  sey her turda yeniden gonderilen BAGLAMDIR. Tur sayisi 26 Ara 2026 Okan emriyle
  sinir olmaktan CIKTI: olculur, RED metninde bilgi olarak basilir, karara girmez.
"""
import json
import os
import re
import sys

# ── ESIKLER — TEK ESIK (OKAN EMRI, 6 Eyl 2026) ────────────────────────────────────
# 🔴 Emir 1 (birebir): "baglam kapisi tur 500, 450K olarak yeniden duzenle".
# 🔴 Emir 2 (ayni gun, DUZELTME — birebir): "uyariyi da 500'e cek, ayri esik
#    istemiyorum". Bu emir, ilk turda kapinin tasarim mesafesinden TURETILEN
#    UYARI=450/300K sayilarini IPTAL eder. Sabitler artik AYNI noktadadir.
#
# 🔴 SONUC — UYARI KOLU ERISILMEZ, VE BU BILEREK BOYLE (olculdu, sessiz degil):
#    asagidaki main() akisinda RED dali (L~171) ONCE yakalar ve HER iki yolda da
#    `sys.exit(0)` eder. Uyari daline ancak `baglam < RED_JETON`
#    ile gelinir; UYARI == RED oldugu icin `baglam >= UYARI_JETON`
#    o kumede TANIMI GEREGI False'tur -> uyari satiri HICBIR girdide basilmaz.
#    Kol SILINMEDI cunku emir "uyariyi 500'e cek" dedi, "uyariyi kaldir" DEMEDI:
#    sabitler ayrilir ayrilmaz kol yeniden CALISIR. Bu, `baglam-kotasi-test.py`
#    [4] vakasinda OLCULUR (hicbir fikstur uyari basmaz) ve M6 mutanti
#    sabitleri ayirinca uyari GERI GELIR — yani kol olu degil, ERISILMEZ.
# 🔴 Emir 3 (21 Eyl 2026, birebir): "RED_TUR 700 · RED_JETON 500K — bunu tum evlere
#    yap, sadece FaR icin yapmissin." FaR 19 Eyl'de kendi kopyasina almisti
#    (faralya/tools/baglam-kotasi-kancasi.py, commit 7952439); PRUVO kapisi o gun
#    500/450K'da kalmisti. TEK ESIK duzeni (Emir 2) AYNEN korunur: UYARI == RED.
#    Bu dosyayi 9 evin settings.json'u cagirir -> tek degisiklik dokuzunu birden kapatir.
# 🔴 Emir 4 (26 Ara 2026, birebir): "tur sinirini kapindan ve CLAUDE.md'den kaldir
#    jeton sinirini 600yap". Tur ekseni SILINDI; tek sinir 600K jeton.
#    TEK ESIK duzeni (Emir 2) korunur: UYARI == RED.
UYARI_JETON = 600_000
RED_JETON = 600_000
# SINIR DEGIL, HICBIR KOSUL OKUMAZ: bu dosyayi modul olarak yukleyen ev sarmalayicilari
# iki ADIN varligini sart kosar; ad silinirse o evlerin kapisi sessizce devre disi kalir.
RED_TUR = UYARI_TUR = None
MEKANIK_WRITE = 15          # kod/test dosyasina Write sayisi

# Kod/test sayilan uzantilar (mekanik kol). Defter/kutu/markdown BURADA DEGIL:
# onlar kapanis yuzeyidir, mekanik hacim isi degildir.
KOD_UZANTILARI = (".py", ".js", ".mjs", ".ts", ".tsx", ".sql", ".sh", ".json")

# ── KAPANIS SINIFI — RED esiginde GECEN tek kume ──────────────────────────────────
# Defter/kutu dosya adlari (Write/Edit hedefi bunlardan biriyse kapanis sayilir).
KAPANIS_DOSYA_DESENI = re.compile(
    r"(DEVAM\.md|DEVAM-ARSIV\.md|mimar-posta-kutusu(-arsiv)?\.md|MEMORY\.md|"
    r"/memory/[^/]+\.md)$")

# Kapanis-sinifi Bash komutlari: commit/push + SALT OKUMA olcum komutlari.
KAPANIS_BASH = (
    re.compile(r"\bgit\b[^|;&]*\b(commit|push|status|log|diff|show|rev-parse|"
               r"ls-files|fetch)\b"),
    re.compile(r"^\s*(grep|rg|ls|cat|head|tail|wc|find|du|df|jq|sed -n|pgrep|ps)\b"),
    re.compile(r"\bkutu-arsivle\.py|defter-rotasyon\.py"),
)

# Oz-devir araclari (OKAN ONAYI 7 Eki 2026, "Evet, ekle"). Olculdu (BaBa 07:5x): TeKiN
# 507K'da kendini temizleyemedi — `clear_session` ToolSearch ile YUKLENEMEDI,
# `send_message` REDDEDILDI, Okan tek tikla /clear yazdi. Devir iletisi + self-clear
# kapanisin PARCASIDIR. KAPSAM: `send_message` TUM oturumlara gider (devir iletisi
# baska evin oturumuna yazilir; daraltilacak hedef yok).
# CronDelete/CronList (7 Eki BaBa): RED'de CronDelete yapilamayinca cron tiki self-clear'i dusurdu -> zombi dongu; CronCreate RED kalir.
# SendMessage (10 Eki BaBa 13:5x): harness'ın yeni oturumlar-arası ileti aracı; send_message ile AYNI iş (devir iletisi), yeni ad.
KAPANIS_DEVIR_ARACLARI = (
    "ToolSearch",
    "mcp__ccd_session_mgmt__send_message",
    "SendMessage",
    "CronDelete",
    "CronList",
)
# `clear_session` semasi: `session_id` = "self" ya da bu oturumun baslattigi bosta bir
# oturumun sessionId'si. Kapanis yalniz KENDI oturumunu temizler -> hedef "self"/bos
# ise gecer; baska oturumu hedefleyen cagri RED kalir (daraltma).
KAPANIS_TEMIZLE_ARACI = "mcp__ccd_session_mgmt__clear_session"
KAPANIS_TEMIZLE_HEDEF = ("self", "")


def _sayi(x):
    try:
        return int(x or 0)
    except (TypeError, ValueError):
        return 0


def transkript_olc(yol):
    """(tur, baglam_jetonu, kod_write, hata) — transkriptten OLC.

    tur           = asistan mesaji sayisi (bir tur = bir asistan yaniti).
    baglam_jetonu = SON asistan mesajinin usage toplami (input+cache_read+cache_creation).
    kod_write     = kod/test dosyasina yapilan Write cagrisi sayisi.
    hata          = None ise olculdu; DOLU ise OLCULEMEDI (fail-open).
    """
    if not yol or not os.path.isfile(yol):
        return 0, 0, 0, "transcript_path yok ya da okunamiyor: %r" % (yol,)
    tur = 0
    baglam = 0
    kod_write = 0
    try:
        with open(yol, encoding="utf-8", errors="replace") as f:
            for satir in f:
                satir = satir.strip()
                if not satir:
                    continue
                try:
                    kayit = json.loads(satir)
                except ValueError:
                    continue
                if kayit.get("type") != "assistant":
                    continue
                tur += 1
                mesaj = kayit.get("message") or {}
                kullanim = mesaj.get("usage") or {}
                if kullanim:
                    baglam = (_sayi(kullanim.get("input_tokens"))
                              + _sayi(kullanim.get("cache_read_input_tokens"))
                              + _sayi(kullanim.get("cache_creation_input_tokens")))
                for blok in (mesaj.get("content") or []):
                    if not isinstance(blok, dict) or blok.get("type") != "tool_use":
                        continue
                    if blok.get("name") != "Write":
                        continue
                    hedef = ((blok.get("input") or {}).get("file_path") or "")
                    if hedef.endswith(KOD_UZANTILARI) and "/scratchpad/" not in hedef:
                        kod_write += 1
    except OSError as e:
        return 0, 0, 0, "transkript okunamadi: %s" % e
    if tur == 0:
        return 0, 0, 0, "transkriptte asistan mesaji YOK (bicim degismis olabilir)"
    return tur, baglam, kod_write, None


def kapanis_sinifi_mi(arac, girdi):
    """Bu arac cagrisi oturumu KAPATMAYA yarayan sinifta mi?"""
    if arac in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        hedef = (girdi.get("file_path") or girdi.get("notebook_path") or "")
        return bool(KAPANIS_DOSYA_DESENI.search(hedef))
    if arac == "Bash":
        komut = girdi.get("command") or ""
        return any(rx.search(komut) for rx in KAPANIS_BASH)
    if arac == KAPANIS_TEMIZLE_ARACI:
        hedef = str(girdi.get("session_id") or "").strip()
        return hedef in KAPANIS_TEMIZLE_HEDEF
    if arac in KAPANIS_DEVIR_ARACLARI:
        return True
    # Okuma/arama araclari daima serbest — olcmek kapanisin parcasidir.
    return arac in ("Read", "Grep", "Glob", "TodoWrite", "AskUserQuestion")


def deny(sebep):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": sebep,
    }}))
    sys.exit(0)


def main():
    try:
        veri = json.load(sys.stdin)
    except Exception:                                              # noqa: BLE001
        sys.exit(0)                       # kanca bozulursa isi DURDURMA

    arac = veri.get("tool_name", "")
    girdi = veri.get("tool_input", {}) or {}
    tur, baglam, kod_write, hata = transkript_olc(veri.get("transcript_path"))

    if hata:
        print("BAGLAM KOTASI: OLCULEMEDI — %s (kapi GECIRDI; bypass DEGIL, menzil "
              "daraltmasi)" % hata, file=sys.stderr)
        sys.exit(0)

    # ── MEKANIK KOL: hacim isi ucuz kata ─────────────────────────────────────────
    if kod_write >= MEKANIK_WRITE and arac == "Write":
        hedef = girdi.get("file_path") or ""
        if hedef.endswith(KOD_UZANTILARI) and "/scratchpad/" not in hedef:
            deny("BAGLAM KOTASI — MEKANIK IS: bu oturumda kod/test dosyasina %d `Write` "
                 "yapildi (tavan %d). Hacim isi mimar elinde DEGIL ucuz katta kosar: "
                 "spec yaz, `~/.claude/cron/isci.sh minimax-m3 <ev> <spec.md> tamir` ile "
                 "devret. (tur=%d · baglam=%dK)"
                 % (kod_write, MEKANIK_WRITE, tur, baglam // 1000))

    # ── RED KOLU: yalniz kapanis sinifi gecer ────────────────────────────────────
    if baglam >= RED_JETON:
        if not kapanis_sinifi_mi(arac, girdi):
            deny("BAGLAM KOTASI — RED: oturum baglam=%dK "
                 "(tavan %dK) · tur=%d (yalniz bilgi). Her tur TUM baglami yeniden faturaliyor. ONCE KAPANIS "
                 "SONRA /clear: sayili kapanisi deftere+kutuya yaz, commit+push et, "
                 "oturumu kapat. Bu esikte YALNIZ kapanis-sinifi arac gecer "
                 "(oz-devir: ToolSearch · send_message · clear_session self) "
                 "(defter/kutu Write · git commit/push · okuma-olcme)."
                 % (baglam // 1000, RED_JETON // 1000, tur))
        sys.exit(0)

    # ── UYARI KOLU: ERISILMEZ (UYARI == RED, Okan 6 Eyl "ayri esik istemiyorum").
    # Buraya ancak `baglam < RED_JETON` ile gelinir; esikler esit
    # oldugu icin asagidaki kosul o kumede TANIMI GEREGI False. Kol SILINMEDI:
    # sabitler ayrilir ayrilmaz calisir (M6 mutanti bunu OLCER).
    if baglam >= UYARI_JETON:
        print("BAGLAM KOTASI — UYARI: baglam=%dK "
              "(uyari %dK, red %dK) · tur=%d (yalniz bilgi). Kapanisi PLANLA: kalan isi bitir, deftere+kutuya "
              "sayiyla yaz, /clear."
              % (baglam // 1000,
                 UYARI_JETON // 1000, RED_JETON // 1000, tur), file=sys.stderr)

    sys.exit(0)


if __name__ == "__main__":
    main()
