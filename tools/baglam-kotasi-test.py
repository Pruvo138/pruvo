#!/usr/bin/env python3
"""`baglam-kotasi-kapisi.py` kabul testi.

ESIKLER — OKAN EMRI (6 Eyl 2026, iki emir): ① "baglam kapisi tur 500, 450K olarak
yeniden duzenle" ② DUZELTME: "uyariyi da 500'e cek, ayri esik istemiyorum".
③ (21 Eyl 2026, birebir): "RED_TUR 700 · RED_JETON 500K — bunu tum evlere yap,
sadece FaR icin yapmissin."
④ (26 Ara 2026, birebir): "tur sinirini kapindan ve CLAUDE.md'den kaldir jeton sinirini
600yap". Yani TEK EKSEN, TEK ESIK: UYARI == RED == 600K jeton; tur sayisi HUKUM VERMEZ,
AYRI BIR UYARI BANDI YOKTUR.
Sonucu [4] vakasi olcer: hicbir girdide uyari satiri basilmaz (uyari kolu ERISILMEZ,
olu DEGIL — M6 sabitleri ayirinca uyari GERI GELIYOR, kol calisiyor demektir).
Bu dosya sayilari KAPIDAN IMPORT ETMEZ, ELDE CIVILER — import etseydi sabitin
degismesi testi de birlikte kaydirir ve mutant olmezdi.

ISKELE YOK: kapi GERCEK alt surec olarak kosturulur, stdin'e gercek PreToolUse yuku
verilir, cikti gercek hook protokoluyle okunur. Transkript SENTETIKTIR (gecici dizinde)
— gercek oturum transkriptine DOKUNULMAZ.
Mutant DISKE degil GECICI kopyaya yazilir; her mutant BENZERSIZ ada + `-B`
(`PYTHONDONTWRITEBYTECODE`) ile kosar (ayni ada yazilan mutantlar CPython bytecode
onbelleginden BIRINCININ kodunu kosturup sahte "KACTI" uretiyordu). Sonunda kaynak
sha'si ONCE==SONRA olculur; gercek ev yoluna silme YAPILMAZ.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid

BURASI = os.path.dirname(os.path.abspath(__file__))
KAPI = os.path.join(BURASI, "baglam-kotasi-kapisi.py")

# ── CIVILENEN ESIKLER (kapidan TURETILMEZ) — TEK ESIK ─────────────────────────────
RED_JETON = 600_000
UYARI_JETON = 600_000                      # Okan: "ayri esik istemiyorum"

gecti, kaldi = [], []


def iddia(ad, kosul, tani=""):
    (gecti if kosul else kaldi).append(ad)
    print("  %s %s%s" % ("✅" if kosul else "❌", ad,
                         ("  — " + str(tani)[:220]) if not kosul else ""))


def transkript_yaz(kok, tur, baglam, kod_write=0, ad="transkript.jsonl"):
    """Sentetik .jsonl: `tur` asistan mesaji; SON mesajin usage'i `baglam`."""
    if not os.path.isdir(kok):
        os.makedirs(kok, exist_ok=True)
    yol = os.path.join(kok, ad)
    with io.open(yol, "w", encoding="utf-8") as f:
        for i in range(tur):
            icerik = []
            if i < kod_write:
                icerik.append({"type": "tool_use", "name": "Write",
                               "input": {"file_path": "/Users/okan/dev/pruvo/tools/x%d.py" % i}})
            son = (i == tur - 1)
            kayit = {"type": "assistant", "message": {
                "content": icerik,
                "usage": {"input_tokens": 10,
                          "cache_read_input_tokens": (baglam - 10) if son else 0,
                          "cache_creation_input_tokens": 0}}}
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    return yol


def kos(arac, girdi, transkript, betik=None):
    """(karar, metin) — karar allow/deny; metin RED gerekcesi ya da stderr."""
    yuk = json.dumps({"tool_name": arac, "tool_input": girdi,
                      "transcript_path": transkript})
    cevre = dict(os.environ)
    cevre["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, "-B", betik or KAPI], input=yuk,
                       capture_output=True, text=True, timeout=60, env=cevre)
    ham = (p.stdout or "").strip()
    if not ham:
        return "allow", (p.stderr or "").strip()
    try:
        veri = json.loads(ham)
    except ValueError:
        return "allow", ham
    ozel = veri.get("hookSpecificOutput") or {}
    return ozel.get("permissionDecision", "allow"), ozel.get("permissionDecisionReason", "")


