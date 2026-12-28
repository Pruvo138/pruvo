#!/usr/bin/env python3
"""okan-muaf-test.py — Okan 3 Ara 2026 ADLI muafiyetinin kabul testi (agsiz, repo yazmaz).

Kapsam: tools/okan_muaf.py (liste yukleyici) + tools/uyum-yil-kaynak-kapisi.py (geri yuklenen
kimligin yillari) + tools/denetim-kapisi.py (auto_sil/dedup
ayirma) + tools/ata-lisans-kapisi.py (hukum etiketleme). Her iddia ONCE-KIRMIZI fikstur
ister: muafiyet YOKKEN ayni kayit kapidan KIRMIZI cikmali, aksi halde "muaf" iddiasi bos.
Mutantlar (en az 3): her biri bataryayi KIRMIZI yakmali (olu test nobeti).

Kosum: python3 tools/okan-muaf-test.py   ->  SONUC: VAKA=<n> DUSEN=0 · MUTANT=<m>/<m> OLDU
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)


def _yukle(dosya, ad):
    spec = importlib.util.spec_from_file_location(ad, os.path.join(TOOLS, dosya))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


OM = _yukle("okan_muaf.py", "okan_muaf_t")
DK = _yukle("denetim-kapisi.py", "denetim_kapisi_t")
AL = _yukle("ata-lisans-kapisi.py", "ata_lisans_t")
YK = _yukle("uyum-yil-kaynak-kapisi.py", "yil_kapisi_t")

OLCU = "\n\nYaklaşık dış ölçüler: 40 × 30 × 20 mm."


def _urun(uid, baslik="Ayna Tutucu Klips", fiyat="250 TL", aciklama=None):
    return {"id": uid, "kategori": "Otomobil", "baslik": baslik,
            "aciklama": (aciklama or "Ayna gövdesine takılan tutucu klips.") + OLCU,
            "fiyat": fiyat, "marka": [], "uyum": [],
            "gorseller": ["https://media.pruvo3d.com/urunler/%s-1.jpg" % uid]}


def batarya(dk, al, yk=None):
    """Iddia listesi [(ad, bool, detay)]."""
    yk = yk or YK
    r = []

    def ol(ad, kosul, detay=""):
        r.append((ad, bool(kosul), detay))

    # ── denetim: lisans kaydi YOK -> auto_sil (fail-closed) — once-kirmizi ──────────
    urunler = [_urun("muaf-a"), _urun("liste-disi-b", baslik="Kapı Kolu Yayı"),
               _urun("muaf-c", baslik="Bardak Tutucu Ara Parça", fiyat="50 TL")]
    yeni = {"muaf-a", "liste-disi-b", "muaf-c"}
    once = dk.denetle(urunler, yeni, set(), {}, muaf=frozenset())
    sil_once = {a["id"] for a in once["auto_sil"]}
    ol("D0 ONCE-KIRMIZI: muafiyetsiz muaf-a + liste-disi-b auto_sil'de",
       {"muaf-a", "liste-disi-b"} <= sil_once, sorted(sil_once))
    sonra = dk.denetle(urunler, yeni, set(), {}, muaf=frozenset({"muaf-a", "muaf-c"}))
    sil_sonra = {a["id"] for a in sonra["auto_sil"]}
    muaf_ids = {a["id"] for a in sonra.get("okan_muaf") or ()}
    ol("D1 muaf-a auto_sil'den CIKTI, _sil_ids'te YOK",
       "muaf-a" not in sil_sonra and "muaf-a" not in sonra["_sil_ids"], sorted(sil_sonra))
    ol("D2 muaf-a okan_muaf kovasinda GORUNUR (dayanakli)",
       "muaf-a" in muaf_ids and all(a.get("dayanak") for a in sonra["okan_muaf"]),
       sonra.get("okan_muaf"))
    ol("D3 LISTE DISI liste-disi-b aynen auto_sil (kapi gevsemedi)",
       "liste-disi-b" in sil_sonra and "liste-disi-b" in sonra["_sil_ids"], sorted(sil_sonra))
    ihlal_c = [i for i in sonra["ihlal"] if i["id"] == "muaf-c" and i["kapi"] == "fiyat"]
    ol("D4 muaf kimligin IHLAL'i (fiyat tabani) MUAF DEGIL", bool(ihlal_c), sonra["ihlal"])

    # ── denetim: gorselsiz — Okan 3 Ara penceresi ("5'ini de yayinla"), DAR liste ──────
    gs = [dict(_urun("gs-muaf", baslik="Yağ Hunisi"), gorseller=[]),
          dict(_urun("gs-disi", baslik="Tutuş Klipsi"), gorseller=[]),
          dict(_urun("gs-fiyat", baslik="Tablet Tutucu", fiyat="50 TL"), gorseller=[])]
    gy = {"gs-muaf", "gs-disi", "gs-fiyat"}
    kayg = {u: {"tur": "satin-alma"} for u in gy}
    g0 = dk.denetle(gs, gy, set(), kayg, muaf=frozenset(gy), gorselsiz_muaf=frozenset())
    g0_ids = {i["id"] for i in g0["ihlal"] if i["kapi"] == "gorselsiz"}
    ol("S0 ONCE-KIRMIZI: dar liste bosken 3/3 gorselsiz IHLAL", g0_ids == gy, g0["ihlal"])
    g1 = dk.denetle(gs, gy, set(), kayg, muaf=frozenset(gy),
                    gorselsiz_muaf=frozenset({"gs-muaf", "gs-fiyat"}))
    g1_gs = {i["id"] for i in g1["ihlal"] if i["kapi"] == "gorselsiz"}
    ol("S1 dar listedeki gs-muaf gorselsiz IHLAL'den cikti + okan_muaf'ta gorunur",
       "gs-muaf" not in g1_gs and any(a["id"] == "gs-muaf" and a["kapi"] == "gorselsiz"
                                      for a in g1["okan_muaf"]), g1["ihlal"])
    ol("S2 dar liste DISI gs-disi aynen gorselsiz IHLAL (614'te olsa bile)",
       "gs-disi" in g1_gs, g1["ihlal"])
    ol("S3 dar listedeki kimligin FIYAT ihlali MUAF DEGIL",
       any(i["id"] == "gs-fiyat" and i["kapi"] == "fiyat" for i in g1["ihlal"]), g1["ihlal"])

    # ── denetim: olcu — Okan 28 Ara "Ölçüsüz ekle", DAR liste, YALNIZ olcu ekseni ──────
    ou = [_urun("os-muaf", baslik="Burç"), _urun("os-disi", baslik="Tapa"),
          _urun("os-fiyat", baslik="Kapak", fiyat="50 TL"), _urun("os-lisans", baslik="Mandal")]
    for u in ou:
        u["aciklama"] = u["aciklama"].replace(OLCU, "")
    oy = {u["id"] for u in ou}
    kayo = {u: {"tur": "ucretsiz-cc", "kaynak": "Printables", "lisans": "CC0",
                "link": "https://www.printables.com/model/1-x"} for u in oy - {"os-lisans"}}
    o0 = dk.denetle(ou, oy, set(), kayo, muaf=frozenset(), olcusuz_muaf=frozenset())
    o0_ids = {a["id"] for a in o0["auto_sil"] if a["kapi"] == "olcu"}
    ol("O0 ONCE-KIRMIZI: liste bosken 4/4 olcu auto_sil", o0_ids == oy, o0["auto_sil"])
    o1 = dk.denetle(ou, oy, set(), kayo, muaf=frozenset(),
                    olcusuz_muaf=frozenset({"os-muaf", "os-fiyat", "os-lisans"}))
    ol("O1 listedeki os-muaf silinmez + okan_muaf'ta dayanakli GORUNUR",
       "os-muaf" not in o1["_sil_ids"] and any(
           a["id"] == "os-muaf" and a["kapi"] == "olcu" and "28 Ara" in a["dayanak"]
           for a in o1["okan_muaf"]), o1["auto_sil"])
    ol("O2 LISTE DISI os-disi aynen silme adayi", "os-disi" in o1["_sil_ids"], o1["_sil_ids"])
    ol("O3 listedeki kimligin FIYAT ihlali MUAF DEGIL",
       any(i["id"] == "os-fiyat" and i["kapi"] == "fiyat" for i in o1["ihlal"]), o1["ihlal"])
    ol("O4 listedeki kimligin LISANS kusuru MUAF DEGIL (lisans kaydi yok -> silme adayi)",
       "os-lisans" in o1["_sil_ids"], o1["_sil_ids"])

    # ── denetim: dedup — muaf yeni urun + katalogdaki MEVCUT ikiz -> hicbiri silinmez ──
    kay = {"muaf-d": {"tur": "satin-alma"}, "eski-e": {"tur": "satin-alma"},
           "yeni-f": {"tur": "satin-alma"}, "eski-g": {"tur": "satin-alma"}}
    ortak = "Ayna kapağı iç bağlantı parçası, orijinal mekanizmaya doğrudan takılır."
    ikiz = [_urun("muaf-d", baslik="Ayna Kapağı Bağlantı Parçası", aciklama=ortak),
            _urun("eski-e", baslik="Ayna Kapağı Bağlantı Parçası", aciklama=ortak),
            _urun("yeni-f", baslik="Kapı Menteşe Burcu", aciklama="Menteşe burcu, aynen."),
            _urun("eski-g", baslik="Kapı Menteşe Burcu", aciklama="Menteşe burcu, aynen.")]
    d_once = dk.denetle(ikiz, {"muaf-d", "yeni-f"}, {"eski-e", "eski-g"}, kay,
                        muaf=frozenset())
    d_once_sil = set(d_once["_sil_ids"])
    ol("D5 ONCE-KIRMIZI: muafiyetsiz iki ikiz grubu da silme uretir",
       len(d_once["dedup"]) == 2 and bool(d_once_sil & {"muaf-d", "eski-e"})
       and bool(d_once_sil & {"yeni-f", "eski-g"}), (d_once["dedup"], sorted(d_once_sil)))
    d_sonra = dk.denetle(ikiz, {"muaf-d", "yeni-f"}, {"eski-e", "eski-g"}, kay,
                         muaf=frozenset({"muaf-d"}))
    d_sil = set(d_sonra["_sil_ids"])
    ol("D6 muaf kimligin ikiz grubunda HICBIR uye silinmez (mevcut eski-e de)",
       not (d_sil & {"muaf-d", "eski-e"}), sorted(d_sil))
    ol("D7 o grup eskalasyona (mimar) duser",
       any(e.get("kapi") == "dedup-okan-muaf" for e in d_sonra["eskalasyon"]),
       d_sonra["eskalasyon"])
    ol("D8 LISTE DISI ikiz grubu aynen silme uretir",
       bool(d_sil & {"yeni-f", "eski-g"}), sorted(d_sil))

    # ── ata-lisans: turev detayi YOK -> COZULEMEDI-KALICI (rc 1) — once-kirmizi ────────
    tmp = tempfile.mkdtemp(prefix="okan-muaf-test-")
    try:
        fx = os.path.join(tmp, "fx.json")
        with open(fx, "w", encoding="utf-8") as f:
            json.dump({"kayitlar": {"muaf-a": {}, "liste-disi-b": {}},
                       "detaylar": {"muaf-a": None, "liste-disi-b": None}}, f)
        bos = al.sentetik_defter([])
        s0, _ = al.fikstur_kosum(fx, defter=bos, muaf=frozenset())
        s0a = [s for s in s0 if s["urun"] == "muaf-a"]
        ol("A0 ONCE-KIRMIZI: muafiyetsiz muaf-a IHLAL kumesinde + rc 1",
           s0a and all(s["durum"] in al.IHLAL_DURUMLARI for s in s0a)
           and al.cikis_kodu(s0) == 1, s0a)
        s1, _ = al.fikstur_kosum(fx, defter=bos, muaf=frozenset({"muaf-a"}))
        s1a = [s for s in s1 if s["urun"] == "muaf-a"]
        s1b = [s for s in s1 if s["urun"] == "liste-disi-b"]
        ol("A1 muaf-a MUAF-OKAN-3ARA + asil hukum GORUNUR",
           s1a and all(s["durum"] == al.DURUM_OKAN_MUAF
                       and s.get("asil_durum") in al.IHLAL_DURUMLARI for s in s1a), s1a)
        ol("A2 LISTE DISI liste-disi-b aynen IHLAL, toplam rc 1",
           s1b and all(s["durum"] in al.IHLAL_DURUMLARI for s in s1b)
           and al.cikis_kodu(s1) == 1, s1b)
        s2, _ = al.fikstur_kosum(fx, defter=bos, muaf=frozenset({"muaf-a", "liste-disi-b"}))
        ol("A3 tum kimlikler muafsa rc 0 (muaf rc'ye girmez)", al.cikis_kodu(s2) == 0, s2)
        ol("A4 MUAF durumu IHLAL/OLCULEMEDI kumelerinde DEGIL",
           al.DURUM_OKAN_MUAF not in al.IHLAL_DURUMLARI
           and al.DURUM_OKAN_MUAF not in al.OLCULEMEDI_DURUMLARI)

        # ── yil kapisi: geri yuklenen (tabanda YOK) listeli kimlik muaf; tabanda VAR ise
        #    sonradan eklenen yil MUAF DEGIL; liste disi aynen KAYNAKSIZ ──────────────
        ks = [("muaf-a", "2005"), ("muaf-taban", "2011"), ("liste-disi-b", "2019")]
        k0, m0 = yk.okan_muaf_ayir(ks, frozenset(), {"muaf-taban"})
        ol("Y0 ONCE-KIRMIZI: muafiyetsiz 3/3 KAYNAKSIZ", len(k0) == 3 and not m0, k0)
        k1, m1 = yk.okan_muaf_ayir(ks, frozenset({"muaf-a", "muaf-taban"}), {"muaf-taban"})
        ol("Y1 geri yuklenen muaf-a MUAF (gorunur kova)", m1 == [("muaf-a", "2005")], m1)
        ol("Y2 tabanda VAR olan listeli kimlige yeni yil MUAF DEGIL",
           ("muaf-taban", "2011") in k1, k1)
        ol("Y3 LISTE DISI aynen KAYNAKSIZ", ("liste-disi-b", "2019") in k1, k1)

        # ── liste yukleyici ──────────────────────────────────────────────────────────
        ol("L1 dosya YOK -> bos muafiyet (daha siki)",
           OM.idler(os.path.join(tmp, "yok.json")) == frozenset())
        bozuklar = ({"idler": []}, {"idler": [""]}, {"idler": "a"}, ["a"], {"idler": [1]})
        hepsi = True
        for i, v in enumerate(bozuklar):
            y = os.path.join(tmp, "b%d.json" % i)
            with open(y, "w", encoding="utf-8") as f:
                json.dump(v, f)
            try:
                OM.idler(y)
                hepsi = False
            except ValueError:
                pass
        ol("L2 bozuk liste -> ValueError (sessiz-bos muafiyet yok, 5/5)", hepsi)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return r


def gercek_liste():
    r = []
    v = json.load(open(OM.YOL, encoding="utf-8"))
    ids = OM.idler()
    r.append(("G1 gercek liste 614 benzersiz kimlik", len(ids) == 614 == len(v["idler"]),
              len(ids)))
    haric = {"mini-r50-r52-r53-telsiz-tutucu-konsol",
             "jeep-wrangler-jk-telefon-tablet-kamera-tutucu"}
    r.append(("G2 Okan onayli 2 kimlik (4bea1533c) listede YOK", not (ids & haric), ""))
    r.append(("G3 dayanak metni Okan 3 Ara emrini adlandirir",
              "Okan 3 Ara 2026" in str(v.get("dayanak")), ""))
    gsz = OM.gorselsiz_idler()
    r.append(("G4 gorselsiz dar liste 3 kimlik, 614'un alt kumesi, penceresi adli",
              len(gsz) == 3 and gsz <= ids and "5ini de yayinla" in str(v.get("gorselsiz_dayanak")),
              sorted(gsz)))
    ov = json.load(open(OM.OLCUSUZ_YOL, encoding="utf-8"))
    oids = OM.olcusuz_idler()
    r.append(("G6 olcusuz listesi 28 benzersiz kimlik, dayanagi Okan 28 Ara, 614'ten ayri",
              len(oids) == 28 == len(ov["idler"]) and not (oids & ids)
              and "Okan 28 Ara 2026" in str(ov.get("dayanak")), len(oids)))
    tmp = tempfile.mkdtemp(prefix="okan-muaf-g5-")
    try:
        y = os.path.join(tmp, "l.json")
        with open(y, "w", encoding="utf-8") as f:
            json.dump({"idler": ["a"], "gorselsiz_idler": ["a", "disarida"]}, f)
        try:
            OM.gorselsiz_idler(y)
            g5 = False
        except ValueError:
            g5 = True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    r.append(("G5 614 disindaki kimlige gorselsiz muafiyeti -> ValueError", g5, ""))
    return r


def mutant_kos(ad, yama):
    """yama(dk, al) -> geri_al(). Batarya en az bir iddiada DUSMELI."""
    geri = yama(DK, AL)
    try:
        sonuc = batarya(DK, AL)
    except Exception as e:                      # coken mutant da OLDU sayilir
        return True, "%s: coktu (%s)" % (ad, e)
    finally:
        geri()
    dusen = [a for a, ok, _ in sonuc if not ok]
    return bool(dusen), "%s: dusen=%s" % (ad, dusen[:3])


def _m_hic_ayirma(dk, al):
    eski = dk.okan_muaf_ayir
    dk.okan_muaf_ayir = lambda a, d, e, m: (a, d, [s for x in d for s in x["sil"]], [])
    return lambda: setattr(dk, "okan_muaf_ayir", eski)


def _m_herkesi_ayir(dk, al):
    eski = dk.okan_muaf_ayir
    dk.okan_muaf_ayir = lambda a, d, e, m: eski(a, d, e, frozenset(
        [x["id"] for x in a] + [x.get("tut") for x in d]
        + [s for x in d for s in x.get("sil", [])]))
    return lambda: setattr(dk, "okan_muaf_ayir", eski)


def _m_ata_herkes_muaf(dk, al):
    eski = al.okan_muaf_uygula
    al.okan_muaf_uygula = lambda s, m: eski(s, frozenset(x.get("urun") for x in s))
    return lambda: setattr(al, "okan_muaf_uygula", eski)


def _m_ata_muaf_ihlalde(dk, al):
    eski = al.IHLAL_DURUMLARI
    al.IHLAL_DURUMLARI = eski + (al.DURUM_OKAN_MUAF,)
    return lambda: setattr(al, "IHLAL_DURUMLARI", eski)


def _m_dedup_yalniz_sili_kontrol(dk, al):
    # grubun yalniz `sil` tarafina bakan (tut'u muaf olan grubu kaciran) zayif surum
    eski = dk.okan_muaf_ayir

    def zayif(a, d, e, m):
        kalan_a, _, _, om = eski(a, [], e, m)
        dk_kalan = [x for x in d if not (set(x.get("sil") or ()) & m)]
        return kalan_a, dk_kalan, [s for x in dk_kalan for s in x["sil"]], om
    dk.okan_muaf_ayir = zayif
    return lambda: setattr(dk, "okan_muaf_ayir", eski)


def _m_yil_taban_bakmaz(dk, al):
    # tabanda VAR olan listeli kimligi de muaf sayan (sonraki partilere delik acan) surum
    eski = YK.okan_muaf_ayir
    YK.okan_muaf_ayir = lambda k, m, t: eski(k, m, frozenset())
    return lambda: setattr(YK, "okan_muaf_ayir", eski)


def _m_gorselsiz_her_ihlal(dk, al):
    # dar listedeki kimligin TUM ihlallerini (fiyat dahil) yutan genis surum
    eski = dk.denetle

    def genis(u, y, h, k, muaf=None, gorselsiz_muaf=None, olcusuz_muaf=None):
        r = eski(u, y, h, k, muaf=muaf, gorselsiz_muaf=gorselsiz_muaf,
                 olcusuz_muaf=olcusuz_muaf)
        if gorselsiz_muaf:
            r["ihlal"] = [i for i in r["ihlal"] if i["id"] not in gorselsiz_muaf]
        return r
    dk.denetle = genis
    return lambda: setattr(dk, "denetle", eski)


def _m_gorselsiz_liste_disi(dk, al):
    # dar listeyi yok sayip 614'un tamamini gorselsiz muaf sayan surum
    eski = dk.denetle

    def genis(u, y, h, k, muaf=None, gorselsiz_muaf=None, olcusuz_muaf=None):
        return eski(u, y, h, k, muaf=muaf, olcusuz_muaf=olcusuz_muaf,
                    gorselsiz_muaf=(muaf if gorselsiz_muaf is not None else None))
    dk.denetle = genis
    return lambda: setattr(dk, "denetle", eski)


def _m_olcusuz_herkes(dk, al):
    # olcu eksenini listeye bakmadan herkese kapatan surum
    eski = dk.kapi_olcu
    dk.kapi_olcu = lambda u, k: (None, "")
    return lambda: setattr(dk, "kapi_olcu", eski)


def _m_olcusuz_tum_silme(dk, al):
    # olcusuz listesini 3 Ara listesi gibi TUM silme eksenlerine tasiran surum
    eski = dk.denetle

    def genis(u, y, h, k, muaf=None, gorselsiz_muaf=None, olcusuz_muaf=None):
        return eski(u, y, h, k, muaf=frozenset(muaf or ()) | frozenset(olcusuz_muaf or ()),
                    gorselsiz_muaf=gorselsiz_muaf, olcusuz_muaf=olcusuz_muaf)
    dk.denetle = genis
    return lambda: setattr(dk, "denetle", eski)


MUTANTLAR = (("M9 olcu ekseni herkese kapanir", _m_olcusuz_herkes),
             ("M10 olcusuz listesi tum silme eksenlerine tasar", _m_olcusuz_tum_silme),
             ("M7 gorselsiz muafiyeti her ihlali yutar", _m_gorselsiz_her_ihlal),
             ("M8 gorselsiz muafiyeti dar liste disina tasar", _m_gorselsiz_liste_disi),
             ("M6 yil kapisi tabana bakmaz", _m_yil_taban_bakmaz),
             ("M1 denetim muafiyeti hic uygulanmaz", _m_hic_ayirma),
             ("M2 denetim herkesi muaf sayar", _m_herkesi_ayir),
             ("M3 ata-lisans herkesi muaf sayar", _m_ata_herkes_muaf),
             ("M4 MUAF durumu ihlal sayilir", _m_ata_muaf_ihlalde),
             ("M5 dedup yalniz sil tarafina bakar", _m_dedup_yalniz_sili_kontrol))


def main():
    sonuc = batarya(DK, AL) + gercek_liste()
    for ad, ok, detay in sonuc:
        print(("  OK   " if ok else "  HATA ") + ad + ("" if ok else "  " + str(detay)[:400]))
    dusen = [a for a, ok, _ in sonuc if not ok]
    olen = 0
    for ad, fn in MUTANTLAR:
        oldu, satir = mutant_kos(ad, fn)
        olen += oldu
        print("  MUTANT %s %s" % ("OLDU " if oldu else "YASADI", satir))
    print("SONUC: VAKA=%d DUSEN=%d · MUTANT=%d/%d OLDU"
          % (len(sonuc), len(dusen), olen, len(MUTANTLAR)))
    return 0 if not dusen and olen == len(MUTANTLAR) else 1


if __name__ == "__main__":
    sys.exit(main())
