#!/usr/bin/env python3
"""BOY SECENEKLERI PARITESI — katalog kurali (Python) == Worker kurali (JS), tek karar.

    python3 tools/boy-secenek-parite-test.py

NEDEN (17 Ara 2026, Okan: "bundan sonra eklenecek varyasyonlu urunler icin de duzelt"):
boy/varyant listesi (S/M/L, Sol/Sag) iki yerde dogrulaniyor: katalog YAZIMINDA
`tools/arama.py boy_secenekleri_sebebi` (pre-commit + CI katalog-alan-kapisi + duzelt.py)
ve ODEMEDE `shop/src/boy-secenek.js boySecenekleriSebebi` (Worker, D1 kolonunu okur).
Ikisi FARKLI karar verirse: katalogun kabul ettigi liste odemede 400'e duser (sessiz satis
kaybi) ya da katalogun reddettigi liste D1'e baska yoldan girip belirsiz fiyatla satilir.
17 Ara'dan once Worker kurali index.js icinde satir-ici ikinci bir kopyaydi ve 28 ortak
vakanin 8'inde katalogdan AYRI karar veriyordu (once-kirmizi olculdu: fark_tl'siz liste
Worker'da RED; yalniz-bosluk / bas-bosluk / son-sekme / NBSP etiket, 61 karakter, cift
etiket, bilinmeyen alan Worker'da KABUL) + P3 iki iddia KIRMIZI.

IDDIALAR (hepsi KOSULARAK olculur, kod kopyalanmaz):
  P1 ORTAK VAKALAR — shop/test/ortak/boy-secenek-vakalari.json'daki her vakada iki dilin
     karari AYNI (beklenen karar dosyada YAZILMAZ; ucuncu kopya olurdu). Beyanli kor nokta
     (JSON `1.0`) ADIYLA basilir, sayilir, sessizce atlanmaz.
  P2 CANLI KATALOG — urunler.json'daki HER boy_secenekleri urunu (sayi sabit DEGIL, her
     kosumda sayilir): katalog kurali kabul eder; d1-sync'in D1'e yazdigi kanonik METIN
     Worker'da `boySecenekleriCoz` ile AYNI listeye cozulur (tum etiketler + farklar).
  P3 TEK OKUYUCU — Worker (shop/src/index.js) boy kolonunu YALNIZ boy-secenek.js ile okur
     (satir-ici ikinci kural yok).
  M  MUTANTLAR — Python'da benzersizlik kalkar / JS'te benzersizlik kalkar / JS'te fark_tl
     varsayilani kalkar -> P1 KIRMIZI; kontrol mutanti (yorum) -> YESIL.

CIKIS: 0 yesil · 1 kirmizi · 2 olculemedi (node yok). Depoya YAZMAZ.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

import arama  # noqa: E402

JS_YOL = os.path.join(ROOT, "shop", "src", "boy-secenek.js")
VAKA_YOL = os.path.join(ROOT, "shop", "test", "ortak", "boy-secenek-vakalari.json")
INDEX_JS = os.path.join(ROOT, "shop", "src", "index.js")

NODE_KOSUCU = r"""
const [modYol, girdiYol] = process.argv.slice(2);
const m = await import(modYol);
const fs = await import("node:fs");
const g = JSON.parse(fs.readFileSync(girdiYol, "utf8"));
const out = { vakalar: g.vakalar.map((j) => {
  let d; try { d = JSON.parse(j); } catch (e) { return "AYRISTIRILAMADI"; }
  return m.boySecenekleriSebebi(d) === null;
}), katalog: g.katalog.map((t) => m.boySecenekleriCoz(t)) };
process.stdout.write(JSON.stringify(out));
"""

HATALAR = []


def kontrol(kosul, mesaj):
    print(("  ✅ " if kosul else "  ❌ ") + mesaj)
    if not kosul:
        HATALAR.append(mesaj)
    return bool(kosul)


def modul_yukle(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def katalog_boylu():
    with open(os.path.join(ROOT, "urunler.json"), encoding="utf-8") as f:
        return [p for p in json.load(f) if p.get("boy_secenekleri")]


def js_kos(js_yol, vaka_metinleri, katalog_metinleri):
    """JS kuralini verilen modul dosyasiyla kosar -> (vaka kararlari, katalog cozumleri)."""
    gecici = tempfile.mkdtemp(prefix="boy-parite-")
    try:
        kosucu = os.path.join(gecici, "kosucu.mjs")
        girdi = os.path.join(gecici, "girdi.json")
        with open(kosucu, "w", encoding="utf-8") as f:
            f.write(NODE_KOSUCU)
        with open(girdi, "w", encoding="utf-8") as f:
            json.dump({"vakalar": vaka_metinleri, "katalog": katalog_metinleri}, f,
                      ensure_ascii=False)
        r = subprocess.run(["node", kosucu, "file://" + os.path.abspath(js_yol), girdi],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError("node kosucusu dustu: %s" % (r.stderr or r.stdout)[-600:])
        veri = json.loads(r.stdout)
        return veri["vakalar"], veri["katalog"]
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


def py_karar(sebep_fn, metin):
    try:
        deger = json.loads(metin)
    except ValueError:
        return "AYRISTIRILAMADI"
    return sebep_fn(deger) is None


def p1_ayrisan(vakalar, py_fn, js_kararlar):
    """Beyanli kor nokta HARIC ayrisan vaka adlari + kor nokta sayisi."""
    ayrisan, kor = [], 0
    for v, jk in zip(vakalar, js_kararlar):
        pk = py_karar(py_fn, v["json"])
        if v.get("beyanli_kor_nokta"):
            kor += 1
            continue
        if pk != jk:
            ayrisan.append("%s (py=%s js=%s)" % (v["ad"], pk, jk))
    return ayrisan, kor


def main():
    if not shutil.which("node"):
        print("BOY_PARITE=OLCULEMEDI sebep=node-yok")
        return 2
    with open(VAKA_YOL, encoding="utf-8") as f:
        vakalar = json.load(f)["vakalar"]
    metinler = [v["json"] for v in vakalar]
    d1 = modul_yukle("d1_sync_boy_parite", os.path.join(TOOLS, "d1-sync.py"))
    boylu = katalog_boylu()
    kanonik_metin = [d1.boy_secenekleri_metin(p) for p in boylu]

    print("BOY SECENEKLERI PARITESI (katalog kurali == Worker kurali)")
    js_k, js_kat = js_kos(JS_YOL, metinler, kanonik_metin)

    print("\nP1 ORTAK VAKALAR (%d vaka)" % len(vakalar))
    ayrisan, kor = p1_ayrisan(vakalar, arama.boy_secenekleri_sebebi, js_k)
    for v, jk in zip(vakalar, js_k):
        pk = py_karar(arama.boy_secenekleri_sebebi, v["json"])
        etiket = "KOR NOKTA (beyanli)" if v.get("beyanli_kor_nokta") else (
            "esit" if pk == jk else "AYRISIYOR")
        print("    %-55s py=%-5s js=%-5s %s" % (v["ad"][:55], pk, jk, etiket))
    kontrol(not ayrisan, "P1 iki dil her vakada AYNI karar (ayrisan: %s)" % (ayrisan or "yok"))
    kabul = sum(1 for v in vakalar if py_karar(arama.boy_secenekleri_sebebi, v["json"]) is True)
    kontrol(kabul >= 3 and kabul < len(vakalar) - 5,
            "P1 vaka dosyasi iki yonu de tasiyor (kabul %d / red %d)" % (kabul, len(vakalar) - kabul))

    print("\nP2 CANLI KATALOG (%d boy_secenekleri urunu)" % len(boylu))
    kontrol(len(boylu) > 0, "P2 katalogda boy_secenekleri urunu var (%d)" % len(boylu))
    etiket_say = 0
    for p, metin, coz in zip(boylu, kanonik_metin, js_kat):
        sebep = arama.boy_secenekleri_sebebi(p["boy_secenekleri"])
        beklenen = arama.boy_secenekleri_kanonik(p) if sebep is None else None
        etiket_say += len(p["boy_secenekleri"])
        if sebep is not None:
            kontrol(False, "P2 %s katalog kurali REDDEDIYOR: %s" % (p["id"], sebep))
        elif coz != beklenen:
            kontrol(False, "P2 %s Worker D1 metnini AYRI cozdu: %s -> %s"
                    % (p["id"], metin, coz))
    kontrol(not [h for h in HATALAR if h.startswith("P2 ")],
            "P2 her urun: katalog kabul + Worker D1 metnini ayni listeye cozuyor "
            "(%d urun, %d etiket)" % (len(boylu), etiket_say))

    print("\nP3 TEK OKUYUCU")
    with open(INDEX_JS, encoding="utf-8") as f:
        idx = f.read()
    kontrol('from "./boy-secenek.js"' in idx and "boySecenekleriCoz(u.boy_secenekleri)" in idx,
            "P3 index.js boy kolonunu boy-secenek.js boySecenekleriCoz ile okuyor")
    kontrol("JSON.parse(u.boy_secenekleri)" not in idx,
            "P3 index.js'te satir-ici ikinci boy kurali YOK")

    print("\nM MUTANTLAR (bellek-ici / gecici kopya; depoya yazilmaz)")
    with open(JS_YOL, encoding="utf-8") as f:
        js_kaynak = f.read()
    js_mutantlar = [
        ("JM1 JS benzersizlik kalkar", "    if (gorulen.has(etiket)) return", "    if (false) return", True),
        ("JM2 JS fark_tl varsayilani kalkar",
         'Object.prototype.hasOwnProperty.call(s, "fark_tl") ? s.fark_tl : 0', "s.fark_tl", True),
        ("JK  kontrol (yalniz yorum)", "const ETIKET_EN_COK = 60;", "const ETIKET_EN_COK = 60; // k", False),
    ]
    oldu = 0
    for ad, capa, yerine, olmeli in js_mutantlar:
        if js_kaynak.count(capa) != 1:
            kontrol(False, "%s: capa kayip/coklu" % ad)
            continue
        gecici = tempfile.mkdtemp(prefix="boy-parite-mut-")
        try:
            yol = os.path.join(gecici, "boy-secenek.js")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(js_kaynak.replace(capa, yerine))
            mk, _ = js_kos(yol, metinler, [])
        finally:
            shutil.rmtree(gecici, ignore_errors=True)
        ay, _ = p1_ayrisan(vakalar, arama.boy_secenekleri_sebebi, mk)
        kirmizi = bool(ay)
        oldu += int(kirmizi == olmeli)
        kontrol(kirmizi == olmeli, "%s -> P1 %s (beklenen %s; ayrisan %d)"
                % (ad, "KIRMIZI" if kirmizi else "YESIL", "KIRMIZI" if olmeli else "YESIL", len(ay)))
    # PM1: Python benzersizlik kalkar (fonksiyon kaynagindan turetilen mutant)
    import inspect
    py_kaynak = inspect.getsource(arama.boy_secenekleri_sebebi)
    capa = "        if etiket in gorulen:\n"
    if py_kaynak.count(capa) != 1:
        kontrol(False, "PM1: capa kayip/coklu")
    else:
        ad_alani = dict(vars(arama))
        exec(py_kaynak.replace(capa, "        if False:\n"), ad_alani)
        ay, _ = p1_ayrisan(vakalar, ad_alani["boy_secenekleri_sebebi"], js_k)
        oldu += int(bool(ay))
        kontrol(bool(ay), "PM1 Python benzersizlik kalkar -> P1 %s (ayrisan %d)"
                % ("KIRMIZI" if ay else "YESIL (SURVIVOR)", len(ay)))

    rc = 1 if HATALAR else 0
    print("\nBOY_PARITE vaka=%d kor_nokta=%d katalog_urun=%d katalog_etiket=%d mutant=%d/4 "
          "RC=%d" % (len(vakalar), kor, len(boylu), etiket_say, oldu, rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