KOD_WRITE = {"file_path": "/Users/okan/dev/pruvo/tools/yeni-arac.py", "content": "x"}
DEFTER_WRITE = {"file_path": "/Users/okan/dev/pruvo/DEVAM.md", "content": "x"}
KUTU_WRITE = {"file_path": "/Users/okan/.claude/projects/-Users-okan-dev-pruvo/"
                           "memory/mimar-posta-kutusu.md", "content": "x"}
COMMIT = {"command": "git -C /Users/okan/dev/pruvo commit -F -"}
OLCUM = {"command": "grep -n 'x' tools/a.py"}
AGIR = {"command": "python3 tools/agir-is.py --tum-katalog"}
# Oz-devir araclari (Okan onayi 7 Eki 2026) — RED esiginde GECMELI
TOOLSEARCH = {"query": "select:mcp__ccd_session_mgmt__clear_session", "max_results": 5}
TEMIZLE_SELF = {"session_id": "self"}
TEMIZLE_BOS = {}
TEMIZLE_BASKA = {"session_id": "0b1c2d3e-aaaa-bbbb-cccc-000000000000"}
ILET = {"session_id": "0b1c2d3e-aaaa-bbbb-cccc-000000000000", "message": "DEVIR yazdim"}
DEFTER_EDIT = {"file_path": "/Users/okan/dev/pruvo/DEVAM.md",
               "old_string": "a", "new_string": "b"}
KOD_WRITE_X = {"file_path": "/Users/okan/dev/pruvo/tools/x.py", "content": "x"}
KOD_EDIT_X = {"file_path": "/Users/okan/dev/pruvo/tools/x.py",
              "old_string": "a", "new_string": "b"}
A_TS = "ToolSearch"
A_TEMIZLE = "mcp__ccd_session_mgmt__clear_session"
A_ILET = "mcp__ccd_session_mgmt__send_message"
# SendMessage (10 Eki BaBa): harness'in yeni oturumlar-arasi ileti araci, send_message ile AYNI is
A_SM = "SendMessage"
# Cron oz-devir (7 Eki BaBa, zombi dongu): CronDelete/CronList GECER, CronCreate RED
CRON_SIL = {"id": "abc12345"}
CRON_LISTE = {}
CRON_KUR = {"cron": "*/30 * * * *", "prompt": "devam"}

# ── FIKSTURLER: her biri BIR esik iddiasini tasir ─────────────────────────────────
F = {}


def fikstur_kur(kok):
    F["alt"] = transkript_yaz(kok, tur=100, baglam=120_000, ad="alt.jsonl")
    # RED sinirinin BIR ALTI
    F["red_jeton_alti"] = transkript_yaz(kok, tur=120, baglam=599_000,
                                         ad="red-jeton-alti.jsonl")
    # TUR EKSENI YOK (Okan 26 Ara): cok turlu ama kucuk baglamli oturum DURDURULMAZ
    F["cok_tur"] = transkript_yaz(kok, tur=2000, baglam=90_000, ad="cok-tur.jsonl")
    # 26 Ara oncesi IKI esigin de ustunde olan oturum artik gecer
    F["eski_red"] = transkript_yaz(kok, tur=900, baglam=500_000, ad="eski-red.jsonl")
    # RED sinirinin TAM USTU
    F["red_jeton"] = transkript_yaz(kok, tur=120, baglam=600_000, ad="red-jeton.jsonl")
    # AYRI UYARI BANDI YOK — eski bandin tam ortasindaki noktalar da SESSIZ olmali
    F["eski_bant_tur"] = transkript_yaz(kok, tur=450, baglam=100_000,
                                        ad="eski-bant-tur.jsonl")
    F["eski_bant_jeton"] = transkript_yaz(kok, tur=100, baglam=300_000,
                                          ad="eski-bant-jeton.jsonl")
    F["bant_ust_sinir"] = transkript_yaz(kok, tur=499, baglam=449_000,
                                         ad="bant-ust-sinir.jsonl")
    # Oz-devir: TeKiN 7 Eki 507K'da kendini temizleyemedi -> sahte 610K transkript
    F["red_610k"] = transkript_yaz(kok, tur=380, baglam=610_000, ad="red-610k.jsonl")
    # Mekanik kol
    F["mekanik"] = transkript_yaz(kok, tur=60, baglam=100_000, kod_write=16,
                                  ad="mekanik.jsonl")
    F["mekanik_alti"] = transkript_yaz(kok, tur=60, baglam=100_000, kod_write=14,
                                       ad="mekanik-alti.jsonl")


