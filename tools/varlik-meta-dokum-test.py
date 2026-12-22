#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VARLIK KAPISI — meta aciklama DOKUM beyani kabul bataryasi (22 Ara 2026).

NEDEN VAR: build.meta_kaynak (22 Ara) meta aciklamayi DOKUM satirlari ("- Model dosyasi: ..." /
"- Uyum: ...") cikarilmis metinden uretir. Kiyas referansindaki eski uretici dokumu dahil
ediyordu; ornek kumesine dokumlu bir urun dustugunde `varlik-test.py::cikarim_kaybi`
"<meta name=...> kumesi degisti" (beyan edilemez sinif) diye KIRMIZI yaniyor ve serit-a3
YAYINI kapatiyordu. `_meta_dokum_beyani` yalniz dokumlu urunde, eski kuralin ve build'in
KENDI ciktisindan TURETILEN tek bir (eski -> yeni) cifti verir; kiyas TAM esitlik arar.

VAKALAR (hepsi `cikarim_kaybi()` uzerinden, sentetik sayfa):
  D1  dokumlu urun: eski meta (dokum dahil) -> yeni meta (build ciktisi), beyanla  -> bulgu 0
  D2  ayni beyan, yeni meta BASKA bir metin                                        -> KIRMIZI
  D3  D1 gecisi beyan VERILMEDEN                                                   -> KIRMIZI (kontrol)
  D4  dokumSUZ urunde beyan BOS ve meta degisimi                                   -> KIRMIZI
  D5  beyanli gecis + BASKA bir meta adi (robots) da degisti                       -> KIRMIZI
  D6  KONTROL: eski = yeni                                                         -> bulgu 0
  D7  beyanli gecis ama yeni sayfada description HIC yok (meta kaybi)              -> KIRMIZI
MUTANTLAR (izole kopya):
  M1  `_meta_dokum_beyani` bos doner                        -> D1 KIRMIZI
  M2  meta kolunda deger beyani uygulanmaz                  -> D1 KIRMIZI
  M3  meta kolu HER degisimi kabul eder (esdeger = True)    -> D2 YESIL (yakalanmali)
  M4  eski kural bozulur (beyanin ESKI degeri yanlis)       -> D1 KIRMIZI
  (Dokum kosulunu kaldiran mutant ESDEGERDIR: dokumsuz urunde eski kural = yeni kural, cift
   zaten uretilmez; D4 bu yuzden mutantsiz bir vaka olarak durur.)

