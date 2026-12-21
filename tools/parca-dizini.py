#!/usr/bin/env python3
"""Parca dosya dizini (D1 `pruvo-parca-dizini`) — sema, yukleme, durum. TEK KAYNAK.

Girdi: NDJSON, satir basina bir obje. Alanlar (sabit, kutu 21 Ara 00:5x):
  platform · model_id · baslik · url · kapak_url · etiketler (dizi ya da virgullu metin)
  fiyat (ham) · olcu (ham) · tarih (ISO) · lisans_ham (ham, yorumsuz)
  aciklama (ham, F2 21 Ara; yoksa bos — eski 10 alanli dosya da kabul edilir; aranir)
Anahtar (platform, model_id): ayni anahtar tekrar gelirse UZERINE yazilir (artimli tarama).

Kullanim:
  python3 tools/parca-dizini.py sema                      # tablolari kur (tekrar kosmak zararsiz)
  python3 tools/parca-dizini.py yukle <dosya.ndjson> [--kuru]
  python3 tools/parca-dizini.py sil <dosya.ndjson>        # dosyadaki anahtarlari siler (fikstur temizligi)
  python3 tools/parca-dizini.py durum
Cikti satirlari: YUKLENEN=<n> RED=<n> · SILINEN_ANAHTAR=<n> · TOPLAM=<n>. rc 0 = basari.
Hesap: wrangler birden cok hesap gorur; ANA checkout'tan kos (hesap secimi oradaki git-disi
`.wrangler/cache`'te). Worktree'den kosarken CLOUDFLARE_ACCOUNT_ID ortamda verilir (repoya YAZILMAZ).

Worker (salt okuma): parca-dizini/src/index.js. Sorgu normalizasyonu burada `normal_metin`,
orada `ftsSorgu` — ikisi AYNI kurali uygular (test: tools/parca-dizini-test.py).
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata

D1_ADI = "pruvo-parca-dizini"
PLATFORMLAR = ("thingiverse", "printables", "makerworld", "cgtrader",
               "cults3d", "grabcad", "3dfilemarket")
ALANLAR = ("platform", "model_id", "baslik", "url", "kapak_url", "etiketler",
           "fiyat", "olcu", "tarih", "lisans_ham", "aciklama")
ZORUNLU = ("platform", "model_id", "baslik", "url")
ALAN_TAVAN = 2000          # tek alan icin karakter tavani (bozuk girdi D1'i sisirmesin)
ACIKLAMA_TAVAN = 4000      # aciklama tavani (toplayici 4000'de keser, F2 spec)
PARTI = 400                # bir wrangler --file cagrisindaki satir sayisi

SEMA = """
CREATE TABLE IF NOT EXISTS parca (
  platform TEXT NOT NULL,
  model_id TEXT NOT NULL,
  baslik TEXT NOT NULL,
  url TEXT NOT NULL,
  kapak_url TEXT,
  etiketler TEXT,
  fiyat TEXT,
  olcu TEXT,
  tarih TEXT,
  lisans_ham TEXT,
  aciklama TEXT,
  ara_metin TEXT NOT NULL,
  guncellendi TEXT NOT NULL,
  PRIMARY KEY (platform, model_id)
);
CREATE VIRTUAL TABLE IF NOT EXISTS parca_ara USING fts5(
  ara_metin, content='parca', content_rowid='rowid', tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS parca_ai AFTER INSERT ON parca BEGIN
  INSERT INTO parca_ara(rowid, ara_metin) VALUES (new.rowid, new.ara_metin);
END;
CREATE TRIGGER IF NOT EXISTS parca_ad AFTER DELETE ON parca BEGIN
  INSERT INTO parca_ara(parca_ara, rowid, ara_metin) VALUES ('delete', old.rowid, old.ara_metin);
END;
CREATE TRIGGER IF NOT EXISTS parca_au AFTER UPDATE ON parca BEGIN
  INSERT INTO parca_ara(parca_ara, rowid, ara_metin) VALUES ('delete', old.rowid, old.ara_metin);
  INSERT INTO parca_ara(rowid, ara_metin) VALUES (new.rowid, new.ara_metin);
END;
"""


def normal_metin(metin):
    """Kucuk harf (Turkce I dahil), aksan sokme, ı->i. Worker'daki ftsSorgu ile ayni kural."""
    m = (metin or "").replace("I", "ı").replace("İ", "i").lower()
    m = unicodedata.normalize("NFKD", m)
    m = "".join(c for c in m if not unicodedata.combining(c))
    return m.replace("ı", "i")


def fts_sorgu(q):
    """Worker'in ftsSorgu'sunun Python esi (test kiyasi icin)."""
    if not isinstance(q, str):
        return None
    temiz = normal_metin(q[:100])
    kelimeler, gecici = [], ""
    for c in temiz:
        if c.isalnum():
            gecici += c
        elif gecici:
            kelimeler.append(gecici)
            gecici = ""
    if gecici:
        kelimeler.append(gecici)
    kelimeler = kelimeler[:8]
    if not kelimeler:
        return None
    return " ".join(f'"{k}"*' for k in kelimeler)


def satir_dogrula(obj):
    """(satir_sozlugu, None) ya da (None, sebep)."""
    if not isinstance(obj, dict):
        return None, "obje degil"
    s = {}
    for alan in ALANLAR:
        d = obj.get(alan)
        if alan == "etiketler" and isinstance(d, list):
            d = ", ".join(str(x).strip() for x in d if str(x).strip())
        if d is None:
            d = ""
        if not isinstance(d, (str, int, float)):
            return None, f"{alan} tipi gecersiz"
        d = str(d).strip()
        if len(d) > (ACIKLAMA_TAVAN if alan == "aciklama" else ALAN_TAVAN):
            return None, f"{alan} cok uzun"
        s[alan] = d
    for alan in ZORUNLU:
        if not s[alan]:
            return None, f"{alan} bos"
    if s["platform"] not in PLATFORMLAR:
        return None, f"bilinmeyen platform {s['platform']!r}"
    if not s["url"].startswith("https://"):
        return None, "url https degil"
    if s["kapak_url"] and not s["kapak_url"].startswith("https://"):
        return None, "kapak_url https degil"
    s["ara_metin"] = normal_metin(f"{s['baslik']} {s['etiketler']} {s['aciklama']}")
    return s, None


def _q(deger):
    return "'" + deger.replace("'", "''") + "'"


def upsert_sql(s, zaman):
    kolonlar = list(ALANLAR) + ["ara_metin", "guncellendi"]
    degerler = [_q(s[k]) for k in ALANLAR] + [_q(s["ara_metin"]), _q(zaman)]
    guncelle = ", ".join(f"{k}=excluded.{k}" for k in kolonlar[2:])
    return (f"INSERT INTO parca ({', '.join(kolonlar)}) VALUES ({', '.join(degerler)}) "
            f"ON CONFLICT(platform, model_id) DO UPDATE SET {guncelle};")


def sil_sql(platform, model_id):
    return f"DELETE FROM parca WHERE platform={_q(platform)} AND model_id={_q(model_id)};"


def ndjson_oku(yol):
    satirlar, redler = [], []
    with open(yol, encoding="utf-8") as f:
        for no, ham in enumerate(f, 1):
            ham = ham.strip()
            if not ham:
                continue
            try:
                obj = json.loads(ham)
            except json.JSONDecodeError:
                redler.append((no, "json bozuk"))
                continue
            s, sebep = satir_dogrula(obj)
            if sebep:
                redler.append((no, sebep))
            else:
                satirlar.append(s)
    # ayni dosyada ayni anahtar: son gelen kazanir (D1 davranisiyla ayni)
    tekil = {}
    for s in satirlar:
        tekil[(s["platform"], s["model_id"])] = s
    return list(tekil.values()), redler


# --- wrangler -----------------------------------------------------------------------------
NPM_CACHE_DIZINI = os.path.join(os.path.expanduser("~"), ".cache", "pruvo-npm")
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _wrangler(argumanlar, zaman_asimi=300):
    ortam = dict(os.environ, npm_config_cache=NPM_CACHE_DIZINI, WRANGLER_WRITE_LOGS="false")
    npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
    p = subprocess.run([npx, "--yes", "wrangler@4", "d1", "execute", D1_ADI, "--remote",
                        "--json", "--yes"] + argumanlar,
                       cwd=KOK, env=ortam, capture_output=True, text=True, timeout=zaman_asimi)
    if p.returncode != 0:
        sys.stderr.write(p.stdout[-2000:] + p.stderr[-2000:])
        raise SystemExit(f"HATA wrangler rc={p.returncode}")
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return []


def _dosyayla_kos(ifadeler):
    gecici = tempfile.mkdtemp(prefix="parca-dizini-")
    try:
        for i in range(0, len(ifadeler), PARTI):
            yol = os.path.join(gecici, f"parti-{i // PARTI}.sql")
            with open(yol, "w", encoding="utf-8") as f:
                f.write("\n".join(ifadeler[i:i + PARTI]) + "\n")
            _wrangler(["--file", yol])
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


GOC_ACIKLAMA = "ALTER TABLE parca ADD COLUMN aciklama TEXT;"


def komut_sema():
    _dosyayla_kos([SEMA])
    # 21 Ara: canli tablo 10 alanla kuruldu; aciklama kolonu yoksa ekle (tekrar kosmak zararsiz)
    sonuc = _wrangler(["--command", "SELECT name FROM pragma_table_info('parca')"])
    kolonlar = {r["name"] for blok in sonuc for r in blok.get("results", [])}
    if "aciklama" not in kolonlar:
        _wrangler(["--command", GOC_ACIKLAMA])
        print("GOC=aciklama_eklendi")
    print("SEMA=KURULDU")


def komut_yukle(yol, kuru=False):
    satirlar, redler = ndjson_oku(yol)
    for no, sebep in redler[:20]:
        print(f"RED satir={no} sebep={sebep}")
    zaman = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if not kuru and satirlar:
        _dosyayla_kos([upsert_sql(s, zaman) for s in satirlar])
    print(f"YUKLENEN={len(satirlar)} RED={len(redler)}{' KURU' if kuru else ''}")
    return 0


def komut_sil(yol):
    satirlar, _ = ndjson_oku(yol)
    if satirlar:
        _dosyayla_kos([sil_sql(s["platform"], s["model_id"]) for s in satirlar])
    print(f"SILINEN_ANAHTAR={len(satirlar)}")
    return 0


def komut_durum():
    sonuc = _wrangler(["--command",
                       "SELECT platform, COUNT(*) AS sayi, MAX(guncellendi) AS son FROM parca GROUP BY platform"])
    toplam = 0
    for blok in sonuc:
        for r in blok.get("results", []):
            print(f"PLATFORM {r['platform']} sayi={r['sayi']} son={r['son']}")
            toplam += r["sayi"]
    print(f"TOPLAM={toplam}")
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    k = argv[0]
    if k == "sema":
        komut_sema()
        return 0
    if k == "yukle" and len(argv) >= 2:
        return komut_yukle(argv[1], kuru="--kuru" in argv[2:])
    if k == "sil" and len(argv) == 2:
        return komut_sil(argv[1])
    if k == "durum":
        return komut_durum()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
