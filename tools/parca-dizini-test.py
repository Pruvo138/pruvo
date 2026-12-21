#!/usr/bin/env python3
"""tools/parca-dizini.py + parca-dizini/src/index.js kabul testi (yerel sqlite FTS5, ag YOK).

Iddialar SEMA'yi bellek-ici sqlite'a kurar, yukleyicinin urettigi SQL'i AYNEN kosar ve
Worker'in sorgusunu (ayni MATCH + JOIN) calistirir. Node varsa Python fts_sorgu ile Worker
ftsSorgu birebir kiyaslanir. Mutantlar modul KAYNAGININ bellek-ici kopyasina uygulanir
(dosyaya yazilmaz); her mutant en az bir iddiayi kirmizi yakmali.
Cikti: SONUC iddia=<g>/<t> · MUTANT=<olen>/<toplam>; rc 0 = hepsi yesil ve mutantlarin hepsi oldu.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import types

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODUL_YOLU = os.path.join(KOK, "tools", "parca-dizini.py")
SORGU_MJS = os.path.join(KOK, "parca-dizini", "test", "sorgu.mjs")

FIKSTUR = [
    {"platform": "thingiverse", "model_id": "101", "baslik": "Honda Transalp XL750 sakal koruma",
     "url": "https://www.thingiverse.com/thing:101", "kapak_url": "https://cdn.example/1.jpg",
     "etiketler": ["transalp", "honda", "sakal"], "fiyat": "", "olcu": "", "tarih": "2025-03-01",
     "lisans_ham": "CC BY 4.0"},
    {"platform": "printables", "model_id": "202", "baslik": "TRANSALP 600 dikiz ayna kapağı",
     "url": "https://www.printables.com/model/202", "etiketler": "transalp, ayna",
     "lisans_ham": "CC BY-SA"},
    {"platform": "cults3d", "model_id": "abc", "baslik": "Kapı kolu Fiat Doblo",
     "url": "https://cults3d.com/en/abc", "etiketler": "doblo", "fiyat": "2.50 EUR"},
    {"platform": "grabcad", "model_id": "o'brien", "baslik": "Bracket O'Brien; DROP TABLE parca;--",
     "url": "https://grabcad.com/library/x", "aciklama": "Fits Yamaha Tenere 700 rally tower"},
]
GECERSIZ = [
    {"platform": "ebay", "model_id": "1", "baslik": "x", "url": "https://e/1"},
    {"platform": "thingiverse", "model_id": "", "baslik": "x", "url": "https://t/1"},
    {"platform": "thingiverse", "model_id": "9", "baslik": "x", "url": "http://t/9"},
    {"platform": "thingiverse", "model_id": "8", "baslik": "x", "url": "https://t/8",
     "kapak_url": "javascript:alert(1)"},
    "dizi-degil",
]

WORKER_SQL = ("SELECT p.platform, p.model_id, p.baslik FROM parca_ara JOIN parca p "
              "ON p.rowid = parca_ara.rowid WHERE parca_ara MATCH ? ORDER BY parca_ara.rank")


def modul_yukle(kaynak):
    m = types.ModuleType("parca_dizini_test_kopya")
    m.__file__ = MODUL_YOLU
    exec(compile(kaynak, MODUL_YOLU, "exec"), m.__dict__)
    return m


def iddialar(m, node_sonuc=None):
    sonuc = []

    def iddia(ad, kosul):
        sonuc.append((ad, bool(kosul)))

    db = sqlite3.connect(":memory:")
    db.executescript(m.SEMA)
    db.executescript(m.SEMA)  # tekrar kurulum zararsiz
    iddia("sema iki kez kurulur", True)

    gecerli = [m.satir_dogrula(o)[0] for o in FIKSTUR]
    iddia("fikstur 4/4 gecerli", all(gecerli))
    red = [m.satir_dogrula(o)[1] for o in GECERSIZ]
    iddia("gecersiz 5/5 reddedilir", all(red))

    for s in gecerli:
        db.execute(m.upsert_sql(s, "2026-12-21T00:00:00Z"))
    iddia("4 satir yuklendi", db.execute("SELECT COUNT(*) FROM parca").fetchone()[0] == 4)
    for s in gecerli:
        db.execute(m.upsert_sql(s, "2026-12-21T01:00:00Z"))
    iddia("tekrar yukleme sayiyi artirmaz",
          db.execute("SELECT COUNT(*) FROM parca").fetchone()[0] == 4)
    iddia("tekrar yukleme FTS'i cogaltmaz",
          len(db.execute(WORKER_SQL, (m.fts_sorgu("transalp"),)).fetchall()) == 2)
    iddia("tablo yerinde (enjeksiyon calismadi)",
          db.execute("SELECT baslik FROM parca WHERE model_id=?", ("o'brien",)).fetchone()[0]
          == "Bracket O'Brien; DROP TABLE parca;--")

    def ara(q):
        return [(r[0], r[1]) for r in db.execute(WORKER_SQL, (m.fts_sorgu(q),)).fetchall()]

    iddia("transalp -> 2 platform", sorted(ara("Transalp")) == [("printables", "202"), ("thingiverse", "101")])
    iddia("transalp sakal -> yalniz 101", ara("transalp sakal") == [("thingiverse", "101")])
    iddia("onek: trans -> 2", len(ara("trans")) == 2)
    iddia("Turkce: kapi -> kapı kolu", ara("kapi") == [("cults3d", "abc")])
    iddia("Turkce: KAPI -> kapı kolu", ara("KAPI") == [("cults3d", "abc")])
    iddia("aksan: kapagi -> kapağı", ara("kapagi") == [("printables", "202")])
    iddia("etiket aranir: ayna", ara("ayna") == [("printables", "202")])
    iddia("aciklama aranir: tenere", ara("tenere") == [("grabcad", "o'brien")])
    iddia("aciklama 4000'e kadar kabul, 4001 red",
          m.satir_dogrula(dict(FIKSTUR[0], aciklama="a" * 4000))[0] is not None and
          m.satir_dogrula(dict(FIKSTUR[0], aciklama="a" * 4001))[1] is not None)
    iddia("FTS operatoru kacmaz", ara('"doblo" OR NEAR(') == [])
    iddia("bos sorgu None", m.fts_sorgu("  ;; ") is None and m.fts_sorgu(None) is None)

    s = dict(gecerli[2])
    s["baslik"] = "Bagaj kancasi Doblo"
    s, _ = m.satir_dogrula(s)
    db.execute(m.upsert_sql(s, "2026-12-21T02:00:00Z"))
    iddia("guncelleme FTS'e yansir (eski kelime gider)", ara("kapi") == [])
    iddia("guncelleme FTS'e yansir (yeni kelime gelir)", ara("bagaj") == [("cults3d", "abc")])
    db.execute(m.sil_sql("cults3d", "abc"))
    iddia("silme FTS'ten de duser", ara("doblo") == [] and
          db.execute("SELECT COUNT(*) FROM parca").fetchone()[0] == 3)

    etiket = db.execute("SELECT etiketler FROM parca WHERE model_id='101'").fetchone()[0]
    iddia("dizi etiket virgullu metne doner", etiket == "transalp, honda, sakal")

    if node_sonuc is not None:
        py = [m.fts_sorgu(q) for q in NODE_GIRDI]
        iddia("Worker ftsSorgu == Python fts_sorgu", node_sonuc["sorgu"] == py)
        iddia("Worker limit kurali", node_sonuc["limit"] == [50, 50, 1, 200, 50])
    return sonuc


NODE_GIRDI = ["Transalp Sakal!", "KAPI kolu", "kapağı", "İzmir ışık", '"a" OR b', "", "  ", "x" * 150,
              "a b c d e f g h i j"]
NODE_LIMIT = ["", "abc", "1", "999", "-3"]


def node_kos():
    node = shutil.which("node")
    if not node:
        return None
    p = subprocess.run([node, SORGU_MJS, json.dumps(NODE_GIRDI), json.dumps(NODE_LIMIT)],
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        sys.stderr.write(p.stderr)
        return {"sorgu": "NODE-HATA", "limit": "NODE-HATA"}
    return json.loads(p.stdout)


MUTANTLAR = [
    ("upsert yerine duz INSERT", 'f"ON CONFLICT(platform, model_id) DO UPDATE SET {guncelle};"', '";"'),
    ("ı->i kaldirildi", 'return m.replace("ı", "i")', "return m"),
    ("https kontrolu kaldirildi", 'if not s["url"].startswith("https://"):', "if False:"),
    ("tirnak kacisi kaldirildi", """deger.replace("'", "''")""", "deger"),
    ("guncelleme tetigi susturuldu", "AFTER UPDATE ON parca BEGIN", "AFTER UPDATE ON parca WHEN 0 BEGIN"),
    ("kelime tavani kaldirildi", "kelimeler = kelimeler[:8]", "kelimeler = kelimeler"),
    ("aksan sokme kaldirildi", "if not unicodedata.combining(c)", "if True"),
    ("aciklama aramadan cikarildi", "{s['etiketler']} {s['aciklama']}", "{s['etiketler']}"),
]


def main():
    with open(MODUL_YOLU, encoding="utf-8") as f:
        kaynak = f.read()
    node_sonuc = node_kos()
    if node_sonuc is None:
        print("NODE=YOK (Worker kiyasi OLCULEMEDI)")
    sonuc = iddialar(modul_yukle(kaynak), node_sonuc)
    gecen = sum(1 for _, ok in sonuc if ok)
    for ad, ok in sonuc:
        if not ok:
            print(f"KIRMIZI {ad}")
    olen = 0
    for ad, eski, yeni in MUTANTLAR:
        if eski not in kaynak:
            print(f"MUTANT_CAPA_YOK {ad}")
            continue
        try:
            msonuc = iddialar(modul_yukle(kaynak.replace(eski, yeni, 1)), node_sonuc)
            oldu = not all(ok for _, ok in msonuc)
        except Exception:
            oldu = True
        olen += oldu
        print(f"MUTANT {'OLDU' if oldu else 'YASADI'} {ad}")
    print(f"SONUC iddia={gecen}/{len(sonuc)} MUTANT={olen}/{len(MUTANTLAR)}")
    tamam = gecen == len(sonuc) and olen == len(MUTANTLAR) and node_sonuc is not None
    return 0 if tamam else 1


if __name__ == "__main__":
    sys.exit(main())
