#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""drive-tahliye.py hermetik kabul testi (7 Eki 2026).

Sahte kok (tempfile) + enjekte TOPLU `yuklendi_fn`/`evict_fn`. Gercek HOME'a / gercek
Drive'a YAZMAZ, `swift` CAGIRMAZ. "Yerelde maddelesmis" = st_blocks>0: dolu dosya blok
tasir; sahte evict dosyayi truncate edip AYNI boyuta sparse uzatir (blok 0, boyut ayni —
FileProvider evict'inin diskteki izi).

Vakalar:
  Y1 yuklenmis dosya evict edilir (YESIL rc=0)
  Y2 yuklenmemis dosya BEKLIYOR, evict'e GITMEZ (dokunulmaz)
  Y3 tavan asimi -> KIRMIZI rc=1
  Y4 kok yok -> OLCULEMEDI rc=2
  Y5 evict hatasi (3 deneme) -> KIRMIZI, hata>0
  Y6 hicbir dosya silinmez (os.remove/unlink/rmdir/rmtree cagrisi 0; dosyalar yerinde)
  Y7 --kuru → evict YAPILMAZ, sayilir
  Y8 evict ZORUNLU (9 Eki 2026): bayraksiz kosumda evict CAGRILIR (sayaç=N)
  Y9 evict 3x hata + kaynak SILINMEZ (Y5 ile ayni davranis, ayri vaka: sayaç=3 + dosya yerinde)
  Y10 kokler: Ortak Drive + PRUVO gorsel arsivi sayilir, Drive'im altindaki BASKA dizin sayilmaz
  Y11 arsiv dizini yoksa yalniz Ortak Drive koku (hata degil)
  Y12 pay_mb baglamanin TAMAMINI sayar; kok disi dosya evict'e GITMEZ
  Y13 pay tavani asilinca kokler bos olsa da KIRMIZI rc=1
  Y14 arsiv yolundaki sembolik bag kok SAYILMAZ
  Y15 okunamayan alt dizin sessizce atlanmaz -> OSError (main OLCULEMEDI basar)
Mutantlar (izole kopyada, kaynak DEGISMEZ): M1 tavan karsilastirmasi ters -> Y3 KIRMIZI ·
  M2 yuklendi kontrolu atlanir -> Y2 KIRMIZI · M3 evict cagrisi silinince -> Y8 KIRMIZI ·
  M4 evict hata sayaci sifirlanir -> Y5/Y9 KIRMIZI (silinebilir davranis) ·
  M5 arsiv koku dusurulur -> Y10 KIRMIZI · M6 ad kiyasi kalkar -> Y10 KIRMIZI ·
  M9 sembolik bag izlenir -> Y14 KIRMIZI · M10 NFC indirgemesi kalkar -> Y10 KIRMIZI ·
  M11 okunamayan dizin yutulur -> Y15 KIRMIZI ·
  M7 pay yalniz koklerden sayilir -> Y12 KIRMIZI · M8 pay tavani kalkar -> Y13 KIRMIZI.
  Mutant oldurulemezse test rc=1.
"""
import importlib.util
import os
import shutil
import sys
import tempfile

ARAC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "drive-tahliye.py")
MB = 1024 * 1024

MUTANTLAR = [
    ("M1-tavan-ters", "Y3", "kirmizi = sonra > tavan_mb * _MB", "kirmizi = sonra < tavan_mb * _MB"),
    ("M2-yuklendi-atla", "Y2", "if d is True]", "if True]"),
    # (9 Eki 2026) evict adimi silinince: evict_fn hic cagrilmaz → Y8'de sayaç=0.
    # Drive-tahliye.py'nin evict_fn cagri yerine 'evict_fn([])' (bos liste) gelirse
    # kalan evict etkisizdir; burada 'evict_fn = lambda *a: [False]*len(a)' ile
    # sahte davranis degistirilemez — gercek kaldirma yerine 'evict_fn' cagrisi
    # kendisi silinmeli (kaynak incelenir).
    ("M3-evict-cagri-sil", "Y8", "sonuc = list(evict_fn(kalan))",
     "sonuc = [False] * len(kalan)  # MUTANT: evict_fn cagrisi silindi"),
    # (9 Eki 2026) evict hata sayaci sifirlanir (hata = 0 yapilirsa Y5/Y9 YESIL
    # olur, hata>0 sartini kirariz).
    ("M4-hata-sifirla", "Y5", "hata = len(kalan)", "hata = 0  # MUTANT: hata sayaci sifirlandi"),
    ("M5-arsiv-dus", "Y10", "return [kok] + arsiv_kokleri(", "return [kok] or arsiv_kokleri("),
    ("M6-ad-kiyasi-yok", "Y10", 'if unicodedata.normalize("NFC", g.name) in adlar', "if True"),
    ("M9-bag-izlenir", "Y14", "follow_symlinks=False", "follow_symlinks=True"),
    ("M11-okunamayan-yutulur", "Y15", "onerror=_gezi_hatasi", "onerror=None"),
    ("M10-nfc-yok","Y10", 'unicodedata.normalize("NFC", g.name)', "g.name"),
    ("M7-pay-yalniz-kok", "Y12", "tara([baglama_kok(kokler[0])])", "tara(kokler)"),
    ("M8-pay-tavani-yok", "Y13", "kirmizi = kirmizi or pay_asti", "pass"),
]


def yukle(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def dolu_yaz(yol, bayt):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "wb") as f:
        f.write(b"\x5a" * bayt)


def bloklu(yol):
    return os.lstat(yol).st_blocks > 0


class SahteDrive:
    """yuklu kumesi + evict davranisi. `cagri` her evict'e giden yolu kaydeder."""

    def __init__(self, yuklu, bozuk=()):
        self.yuklu = set(yuklu)
        self.bozuk = set(bozuk)
        self.cagri = []

    def yuklendi(self, yollar):
        return [y in self.yuklu for y in yollar]

    def evict(self, yollar):
        sonuc = []
        for y in yollar:
            self.cagri.append(y)
            if y in self.bozuk:
                sonuc.append(False)
                continue
            boyut = os.path.getsize(y)
            with open(y, "r+b") as f:
                f.truncate(0)
                f.truncate(boyut)
            sonuc.append(True)
        return sonuc


def vakalar(mod):
    """{vaka: (gecti, ayrinti)}"""
    s = {}
    kok_ust = tempfile.mkdtemp(prefix="drive-tahliye-test-")
    try:
        # ---- Y1 + Y2 + Y6: bir yuklu, bir yuklenmemis dosya, tavan genis ----
        kok = os.path.join(kok_ust, "y1", "PRUVO")
        a = os.path.join(kok, "Pruvo", "STL", "a.stl")
        b = os.path.join(kok, "Pruvo", "backup-v2", "b.json")
        dolu_yaz(a, 64 * 1024)
        dolu_yaz(b, 64 * 1024)
        sd = SahteDrive(yuklu=[a])
        silme = {"n": 0}
        asil = {}

        def say(ad):
            def f(*x, **k):
                silme["n"] += 1
                return asil[ad](*x, **k)
            return f
        for ad, sahip in (("remove", os), ("unlink", os), ("rmdir", os), ("rmtree", shutil)):
            asil[ad] = getattr(sahip, ad)
            setattr(sahip, ad, say(ad))
        try:
            satir, rc = mod.calistir([kok], tavan_mb=500, yuklendi_fn=sd.yuklendi, evict_fn=sd.evict)
        finally:
            for ad, sahip in (("remove", os), ("unlink", os), ("rmdir", os), ("rmtree", shutil)):
                setattr(sahip, ad, asil[ad])
        s["Y1"] = (rc == 0 and "HUKUM=YESIL" in satir and " evict=1 " in satir and not bloklu(a)
                   and a in sd.cagri, satir)
        s["Y2"] = (b not in sd.cagri and bloklu(b) and " bekliyor=1 " in satir, satir)
        s["Y6"] = (silme["n"] == 0 and os.path.exists(a) and os.path.exists(b)
                   and os.path.getsize(a) == 64 * 1024, "silme_cagrisi=%d" % silme["n"])

        # ---- Y3: yuklenmemis 2 MB, tavan 1 MB -> KIRMIZI rc=1 ----
        kok3 = os.path.join(kok_ust, "y3", "PRUVO")
        c = os.path.join(kok3, "Pruvo", "c.bin")
        dolu_yaz(c, 2 * MB)
        satir, rc = mod.calistir([kok3], tavan_mb=1, yuklendi_fn=SahteDrive([]).yuklendi,
                                 evict_fn=SahteDrive([]).evict)
        s["Y3"] = (rc == 1 and "HUKUM=KIRMIZI" in satir and "yerel_sonra_mb=2" in satir, satir)

        # ---- Y4: kok yok -> OLCULEMEDI rc=2 (bos kok listesi de) ----
        satir, rc = mod.calistir([os.path.join(kok_ust, "yok")], yuklendi_fn=sd.yuklendi,
                                 evict_fn=sd.evict)
        satir2, rc2 = mod.calistir([], yuklendi_fn=sd.yuklendi, evict_fn=sd.evict)
        s["Y4"] = (rc == 2 and rc2 == 2 and "OLCULEMEDI" in satir and "YESIL" not in satir
                   and "YESIL" not in satir2, satir)

        # ---- Y5: yuklu ama evict hep basarisiz -> 3 deneme, hata=1, KIRMIZI ----
        kok5 = os.path.join(kok_ust, "y5", "PRUVO")
        e = os.path.join(kok5, "Pruvo", "e.stl")
        dolu_yaz(e, 64 * 1024)
        sd5 = SahteDrive(yuklu=[e], bozuk=[e])
        satir, rc = mod.calistir([kok5], tavan_mb=500, yuklendi_fn=sd5.yuklendi, evict_fn=sd5.evict)
        s["Y5"] = (rc == 1 and "HUKUM=KIRMIZI" in satir and " hata=1 " in satir
                   and sd5.cagri.count(e) == 3 and os.path.exists(e), satir)

        # ---- kuru: evict YAPILMAZ, sayilir ----
        kok7 = os.path.join(kok_ust, "y7", "PRUVO")
        g = os.path.join(kok7, "Pruvo", "g.stl")
        dolu_yaz(g, 64 * 1024)
        sd7 = SahteDrive(yuklu=[g])
        satir, rc = mod.calistir([kok7], kuru=True, yuklendi_fn=sd7.yuklendi, evict_fn=sd7.evict)
        s["Y7-kuru"] = (not sd7.cagri and bloklu(g) and " evict=1 " in satir
                        and satir.count("\n") == 0, satir)

        # ---- Y8: evict ZORUNLU (9 Eki 2026) - bayraksiz kosumda evict cagirilir ----
        kok8 = os.path.join(kok_ust, "y8", "PRUVO")
        h1 = os.path.join(kok8, "Pruvo", "h1.stl")
        h2 = os.path.join(kok8, "Pruvo", "h2.stl")
        dolu_yaz(h1, 64 * 1024)
        dolu_yaz(h2, 128 * 1024)
        sd8 = SahteDrive(yuklu=[h1, h2])  # 2 dosya yuklu → 2 evict beklenir
        satir, rc = mod.calistir([kok8], tavan_mb=500, yuklendi_fn=sd8.yuklendi,
                                 evict_fn=sd8.evict)
        # evict_fn 'kalan' listesiyle cagirilir, evict basariliysa liste kisalir;
        # 2 dosya icin toplam cagri sayisi 2 (tek denemede basarili) olur.
        s["Y8"] = (rc == 0 and "HUKUM=YESIL" in satir and " evict=2 " in satir
                   and sd8.cagri.count(h1) == 1 and sd8.cagri.count(h2) == 1, satir)

        # ---- Y9: evict 3x hata + kaynak SILINMEZ (Y5 ile ayni davranis, ayri sayaç) ----
        kok9 = os.path.join(kok_ust, "y9", "PRUVO")
        i = os.path.join(kok9, "Pruvo", "i.stl")
        dolu_yaz(i, 64 * 1024)
        sd9 = SahteDrive(yuklu=[i], bozuk=[i])
        satir, rc = mod.calistir([kok9], tavan_mb=500, yuklendi_fn=sd9.yuklendi,
                                 evict_fn=sd9.evict)
        s["Y9"] = (rc == 1 and "HUKUM=KIRMIZI" in satir and " hata=1 " in satir
                   and sd9.cagri.count(i) == 3 and os.path.exists(i)
                   and os.path.getsize(i) == 64 * 1024, satir)

        # ---- Y10 + Y11: kok turetme (sahte baglama; gercek Drive'a bakilmaz) ----
        bag = os.path.join(kok_ust, "y10", "GoogleDrive-x")
        pruvo = os.path.join(bag, "Ortak Drive'lar", "PRUVO", "Pruvo")
        surucu = os.path.join(bag, "Drive'\u0131m")
        arsiv = os.path.join(surucu, "AryA Ars\u0327iv", "pruvo")          # NFD yazim
        for d in (pruvo, arsiv, os.path.join(surucu, "AryA Ars\u0327iv", "faralya"),
                  os.path.join(surucu, "Kisisel", "pruvo"),
                  # 1 Oca 2027 denetimi: joker desenin yakaladigi benzer adlar
                  os.path.join(bag, "Drive'\u0131m (eski)", "AryA Ar\u015fiv", "pruvo"),
                  os.path.join(surucu, "AryA Ar\u015fiv2", "pruvo"),
                  os.path.join(bag, "Ortak Drive'lar", "AryA Ar\u015fiv", "pruvo")):
            os.makedirs(d)
        kokler = mod.kokleri_turet(pruvo=pruvo)
        s["Y10"] = (len(kokler) == 2 and os.path.samefile(kokler[0], os.path.dirname(pruvo))
                    and os.path.samefile(kokler[1], arsiv), "kok=%d" % len(kokler))
        pruvo11 = os.path.join(kok_ust, "y11", "GoogleDrive-x", "Ortak Drive'lar", "PRUVO", "Pruvo")
        os.makedirs(pruvo11)
        s["Y11"] = (mod.kokleri_turet(pruvo=pruvo11) == [os.path.dirname(pruvo11)], "arsiv yok")

        # ---- Y14: arsiv yolundaki sembolik bag izlenmez (hedef Drive DISINDA olabilir) ----
        pruvo14 = os.path.join(kok_ust, "y14", "GoogleDrive-x", "Ortak Drive'lar", "PRUVO", "Pruvo")
        ust14 = os.path.join(kok_ust, "y14", "GoogleDrive-x", "Drive'\u0131m", "AryA Ar\u015fiv")
        dis14 = os.path.join(kok_ust, "y14", "disarisi")
        for d in (pruvo14, ust14, dis14):
            os.makedirs(d)
        os.symlink(dis14, os.path.join(ust14, "pruvo"))
        kokler = mod.kokleri_turet(pruvo=pruvo14)
        s["Y14"] = (kokler == [os.path.dirname(pruvo14)], "kok=%d" % len(kokler))

        # ---- Y15: okunamayan alt dizin EKSIK SAYIM uretmez, OSError yukselir ----
        kok15 = os.path.join(kok_ust, "y15", "GoogleDrive-x", "Ortak Drive'lar", "PRUVO")
        kilitli = os.path.join(kok15, "Pruvo", "kilitli")
        dolu_yaz(os.path.join(kilitli, "k.bin"), 64 * 1024)
        os.chmod(kilitli, 0)
        try:
            satir, _ = mod.calistir([kok15], kuru=True, yuklendi_fn=sd.yuklendi, evict_fn=sd.evict)
            s["Y15"] = (False, "hata yukselmedi: " + satir)
        except PermissionError as h:
            s["Y15"] = (True, type(h).__name__)
        finally:
            os.chmod(kilitli, 0o700)

        # ---- Y12 + Y13: pay toplami = baglamanin TAMAMI; kok disi dosya SAYILIR, evict'e GITMEZ ----
        ortak = os.path.join(kok_ust, "y12", "GoogleDrive-x", "Ortak Drive'lar", "PRUVO")
        icerde = os.path.join(ortak, "Pruvo", "i.stl")
        disarda = os.path.join(kok_ust, "y12", "GoogleDrive-x", "Drive'\u0131m", "Kisisel", "k.bin")
        dolu_yaz(icerde, 2 * MB)
        dolu_yaz(disarda, 3 * MB)
        sd12 = SahteDrive(yuklu=[icerde, disarda])
        satir, rc = mod.calistir([ortak], tavan_mb=500, yuklendi_fn=sd12.yuklendi,
                                 evict_fn=sd12.evict, pay_tavan_mb=4)
        s["Y12"] = (rc == 0 and " pay_mb=3 " in satir and "HUKUM=YESIL" in satir
                    and sd12.cagri == [icerde] and bloklu(disarda), satir)
        satir, rc = mod.calistir([ortak], tavan_mb=500, yuklendi_fn=sd12.yuklendi,
                                 evict_fn=sd12.evict, pay_tavan_mb=1)
        s["Y13"] = (rc == 1 and "HUKUM=KIRMIZI" in satir and "yerel_sonra_mb=0" in satir
                    and bloklu(disarda), satir)
    finally:
        shutil.rmtree(kok_ust, ignore_errors=True)
    return s


def main():
    kaynak = open(ARAC, encoding="utf-8").read()
    toplam_rc = 0
    sonuc = vakalar(yukle(ARAC, "drive_tahliye_asil"))
    for v, (ok, ayr) in sorted(sonuc.items()):
        print("%s %s  %s" % ("GECTI " if ok else "KALDI ", v, ayr))
        if not ok:
            toplam_rc = 1

    gecici = tempfile.mkdtemp(prefix="drive-tahliye-mutant-")
    try:
        for ad, hedef, capa, yama in MUTANTLAR:
            if kaynak.count(capa) != 1:
                print("MUTANT %s CAPA_YOK (sayi=%d) — kaynak degisti, mutant bayat" % (ad, kaynak.count(capa)))
                toplam_rc = 1
                continue
            yol = os.path.join(gecici, ad + ".py")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kaynak.replace(capa, yama))
            ms = vakalar(yukle(yol, "drive_tahliye_" + ad.replace("-", "_")))
            olduruldu = not ms[hedef][0]
            print("MUTANT %s -> %s %s" % (ad, hedef, "KIRMIZI (olduruldu)" if olduruldu else "YESIL (SAG KALDI)"))
            if not olduruldu:
                toplam_rc = 1
    finally:
        shutil.rmtree(gecici, ignore_errors=True)

    print("DRIVE_TAHLIYE_TEST vaka=%d gecti=%d mutant=%d HUKUM=%s" % (
        len(sonuc), sum(1 for ok, _ in sonuc.values() if ok), len(MUTANTLAR),
        "YESIL" if toplam_rc == 0 else "KIRMIZI"))
    return toplam_rc


if __name__ == "__main__":
    sys.exit(main())