def vaka1():
    print("\n[1] ESIK ALTI — kapi GECIRIR (yanlis pozitif nobeti)")
    for ad, arac, girdi in (("kod Write", "Write", KOD_WRITE),
                            ("agir Bash", "Bash", AGIR),
                            ("defter Write", "Write", DEFTER_WRITE)):
        karar, metin = kos(arac, girdi, F["alt"])
        iddia("1-%s -> IZIN (100 tur/120K, esik altinda kapi karismaz)" % ad,
              karar == "allow", "karar=%s" % karar)
    iddia("1d esik altinda UYARI satiri da BASILMAZ",
          "UYARI" not in kos("Write", KOD_WRITE, F["alt"])[1], "stderr doldu")


def vaka2():
    print("\n[2] RED SINIRI — 599K RED DEGIL, 600K RED, TUR SAYISI HIC RED DEGIL")
    karar, _s = kos("Write", KOD_WRITE, F["red_jeton_alti"])
    iddia("2a 599K (RED tavani %dK) + kod Write -> IZIN (RED YOK)" % (RED_JETON // 1000),
          karar == "allow", "karar=%s" % karar)
    karar, _s = kos("Write", KOD_WRITE, F["cok_tur"])
    iddia("2b 2000 tur / 90K + kod Write -> IZIN (tur ekseni KALDIRILDI)",
          karar == "allow", "karar=%s" % karar)

    karar, sebep = kos("Write", KOD_WRITE, F["red_jeton"])
    sebep_600 = sebep
    iddia("2c 600K JETON ekseni + kod Write -> RED", karar == "deny", "karar=%s" % karar)
    iddia("2d red gerekcesi SAYIYI ve careyi soyluyor (600K + /clear), tur TAVANI yazmiyor",
          "tavan 600K" in sebep and sebep.count("tavan") == 1 and "/clear" in sebep and "KAPANIS" in sebep,
          sebep)
    karar, _s = kos("Bash", AGIR, F["red_jeton"])
    iddia("2e 600K + agir Bash -> RED", karar == "deny", "karar=%s" % karar)

    iddia("2f tur sayisi RED metninde yalniz BILGI olarak basilir",
          "tur=120 (yalniz bilgi)" in sebep_600, sebep_600)
    karar, _s = kos("Write", KOD_WRITE, F["eski_red"])
    iddia("2g 900 tur + 500K (eski iki esik) + kod Write -> IZIN", karar == "allow",
          "karar=%s" % karar)
    karar, _s = kos("Bash", AGIR, F["cok_tur"])
    iddia("2h 2000 tur + agir Bash -> IZIN", karar == "allow", "karar=%s" % karar)


def vaka3():
    print("\n[3] KAPANIS MUAFIYETI — RED esiginde koruma korudugunu DURDURMAZ")
    for ad, arac, girdi in (("DEVAM.md Write", "Write", DEFTER_WRITE),
                            ("kutu Write", "Write", KUTU_WRITE),
                            ("git commit", "Bash", COMMIT),
                            ("grep (olcum)", "Bash", OLCUM),
                            ("Read", "Read", {"file_path": "/tmp/x"})):
        for eksen in ("red_jeton", "red_610k"):
            karar, _s = kos(arac, girdi, F[eksen])
            iddia("3-%s @%s -> IZIN (kapanis sinifi)" % (ad, eksen), karar == "allow",
                  "karar=%s" % karar)


def vaka3b():
    print("\n[3b] OZ-DEVIR @610K — Okan onayi 7 Eki: ToolSearch · clear_session(self) · "
          "send_message · DEVAM Edit GECER, kod Write/Edit RED")
    for ad, arac, girdi in (("ToolSearch", A_TS, TOOLSEARCH),
                            ("clear_session self", A_TEMIZLE, TEMIZLE_SELF),
                            ("clear_session bos hedef", A_TEMIZLE, TEMIZLE_BOS),
                            ("send_message", A_ILET, ILET),
                            ("SendMessage", A_SM, ILET),
                            ("DEVAM.md Edit", "Edit", DEFTER_EDIT),
                            ("git commit", "Bash", COMMIT),
                            ("CronDelete", "CronDelete", CRON_SIL),
                            ("CronList", "CronList", CRON_LISTE)):
        karar, s = kos(arac, girdi, F["red_610k"])
        iddia("3b-%s @610K -> IZIN" % ad, karar == "allow", "karar=%s %s" % (karar, s[:80]))
    for ad, arac, girdi in (("tools/x.py Write", "Write", KOD_WRITE_X),
                            ("tools/x.py Edit", "Edit", KOD_EDIT_X),
                            ("clear_session BASKA oturum (daraltma)", A_TEMIZLE, TEMIZLE_BASKA),
                            ("CronCreate", "CronCreate", CRON_KUR),
                            # onek kacagi kontrolu: listede OLMAYAN benzer adlar RED
                            ("SendMessageX (onek kacagi yok)", "SendMessageX", ILET),
                            ("SendMessages (onek kacagi yok)", "SendMessages", ILET)):
        karar, _s = kos(arac, girdi, F["red_610k"])
        iddia("3b-%s @610K -> RED" % ad, karar == "deny", "karar=%s" % karar)


def vaka4():
    print("\n[4] AYRI UYARI BANDI YOK — Okan 6 Eyl: UYARI == RED == %dK"
          % (UYARI_JETON // 1000))
    # Uyari kolu ERISILMEZ: RED dali once yakalar ve iki yolda da exit eder; uyari
    # daline ancak baglam<RED ile gelinir, esikler ESIT oldugu icin o
    # kumede kosul TANIMI GEREGI False. Asagisi bunu OLCER, varsaymaz.
    for ad in ("alt", "eski_bant_tur", "eski_bant_jeton", "bant_ust_sinir",
               "red_jeton_alti", "cok_tur", "eski_red"):
        karar, err = kos("Write", KOD_WRITE, F[ad])
        iddia("4-%s -> IZIN ve UYARI satiri YOK (ayri bant kaldirildi)" % ad,
              karar == "allow" and "UYARI" not in err,
              "karar=%s err=%s" % (karar, err[:120]))
    # RED esiginin USTUNDE de uyari basilmaz (RED dali `sys.exit(0)` ile cikar).
    for ad in ("red_jeton", "red_610k"):
        _k, metin = kos("Write", DEFTER_WRITE, F[ad])
        iddia("4-%s kapanis araci -> UYARI satiri YOK (RED dali exit eder)" % ad,
              "BAGLAM KOTASI — UYARI" not in metin, metin[:120])


def vaka5():
    print("\n[5] MEKANIK KOL — kod/test Write >=15 -> ucuz kata")
    karar, sebep = kos("Write", KOD_WRITE, F["mekanik"])
    iddia("5a 16 kod Write sonrasi yeni kod Write -> RED", karar == "deny",
          "karar=%s" % karar)
    iddia("5b gerekce ucuz kat cagrisini ADIYLA veriyor",
          "isci.sh" in sebep and "minimax-m3" in sebep, sebep)
    karar, _s = kos("Write", DEFTER_WRITE, F["mekanik"])
    iddia("5c AYNI oturumda DEFTER Write -> IZIN (mekanik kol defteri kesmez)",
          karar == "allow", "karar=%s" % karar)
    karar, _s = kos("Write", KOD_WRITE, F["mekanik_alti"])
    iddia("5d 14 Write (tavan ALTI) -> IZIN (esik gercekten 15)", karar == "allow",
          "karar=%s" % karar)


def vaka6(kok):
    print("\n[6] OLCULEMEDI — fail-open ama SESSIZ DEGIL")
    karar, err = kos("Write", KOD_WRITE, os.path.join(kok, "yok.jsonl"))
    iddia("6a transkript YOKken kapi GECIRIR (yanlis pozitif filoyu kilitlemez)",
          karar == "allow", "karar=%s" % karar)
    iddia("6b `OLCULEMEDI` ADIYLA basildi (sessiz bypass DEGIL)",
          "OLCULEMEDI" in err, err)


# ── MUTASYON TURU ─────────────────────────────────────────────────────────────────
# Her ÖLDÜRÜCÜ mutant, YUKARIDAKI iddialardan BIRINI adiyla hedefler; taban ile ayni
# sonucu veren mutant "HEDEFE ULASMADI" diye KIRMIZI yanar.
MUTANTLAR = [
    ("M1", "OLDURUCU", "\nRED_JETON = 600_000\n", "\nRED_JETON = 350_000\n",
     "2a — 599K RED DEGIL iddiasi GERCEKTEN 600K sabitine baglimi",
     [("Write", KOD_WRITE, "red_jeton_alti", "deny")]),
    ("M2", "OLDURUCU", "    if baglam >= RED_JETON:\n",
     "    if tur >= 700 or baglam >= RED_JETON:\n",
     "2b/2g/2h — eski tur ekseni RED koluna geri konursa 2000 ve 900 tur RED olur",
     [("Write", KOD_WRITE, "cok_tur", "deny"),
      ("Write", KOD_WRITE, "eski_red", "deny")]),
    ("M3", "OLDURUCU", "    if baglam >= RED_JETON:\n",
     "    if False:\n",
     "2c — RED kolu kaldirilinca 600K GECMELI",
     [("Write", KOD_WRITE, "red_jeton", "allow*")]),
    ("M4", "OLDURUCU", "    if baglam >= RED_JETON:\n",
     "    if baglam > RED_JETON:\n",
     "2c — sinir DAHIL: '>' yapilinca tam 600K RED'den DUSER",
     [("Write", KOD_WRITE, "red_jeton", "allow*")]),
    ("M5", "OLDURUCU", "        if not kapanis_sinifi_mi(arac, girdi):\n",
     "        if True:\n",
     "3 — kapanis muafiyeti kaldirilinca DEFTER Write REDDEDILMELI",
     [("Write", DEFTER_WRITE, "red_jeton", "deny"),
      ("Bash", COMMIT, "red_610k", "deny")]),
    # M6 iki isi BIRDEN olcer: (a) "ayri bant YOK" iddiasi gercekten UYARI
    # sabitine bagli mi, (b) uyari kolu OLU MU — sabit ayrilinca uyari GERI
    # GELIYORSA kol calisiyor, yalnizca ERISILMEZ demektir.
    ("M6", "OLDURUCU", "\nUYARI_JETON = 600_000\n", "\nUYARI_JETON = 300_000\n",
     "4 — UYARI_JETON ayrilinca 599K'da uyari GERI GELIR (kol olu DEGIL, erisilmez)",
     [("Write", KOD_WRITE, "red_jeton_alti", "allow+UYARI")]),
    ("M7", "OLDURUCU", "    if baglam >= UYARI_JETON:\n",
     "    if tur >= 700 or baglam >= UYARI_JETON:\n",
     "4 — eski tur ekseni UYARI koluna geri konursa 2000 turda uyari basilir",
     [("Write", KOD_WRITE, "cok_tur", "allow+UYARI")]),
    # M9-M13 (7 Eki): oz-devir uyeleri ve RED kolu — her biri 3b'deki TEK vakayi hedefler.
    ("M9", "OLDURUCU", '    "ToolSearch",\n', "",
     "3b — ToolSearch listeden silinince 610K'da RED",
     [(A_TS, TOOLSEARCH, "red_610k", "deny")]),
    ("M10", "OLDURUCU", '    "mcp__ccd_session_mgmt__send_message",\n', "",
     "3b — send_message listeden silinince 610K'da RED",
     [(A_ILET, ILET, "red_610k", "deny")]),
    ("M11", "OLDURUCU", "    if arac == KAPANIS_TEMIZLE_ARACI:\n", "    if False:\n",
     "3b — clear_session kolu silinince self-clear 610K'da RED",
     [(A_TEMIZLE, TEMIZLE_SELF, "red_610k", "deny")]),
    ("M12", "OLDURUCU", "        return hedef in KAPANIS_TEMIZLE_HEDEF\n",
     "        return True\n",
     "3b — daraltma kaldirilinca BASKA oturumu temizleme GECER",
     [(A_TEMIZLE, TEMIZLE_BASKA, "red_610k", "allow*")]),
    ("M13", "OLDURUCU", '            deny("BAGLAM KOTASI — RED: ',
     '            print("BAGLAM KOTASI — RED: ',
     "3b — RED kolunun deny'i silinince tools/x.py Write 610K'da GECER",
     [("Write", KOD_WRITE_X, "red_610k", "allow*")]),
    # M14/M15 (7 Eki BaBa, zombi dongu): cron oz-devir uyeleri.
    ("M14", "OLDURUCU", '    "CronDelete",\n', "",
     "3b — CronDelete listeden silinince 610K'da RED",
     [("CronDelete", CRON_SIL, "red_610k", "deny")]),
    ("M15", "OLDURUCU", '    "CronList",\n', "",
     "3b — CronList listeden silinince 610K'da RED",
     [("CronList", CRON_LISTE, "red_610k", "deny")]),
    # M-SM (10 Eki BaBa): SendMessage oz-devir uyesi.
    ("M-SM", "OLDURUCU", '    "SendMessage",\n', "",
     "3b — SendMessage listeden silinince 610K'da RED",
     [(A_SM, ILET, "red_610k", "deny")]),
    ("M8", "KONTROL", '"(defter/kutu Write · git commit/push · okuma-olcme)."',
     '"(defter/kutu Write · git commit/push · okuma-olcme). [kontrol metni]"',
     "yalniz RED teshis metninin kuyrugu degisir -> HICBIR iddia degismemeli", None),
]

# Kontrol mutantinin AYNI kalmasi gereken davranis izi.
# "allow"  = izin VE uyari satiri YOK · "allow+UYARI" = izin VE uyari VAR
# "allow*" = yalniz karar olculur (uyari kolu bu iddianin konusu degil)
KONTROL_IZI = [("Write", KOD_WRITE, "red_jeton", "deny"),
               ("Write", KOD_WRITE, "cok_tur", "allow"),
               ("Write", KOD_WRITE, "red_jeton_alti", "allow"),
               ("Write", KOD_WRITE, "eski_red", "allow"),
               ("Write", DEFTER_WRITE, "red_jeton", "allow*"),
               ("Write", KOD_WRITE, "eski_bant_tur", "allow"),
               ("Write", KOD_WRITE, "eski_bant_jeton", "allow"),
               ("Write", KOD_WRITE, "bant_ust_sinir", "allow"),
               ("Write", KOD_WRITE, "alt", "allow"),
               ("Write", KOD_WRITE, "mekanik", "deny"),
               (A_TS, TOOLSEARCH, "red_610k", "allow*"),
               (A_TEMIZLE, TEMIZLE_SELF, "red_610k", "allow*"),
               (A_TEMIZLE, TEMIZLE_BASKA, "red_610k", "deny"),
               (A_ILET, ILET, "red_610k", "allow*"),
               ("Write", KOD_WRITE_X, "red_610k", "deny"),
               ("CronDelete", CRON_SIL, "red_610k", "allow*"),
               ("CronList", CRON_LISTE, "red_610k", "allow*"),
               ("CronCreate", CRON_KUR, "red_610k", "deny")]


def _bekleneni_karsila(arac, girdi, fikstur, beklenen, betik):
    karar, metin = kos(arac, girdi, F[fikstur], betik=betik)
    if beklenen == "allow+UYARI":
        return (karar == "allow" and "UYARI" in metin), "karar=%s metin=%s" % (karar, metin[:80])
    if beklenen == "allow":
        return (karar == "allow" and "UYARI" not in metin), "karar=%s metin=%s" % (karar, metin[:80])
    if beklenen == "allow*":
        return (karar == "allow"), "karar=%s" % karar
    return (karar == beklenen), "karar=%s" % karar


def mutasyon(kaynak, tmp):
    print("\n[7] MUTASYON TURU — %d mutant (%d OLDURUCU + 1 KONTROL)"
          % (len(MUTANTLAR), len(MUTANTLAR) - 1))
    oldu = 0
    for ad, sinif, capa, yeni, hedef, izler in MUTANTLAR:
        n = kaynak.count(capa)
        if n != 1:
            iddia("7-%s capasi TEK kez TUTMADI (OLCULEMEDI)" % ad, False, "bulunan=%d" % n)
            continue
        if capa in yeni:
            iddia("7-%s capasi YENI dizgenin ICINDE (cogaltma tuzagi)" % ad, False, capa)
            continue
        yol = os.path.join(tmp, "mutant-%s-%s.py" % (ad, uuid.uuid4().hex[:8]))
        with io.open(yol, "w", encoding="utf-8") as f:
            f.write(kaynak.replace(capa, yeni))
        if sinif == "KONTROL":
            tum, tani = True, ""
            for arac, girdi, fikstur, beklenen in KONTROL_IZI:
                ok, t = _bekleneni_karsila(arac, girdi, fikstur, beklenen, yol)
                if not ok:
                    tum, tani = False, "%s@%s -> %s" % (arac, fikstur, t)
                    break
            iddia("7-%s [KONTROL] %s (davranis izi %d nokta AYNI)"
                  % (ad, hedef, len(KONTROL_IZI)), tum, tani)
            continue
        tum, tani = True, ""
        for arac, girdi, fikstur, beklenen in izler:
            ok, t = _bekleneni_karsila(arac, girdi, fikstur, beklenen, yol)
            if not ok:
                tum, tani = False, "%s@%s bekleniyordu=%s %s — mutant HEDEFE ULASMADI" % (
                    arac, fikstur, beklenen, t)
                break
        if tum:
            oldu += 1
        iddia("7-%s [OLDURUCU] %s" % (ad, hedef), tum, tani)
    return oldu


def main():
    print("BAGLAM KOTASI KAPISI — KABUL TESTI (RED %dK · UYARI %dK · tur ekseni YOK)"
          % (RED_JETON // 1000, UYARI_JETON // 1000))
    with io.open(KAPI, encoding="utf-8") as f:
        kaynak = f.read()
    sha_once = hashlib.sha256(kaynak.encode()).hexdigest()

    # Kapinin CANLI sabitleri bu testin civilediklerine ESIT mi? (bayat kopya nobeti)
    for ad, deger in (("RED_JETON", RED_JETON), ("UYARI_JETON", UYARI_JETON)):
        beklenen = "\n%s = %s\n" % (ad, "{:_}".format(deger))
        iddia("0-%s kaynakta TAM olarak civilenen deger" % ad,
              kaynak.count(beklenen) == 1, "aranan=%r" % beklenen)
    iddia("0-TUR tur sinirinin degeri YOK ve hicbir kosul tur sayisina bakmiyor (Okan 26 Ara)",
          kaynak.count("\nRED_TUR = UYARI_TUR = None\n") == 1
          and "tur >" not in kaynak, "tur ekseni duruyor")

    kok = tempfile.mkdtemp(prefix="baglam-kotasi-kt-")
    tmp = tempfile.mkdtemp(prefix="baglam-mutant-")
    try:
        fikstur_kur(kok)
        vaka1()
        vaka2()
        vaka3()
        vaka3b()
        vaka4()
        vaka5()
        vaka6(kok)
        oldu = mutasyon(kaynak, tmp)
    finally:
        shutil.rmtree(kok, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)

    with io.open(KAPI, encoding="utf-8") as f:
        iddia("8 MUTANT gercek kapiya YAZILMADI (sha256 once==sonra)",
              hashlib.sha256(f.read().encode()).hexdigest() == sha_once)

    print("\n" + "-" * 70)
    print("MUTANT: OLDU=%d / OLDURUCU=%d · KACAN=%d"
          % (oldu, len(MUTANTLAR) - 1, len(MUTANTLAR) - 1 - oldu))
    print("IDDIA=%d GECTI=%d KIRMIZI=%d" % (len(gecti) + len(kaldi), len(gecti), len(kaldi)))
    if kaldi:
        print("DUSENLER=" + ",".join(kaldi))
        print("SONUC: KIRMIZI ❌")
        return 1
    print("SONUC: YESIL ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
