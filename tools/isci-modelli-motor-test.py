#!/usr/bin/env python3
"""MODELLI-MOTOR — isci.sh sonnet/haiku gecisi kabul + mutant (15 Ara 2026).

KARAR: Okan, BaBa sohbeti 15 Ara 18:1x, aynen "Evet, uygulansin" (m3 bitti).
`~/.claude/cron/isci.sh`:
  * `sonnet` ve `haiku` motor adlari: dogal Claude abonelik jetonu, HER etikette
    gecer; uc Claude bayrak dizisinde `--model <ad>` ACIK; log BASLANGIC'ta
    `model=<ad>`, kosum sonunda `GERCEK_MODEL=<ciktidaki kimlik>` basar.
  * modelsiz duz `claude` (beyaz liste etiketi dahil), `minimax-m3`, `agy` ->
    HAL=MOTOR-EMEKLI rc=1, motor CAGRILMAZ, stderr dogru cagriyi gosterir.
  * karantinadaki canli modelli motor baska modele SESSIZCE dusmez (rc=4).

VAKALAR (izole CRON_KOKU + sahte claude; GERCEK API CAGRISI YOK):
  S1 sonnet + onarim-x  -> rc 0, her cagrida `--model sonnet`, log model=sonnet,
                           GERCEK_MODEL=claude-sonnet-*
  S2 haiku  + rapor-x   -> ayni, haiku
  R1 claude + onarim-x  -> HAL=MOTOR-EMEKLI rc 1, motor yok
  R2 claude + guvenlik-x (eski beyaz liste) -> RED
  R3 minimax-m3 + onarim-x -> RED
  R4 agy + onarim-x     -> RED
  K1 sonnet karantinada (canli kume sonnet+haiku) -> rc 4, haiku'ya DUSMEZ
MUTANTLAR (izole kopya; OLMELI):
  MA emekli kapisi kapali -> R1..R4 · MB ana dizide --model yok -> S1
  MC model adi hep ilk canli -> S2 · MD karantina korumasi yok -> K1
  ME GERCEK_MODEL yardimcisi cagrilmaz -> S1

GOVDE: varsayilan canli isci.sh; `ISCI_MODELLI_GOVDE=<yol>` aday betigi olcer
(canliya almadan once). CI'da canli hat yok -> ONKOSUL_YOK rc 3.
KOSUM:  python3 tools/isci-modelli-motor-test.py
SON SATIR: MODELLI-MOTOR VAKA=<g>/7 MUTANT=<o>/5 (rc 0 yalniz 7/7 + 5/5)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

GERCEK_CRON = "/Users/okan/.claude/cron"
GERCEK_ISCI = os.environ.get("ISCI_MODELLI_GOVDE") or os.path.join(GERCEK_CRON, "isci.sh")
GERCEK_SABITLER = os.path.join(GERCEK_CRON, "isci-sabitler.zsh")
TMP_ONEK = "modelli-motor-test-"
VAKA_SAYISI = 7
MUTANT_SAYISI = 5

SAHTE_CLAUDE = r'''#!%(py)s
# Sahte claude: GERCEK API CAGRISI YAPMAZ; argv'yi kaydeder, --model'e gore
# gercekci bir `--output-format json` sonuc nesnesi basar.
import json, os, sys, uuid
a = sys.argv[1:]
with open(os.path.join(os.environ["SAHTE_IZ"], "cagrilar.jsonl"), "a") as f:
    f.write(json.dumps(a) + "\n")
m = a[a.index("--model") + 1] if "--model" in a and a.index("--model") + 1 < len(a) else ""
kimlik = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}.get(m, "claude-opus-5-5")
# CLI gibi oturum dokumu yazar (gercek model kimligi `message.model` alaninda).
sid = a[a.index("--session-id") + 1] if "--session-id" in a else ""
if sid:
    d = os.path.join(os.environ["HOME"], ".claude", "projects", "-sahte-ev")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, sid + ".jsonl"), "a") as f:
        f.write(json.dumps({"type": "assistant", "message": {"model": kimlik}}) + "\n")
print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                  "result": "tamam", "num_turns": 1, "session_id": str(uuid.uuid4()),
                  "modelUsage": {kimlik: {"inputTokens": 10, "outputTokens": 5}}}))
sys.exit(0)
'''

SAHTE_KIMLIK = '''CANLI_ISCI_MOTORLARI = ("sonnet", "haiku")
YEDEK_ISCI_MOTORLARI = ()
'''

MUTANTLAR = (
    ("MA", ("if (( ${EMEKLI_MOTORLAR[(Ie)$ISTENEN_MOTOR]} )); then", "if false; then"),
     ("R1", "R2", "R3", "R4")),
    ("MB", ('CLAUDE_BAYRAKLAR=(--permission-mode bypassPermissions --disallowedTools '
            'Agent,Task,Workflow "${MODEL_BAYRAGI[@]}"',
            'CLAUDE_BAYRAKLAR=(--permission-mode bypassPermissions --disallowedTools '
            'Agent,Task,Workflow'), ("S1",)),
    ("MC", ("  ISCI_MODEL=$ISTENEN_MOTOR\n", "  ISCI_MODEL=${CANLI_MODELLI_MOTORLAR[1]}\n"),
     ("S2",)),
    ("MD", ('if (( ${CANLI_MODELLI_MOTORLAR[(Ie)$ISTENEN_MOTOR]} )) && '
            '[[ "$KARANTINA_DURUM_SATIRI" == DURUM=YEDEK* ]]; then',
            'if false && [[ "$KARANTINA_DURUM_SATIRI" == DURUM=YEDEK* ]]; then'), ("K1",)),
    ("ME", ('python3 "$CRON_KOKU/isci-gercek-model.py" "${GERCEK_MODEL_ARG[@]}"', 'true'),
     ("S1",)),
)


def _yaz(yol, metin, kip=0o600):
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)
    os.chmod(yol, kip)


def _izole_kok_kur(tmp, govde):
    kok = os.path.join(tmp, "cron")
    os.makedirs(kok)
    for ad in os.listdir(GERCEK_CRON):
        if ad == "isci-sabitler.zsh" or ad.startswith("."):
            continue
        if ad.endswith((".py", ".zsh")) or ad == "isci-baglam":
            os.symlink(os.path.join(GERCEK_CRON, ad), os.path.join(kok, ad))
    with open(GERCEK_SABITLER, encoding="utf-8") as f:
        sabitler = f.read()
    civili = sabitler.replace("CRON_KOKU=" + GERCEK_CRON, "CRON_KOKU=" + kok, 1)
    if civili == sabitler:
        return None
    _yaz(os.path.join(kok, "isci-sabitler.zsh"), civili)
    _yaz(os.path.join(kok, "isci.sh"), govde, 0o755)
    _yaz(os.path.join(kok, "isci.log"), "")
    _yaz(os.path.join(kok, ".minimax-anahtar"), "sahte-anahtar-yalnizca-test\n")
    return kok


def _ortak_kur(tmp):
    home = os.path.join(tmp, "home")
    os.makedirs(os.path.join(home, ".claude", "cron"))
    _yaz(os.path.join(home, ".claude", "cron", ".ci-token"), "sk-ant-oat" + "0" * 98)
    araclar = os.path.join(home, "dev", "pruvo", "tools")
    os.makedirs(araclar)
    _yaz(os.path.join(araclar, "mimar_kimlik.py"), SAHTE_KIMLIK)
    _yaz(os.path.join(home, "sahte-yuk"), "0.5\n")
    bin_d = os.path.join(tmp, "bin")
    os.makedirs(bin_d)
    _yaz(os.path.join(bin_d, "claude"), SAHTE_CLAUDE % {"py": sys.executable}, 0o755)
    ev = os.path.join(tmp, "ev")
    os.makedirs(ev)
    return home, bin_d, ev


def _kos(tmp, kok, ortak, ad, motor, etiket, karantina=""):
    home, bin_d, ev = ortak
    iz = os.path.join(tmp, "iz-" + ad)
    os.makedirs(iz)
    spec = os.path.join(tmp, "spec-%s.md" % ad)
    _yaz(spec, "# test spec\n")
    ortam = {
        "HOME": home, "USER": os.environ.get("USER", "okan"),
        "LANG": "en_US.UTF-8", "TMPDIR": os.environ.get("TMPDIR", "/tmp"),
        "PATH": "/usr/bin:/bin", "CRON_KOKU": kok,
        "PRUVO_ISCI_CLAUDE_BIN": os.path.join(bin_d, "claude"),
        "SAHTE_IZ": iz,
        # Yuk semaforu test kosumunu makine yukune BAGLAMAZ (sahte yuk 0.5; slotlar izole
        # kokte); semafor bu testin olcum ekseni DEGIL.
        "PRUVO_ISCI_SEMAFOR_YUK_DOSYASI": os.path.join(home, "sahte-yuk"),
    }
    log = os.path.join(kok, "isci.log")
    _yaz(log, "")
    kar = os.path.join(kok, ".motor-karantina")
    if karantina:
        _yaz(kar, "%s %d\n" % (karantina, int(time.time())))
    elif os.path.exists(kar):
        os.remove(kar)
    p = subprocess.run([os.path.join(kok, "isci.sh"), motor, ev, spec, etiket],
                       capture_output=True, text=True, env=ortam, timeout=300)
    with open(log, encoding="utf-8", errors="replace") as f:
        log_metni = f.read()
    cagrilar = []
    cp = os.path.join(iz, "cagrilar.jsonl")
    if os.path.exists(cp):
        with open(cp, encoding="utf-8") as f:
            cagrilar = [json.loads(s) for s in f if s.strip()]
    return {"rc": p.returncode, "stderr": p.stderr or "", "log": log_metni,
            "cagrilar": cagrilar, "motor": motor, "etiket": etiket}


def _satirlar(log, parca):
    return [s for s in log.splitlines() if parca in s]


def gecer_olcut(model):
    def olc(r):
        hata = []
        if r["rc"] != 0:
            hata.append("rc=%d" % r["rc"])
        if not r["cagrilar"]:
            hata.append("motor cagrilmadi")
        for i, a in enumerate(r["cagrilar"]):
            if "--model" not in a or a[a.index("--model") + 1:a.index("--model") + 2] != [model]:
                hata.append("cagri %d: --model %s yok" % (i + 1, model))
        bas = _satirlar(r["log"], " BASLANGIC motor=%s " % model)
        if len(bas) != 1 or (" model=%s " % model) not in bas[0]:
            hata.append("BASLANGIC motor/model satiri=%d" % len(bas))
        gm = [s for s in r["log"].splitlines() if s.startswith("GERCEK_MODEL=")]
        if len(gm) != 1 or not gm[0].startswith("GERCEK_MODEL=claude-%s-" % model) \
                or (" istenen=%s" % model) not in gm[0]:
            hata.append("GERCEK_MODEL satiri=%r" % gm[:1])
        if "MOTOR-EMEKLI" in r["log"] or "MOTOR-RED" in r["log"]:
            hata.append("RED basildi")
        return hata
    return olc


def red_olcut(r):
    hata = []
    if r["rc"] != 1:
        hata.append("rc=%d" % r["rc"])
    s = _satirlar(r["log"], " HAL=MOTOR-EMEKLI motor=%s etiket=%s rc=1 " % (r["motor"], r["etiket"]))
    if len(s) != 1:
        hata.append("HAL=MOTOR-EMEKLI satiri=%d" % len(s))
    if r["cagrilar"]:
        hata.append("motor CAGRILDI (%d)" % len(r["cagrilar"]))
    if "HAL=MOTOR-EMEKLI" not in r["stderr"] or "isci.sh <" not in r["stderr"]:
        hata.append("stderr dogru cagri bicimi yok")
    return hata


def karantina_olcut(r):
    hata = []
    if r["rc"] != 4:
        hata.append("rc=%d" % r["rc"])
    if r["cagrilar"]:
        hata.append("motor CAGRILDI: %r" % [a[a.index("--model") + 1] if "--model" in a else "-"
                                             for a in r["cagrilar"]])
    if "KARANTINA_YEDEK" in r["log"] or " BASLANGIC " in r["log"]:
        hata.append("baska modele dustu")
    if not _satirlar(r["log"], "KARANTINA_ATLANDI motor=sonnet"):
        hata.append("KARANTINA_ATLANDI satiri yok")
    return hata


SENARYOLAR = {
    "S1": (dict(motor="sonnet", etiket="onarim-x"), gecer_olcut("sonnet")),
    "S2": (dict(motor="haiku", etiket="rapor-x"), gecer_olcut("haiku")),
    "R1": (dict(motor="claude", etiket="onarim-x"), red_olcut),
    "R2": (dict(motor="claude", etiket="guvenlik-x"), red_olcut),
    "R3": (dict(motor="minimax-m3", etiket="onarim-x"), red_olcut),
    "R4": (dict(motor="agy", etiket="onarim-x"), red_olcut),
    "K1": (dict(motor="sonnet", etiket="onarim-x", karantina="sonnet"), karantina_olcut),
}


def _guvenli_sil(yol):
    gercek = os.path.realpath(yol)
    if not os.path.basename(gercek).startswith(TMP_ONEK):
        print("TEMIZLIK_ATLANDI: gecici olmayan yol " + gercek)
        return
    for korunan in (GERCEK_CRON, os.path.expanduser("~/dev"),
                    os.path.expanduser("~/.claude/projects")):
        if gercek == korunan or gercek.startswith(korunan + os.sep):
            print("TEMIZLIK_ATLANDI: korunan agac " + gercek)
            return
    shutil.rmtree(gercek, ignore_errors=True)


def main():
    if not os.path.isfile(GERCEK_ISCI) or not os.path.isfile(GERCEK_SABITLER):
        print("ONKOSUL_YOK: canli isci hatti yok (" + GERCEK_CRON + ")")
        print("MODELLI-MOTOR VAKA=OLCULEMEDI — YEREL kosulur, CI'da DEGIL")
        return 3
    with open(GERCEK_ISCI, encoding="utf-8") as f:
        govde = f.read()
    print("GOVDE=" + GERCEK_ISCI)
    tmp = tempfile.mkdtemp(prefix=TMP_ONEK)
    vaka_gecti = mutant_oldu = 0
    try:
        ortak = _ortak_kur(tmp)
        kok = _izole_kok_kur(os.path.join(tmp, "canli"), govde)
        if kok is None:
            print("VAKA=kurulum OLCULEN=SABITLER_CAPASI_TUTMADI SONUC=KALDI")
            return 1
        for ad, (kw, olcut) in SENARYOLAR.items():
            hata = olcut(_kos(os.path.join(tmp, "canli"), kok, ortak, ad.lower(), **kw))
            print("VAKA=%s OLCULEN=%s SONUC=%s" % (ad, "; ".join(hata) or "beklenen",
                                                  "KALDI" if hata else "GECTI"))
            vaka_gecti += not hata
        for ad, (eski, yeni), hedefler in MUTANTLAR:
            if govde.count(eski) != 1:
                print("MUTANT=%s OLCULEN=CAPA_TUTMADI(%d) SONUC=YASADI" % (ad, govde.count(eski)))
                continue
            m_tmp = os.path.join(tmp, "mutant-" + ad)
            m_kok = _izole_kok_kur(m_tmp, govde.replace(eski, yeni, 1))
            yakalayan = []
            for h in hedefler:
                kw, olcut = SENARYOLAR[h]
                if olcut(_kos(m_tmp, m_kok, ortak, "%s-%s" % (ad, h.lower()), **kw)):
                    yakalayan.append(h)
            print("MUTANT=%s YAKALAYAN=%s SONUC=%s" % (
                ad, ",".join(yakalayan) or "yok", "OLDU" if yakalayan == list(hedefler) else "YASADI"))
            mutant_oldu += yakalayan == list(hedefler)
    finally:
        _guvenli_sil(tmp)
    print("MODELLI-MOTOR VAKA=%d/%d MUTANT=%d/%d" % (vaka_gecti, VAKA_SAYISI,
                                                    mutant_oldu, MUTANT_SAYISI))
    return 0 if vaka_gecti == VAKA_SAYISI and mutant_oldu == MUTANT_SAYISI else 1


if __name__ == "__main__":
    sys.exit(main())