KOSUM: python3 tools/varlik-meta-dokum-test.py   (rc=0 => YESIL)
"""
import importlib.util
import os
import shutil
import sys
import tempfile

KOK = os.path.dirname(os.path.abspath(__file__))
KAYNAK = os.path.join(KOK, "varlik-test.py")

DOKUMLU = {"id": "deneme-kapak",
           "aciklama": u"Deneme kapak parça. Orijinal parça kırıldığında değiştirmek için doğru "
                       u"boyutlu yedek. PETG malzemeden üretilir.\n- Model dosyası: 1 dosya, 1 parça "
                       u"(kapak.stl)\n- Uyum: Deneme; üretim yılı doğrulanamadı\n"
                       u"Yaklaşık dış ölçüler: 61 × 61 × 14 mm."}
DOKUMSUZ = {"id": "deneme-duz",
            "aciklama": u"Düz açıklama. Döküm satırı taşımaz ama yeterince uzun bir tanıtım cümlesi "
                        u"içerir; ikinci cümle de vardır. Yaklaşık dış ölçüler: 61 × 61 × 14 mm."}


def sayfa(desc, robots="index,follow", desc_var=True):
    meta = ('<meta name="description" content="%s">\n<meta name="twitter:description" content="%s">\n'
            % (desc, desc)) if desc_var else ""
    return ('<html><head><title>T</title>\n%s<meta name="robots" content="%s">\n'
            '<link rel="canonical" href="https://pruvo3d.com/urun/x/"></head>'
            "<body><main><p>govde</p></main></body></html>" % (meta, robots))


def eski_kural(aciklama):
    """Kiyas referansindaki ureticinin meta kurali — kapidan BAGIMSIZ yeniden hesap (M5 icin)."""
    t = " ".join(aciklama.split())
    return t if len(t) <= 158 else t[:158].rsplit(" ", 1)[0] + u"…"


def yukle(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def kos(mod):
    sk = lambda b: [x for x in b if "<meta name" in x]
    esc = mod.build.esc
    r = {}
    e = esc(eski_kural(DOKUMLU["aciklama"]))
    y = esc(mod.build.meta_desc(DOKUMLU))
    beyan = tuple(mod._meta_dokum_beyani(DOKUMLU))
    r["ON"] = [] if (e != y and "Model dosyas" in e and "Model dosyas" not in y) else ["onkosul: fikstur ayrismiyor"]
    r["D1"] = sk(mod.cikarim_kaybi(sayfa(e), sayfa(y), deger_beyani=beyan))
    r["D2"] = sk(mod.cikarim_kaybi(sayfa(e), sayfa(esc(u"Bambaşka bir tanıtım cümlesi.")), deger_beyani=beyan))
    r["D3"] = sk(mod.cikarim_kaybi(sayfa(e), sayfa(y)))
    e2 = esc(eski_kural(DOKUMSUZ["aciklama"]))
    beyan2 = tuple(mod._meta_dokum_beyani(DOKUMSUZ))
    r["D4"] = sk(mod.cikarim_kaybi(sayfa(e2), sayfa(esc(u"Düz açıklama.")), deger_beyani=beyan2))
    r["D5"] = sk(mod.cikarim_kaybi(sayfa(e), sayfa(y, robots="noindex"), deger_beyani=beyan))
    r["D6"] = sk(mod.cikarim_kaybi(sayfa(e), sayfa(e), deger_beyani=beyan))
    r["D7"] = sk(mod.cikarim_kaybi(sayfa(e), sayfa(y, desc_var=False), deger_beyani=beyan))
    return r


BEKLENEN = {"ON": False, "D1": False, "D2": True, "D3": True, "D4": True, "D5": True,
            "D6": False, "D7": True}  # True = bulgu VAR
BEYAN_CAPA = ("    return ((eski, yeni, \"meta aciklama dokum satirlari olmadan uretiliyor (22 Ara 2026); \"\n"
              "                         \"nobetci: tools/meta-aciklama-dokum-test.py\"),)\n")
ESD_CAPA = "            (ad, next((yd for (ya, yd) in y_meta if ya == ad and _esdeger(d, yd)), d))\n"
ESKI_CAPA = "    txt = re.sub(r\"\\s+\", \" \", (aciklama or \"\")).strip()\n    if len(txt) > 158:\n"
MUTANTLAR = (
    ("M1 beyan bos", BEYAN_CAPA, "    return ()\n", "D1"),
    ("M2 meta kolunda beyan uygulanmaz", ESD_CAPA, "            (ad, d)\n", "D1"),
    ("M3 meta kolu her degisimi kabul eder", ESD_CAPA,
     "            (ad, next((yd for (ya, yd) in y_meta if ya == ad), d))\n", "D2"),
    ("M4 eski kural bozuldu", ESKI_CAPA,
     "    txt = re.sub(r\"\\s+\", \" \", (aciklama or \"\")).strip()[:40]\n    if len(txt) > 158:\n", "D1"),
)


def main():
    hata = 0
    td = tempfile.mkdtemp(prefix="varlik-meta-dokum-")
    try:
        mod = yukle(KAYNAK, "varlik_meta_asil")
        r = kos(mod)
        for v, bek in BEKLENEN.items():
            ok = bool(r[v]) == bek
            hata += int(not ok)
            print("%s %s bulgu=%d (beklenen %s) %s" % ("✅" if ok else "🔴", v, len(r[v]),
                  "VAR" if bek else "YOK", (r[v][:1] or [""])[0][:90]))
        with open(KAYNAK, encoding="utf-8") as f:
            metin = f.read()
        for ad, capa, yama, hedef in MUTANTLAR:
            if metin.count(capa) != 1:
                print("🔴 %s CAPA_ADEDI=%d" % (ad, metin.count(capa)))
                hata += 1
                continue
            yol = os.path.join(td, "m.py")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(metin.replace(capa, yama))
            rm = kos(yukle(yol, "varlik_meta_mut"))
            oldu = bool(rm[hedef]) != BEKLENEN[hedef]
            hata += int(not oldu)
            print("%s %s -> %s bulgu=%d" % ("✅ OLDU" if oldu else "🔴 YASADI", ad, hedef, len(rm[hedef])))
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print("VARLIK_META_DOKUM VAKA=%d MUTANT=%d SONUC=%s"
          % (len(BEKLENEN), len(MUTANTLAR), "YESIL" if hata == 0 else "KIRMIZI hata=%d" % hata))
    return 0 if hata == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
