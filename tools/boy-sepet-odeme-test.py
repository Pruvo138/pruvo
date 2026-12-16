#!/usr/bin/env python3
"""BOY/VARYANT URUNLERI — SAYFA -> SEPET -> /baslat -> WORKER uctan uca (tum katalog).

    python3 tools/boy-sepet-odeme-test.py

NEDEN (17 Ara 2026 canli satis kirigi): Sol/Sag (ve S/M/L) seceneginin ODEMEYE ULASMADIGI
14 Agu'dan 17 Ara'ya kadar fark edilmedi; kirik tek bir halkadaydi (index.html /baslat
kalemi boy_etiket'i dusuruyordu) ama zincirin hicbir halkasi TUM boy urunleri uzerinde
olculmuyordu. Okan: "bundan sonra eklenecek varyasyonlu urunler icin de duzelt" — bu test
urunler.json'daki HER boy_secenekleri urununu (sayi SABIT YAZILMAZ, her kosumda sayilir) ve
HER etiketini zincirin uc halkasindan gecirir. Yeni bir boylu urun eklendiginde kendiliginden
kapsama girer.

HALKALAR (kod kopyalanmaz; her halka GERCEK kodu kosturur):
  H1 SAYFA  — build.render_product ile uretilen GERCEK urun sayfasinin KENDI JS'i node:vm'de
              (tools/sepet-secim-kapisi.py kosucusu) kosar: etiket secilip renk secilince
              sepete eklenen satir boy_etiket = secilen etiket; secim YOKKEN ekleme olmaz ve
              gorunur "boy" uyarisi cikar.
  H2 ODEME  — H1'in YAZDIGI satirlarin hepsi tek sepette index.html odeme dugmesinden
              gecirilir (shop/test/sepet-panel.js --boy-satirlari): /baslat govdesindeki her
              kalem kendi boy_etiket'ini tasir.
  H3 WORKER — ayni satirlar shop Worker'in /fiyat ucuna (sepetiFiyatla — /baslat ile AYNI
              fonksiyon) D1 KANONIK boy metniyle (d1-sync boy_secenekleri_metin) verilir:
              200 + sunucu birim kurusu == sayfanin gosterdigi birim kurus + satir
              boy_etiket'i tasir (uretime giden bilgi).

CIKIS: 0 yesil · 1 kirmizi · 2 olculemedi (node yok / katalogda boylu urun yok).
Depoya YAZMAZ (gecici dizinler silinir).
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

import build  # noqa: E402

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


SSK = modul_yukle("sepet_secim_kapisi_boy", os.path.join(TOOLS, "sepet-secim-kapisi.py"))
BSK = modul_yukle("boy_secenekleri_kabul_boy", os.path.join(TOOLS, "boy-secenekleri-kabul.py"))
D1 = modul_yukle("d1_sync_boy_odeme", os.path.join(TOOLS, "d1-sync.py"))

# H3 kosucusu: Worker'in GERCEK fetch'i, D1 sahtesi canli katalogdan kurulan satirlarla.
WORKER_BETIK = r'''
import worker from "./index.js";
import fs from "node:fs";
console.log = () => {};   // Worker teshis loglari stdout'u (JSON cikti) kirletmesin
const g = JSON.parse(fs.readFileSync(process.env.PRUVO_BOY_GIRDI, "utf8"));
const ix = new Map(g.urunler.map((u) => [u.id, u]));
const KATALOG = {prepare(sql) {
  const secilen = ((/SELECT ([^]*?) FROM /.exec(sql) || [])[1] || "")
    .split(",").map((x) => x.trim()).filter(Boolean);
  return {bind(...idler) { return {async all() {
    const results = [];
    for (const id of idler) {
      const u = ix.get(id); if (!u) continue;
      const out = {}; for (const c of secilen) { if (c in u) out[c] = u[c]; }
      results.push(out);
    }
    return {results};
  }, async first() { return null; }, async run() { return {}; }}; }};
}};
const sonuc = [];
let ip = 1;
for (const k of g.satirlar) {
  const r = await worker.fetch(new Request("https://pruvo3d.com/api/shop/fiyat", {method:"POST",
    headers:{"Content-Type":"application/json", "CF-Connecting-IP":"10.9." + (ip >> 8) + "." + (ip++ & 255)},
    body:JSON.stringify({sepet:[{id:k.id, malzeme:k.malzeme, renk:k.renk, renk_ozel:k.renk_ozel || "",
      boy_etiket:k.boy_etiket, adet:1}]})}),
    {SITE_URL:"https://pruvo3d.com", KATALOG, FIYAT_RATE_LIMIT:{async limit(){return {success:true};}}},
    {waitUntil(){}});
  const govde = await r.json();
  const s = (govde.satirlar || [])[0] || {};
  sonuc.push({id:k.id, etiket:k.boy_etiket, kod:r.status, hata:govde.hata || null,
              birim:s.birim_kurus, boy_etiket:s.boy_etiket});
}
process.stdout.write(JSON.stringify(sonuc));
'''


def d1_satiri(p):
    """Worker'in okudugu D1 satiri — kolonlar d1-sync satir_sql ile AYNI kaynaktan."""
    return {
        "id": p["id"], "baslik": p.get("baslik", ""), "kategori": p.get("kategori", ""),
        "fiyat": p.get("fiyat", ""), "parametrik": 1 if p.get("parametrik") else 0,
        "gorsel": (p.get("gorseller") or [""])[0],
        "konfigur": json.dumps(p["konfigur"], ensure_ascii=False) if p.get("konfigur") else "",
        "tur": p.get("tur") or "",
        "boy_secenekleri": D1.boy_secenekleri_metin(p),
    }


def main():
    if not shutil.which("node"):
        print("BOY_ODEME=OLCULEMEDI sebep=node-yok")
        return 2
    with open(os.path.join(ROOT, "urunler.json"), encoding="utf-8") as f:
        tum = json.load(f)
    boylu = [p for p in tum if p.get("boy_secenekleri")]
    if not boylu:
        print("BOY_ODEME=OLCULEMEDI sebep=katalogda-boylu-urun-yok")
        return 2
    print("BOY URUNLERI UCTAN UCA (%d urun, sayi katalogdan)" % len(boylu))

    gecici = tempfile.mkdtemp(prefix="boy-odeme-")
    satirlar, istemci_birim = [], {}
    try:
        fikstur = [{"id": p["id"]} for p in boylu]
        sayfalar, hata = SSK.sayfalari_uret(gecici, fiksturler=fikstur)
        if sayfalar is None:
            kontrol(False, "sayfalar uretilemedi: %s" % hata)
            return 1

        print("\nH1 SAYFA — urun sayfasinin kendi JS'i (node:vm)")
        h1_hata_once = len(HATALAR)
        for p in boylu:
            etiketler = [s["etiket"] for s in p["boy_secenekleri"]]
            # secimsiz: ekleme YOK + gorunur 'boy' uyarisi
            os.environ["PRUVO_BOY_ETIKET"] = ""
            veri, h = SSK.node_kos(gecici, sayfalar[p["id"]])
            if veri is None:
                kontrol(False, "%s: kosucu dustu: %s" % (p["id"], h))
                continue
            if veri.get("scriptHatalari"):
                kontrol(False, "%s: sayfa scripti hata basti: %s" % (p["id"], veri["scriptHatalari"]))
            bos = [x for a in ("c1", "c1b", "c3") for x in ((veri["adimlar"].get(a) or {}).get("sepet") or [])]
            if bos:
                kontrol(False, "%s: boy SECILMEDEN sepete eklendi (%d satir)" % (p["id"], len(bos)))
            for etiket in etiketler:
                os.environ["PRUVO_BOY_ETIKET"] = etiket
                veri, h = SSK.node_kos(gecici, sayfalar[p["id"]])
                if veri is None:
                    kontrol(False, "%s/%s: kosucu dustu: %s" % (p["id"], etiket, h))
                    continue
                a = veri["adimlar"]
                satir = ((a.get("c1") or {}).get("sepet") or [None])[0] or \
                        (((a.get("c1b") or {}).get("sepet")) or [None])[0]
                if not satir:
                    kontrol(False, "%s/%s: etiket SECILIYKEN sepete eklenmedi" % (p["id"], etiket))
                    continue
                if satir.get("boy_etiket") != etiket:
                    kontrol(False, "%s/%s: satir boy_etiket=%r" % (p["id"], etiket, satir.get("boy_etiket")))
                    continue
                satirlar.append(satir)
                istemci_birim[(p["id"], etiket)] = veri.get("istemciBirim")
        os.environ.pop("PRUVO_BOY_ETIKET", None)
        toplam_etiket = sum(len(p["boy_secenekleri"]) for p in boylu)
        kontrol(len(HATALAR) == h1_hata_once and len(satirlar) == toplam_etiket,
                "H1 her urun x her etiket: satir boy_etiket'i tasiyor (%d/%d satir); secimsiz "
                "eklemede sepet BOS (%d urun)" % (len(satirlar), toplam_etiket, len(boylu)))

        print("\nH2 ODEME — index.html odeme dugmesi /baslat govdesi")
        girdi = os.path.join(gecici, "boy-satirlari.json")
        with open(girdi, "w", encoding="utf-8") as f:
            json.dump({"satirlar": satirlar, "urunler": boylu}, f, ensure_ascii=False)
        r = subprocess.run(["node", os.path.join(ROOT, "shop", "test", "sepet-panel.js"),
                            "--boy-satirlari", girdi], capture_output=True, text=True, timeout=120)
        son = [s for s in r.stdout.splitlines() if s.strip()][-3:]
        for s in son:
            print("    " + s)
        kontrol(r.returncode == 0, "H2 /baslat govdesi %d kalemin hepsinde boy_etiket tasiyor (rc=%d)"
                % (len(satirlar), r.returncode))

        print("\nH3 WORKER — /fiyat (sepetiFiyatla) D1 kanonik boy metniyle")
        wgirdi = os.path.join(gecici, "worker-girdi.json")
        with open(wgirdi, "w", encoding="utf-8") as f:
            json.dump({"urunler": [d1_satiri(p) for p in boylu], "satirlar": satirlar}, f,
                      ensure_ascii=False)
        os.environ["PRUVO_BOY_GIRDI"] = wgirdi
        try:
            cikti = BSK.worker_kos(WORKER_BETIK)
        finally:
            os.environ.pop("PRUVO_BOY_GIRDI", None)
        sonuc = json.loads(cikti)
        bozuk = []
        for s in sonuc:
            ib = istemci_birim.get((s["id"], s["etiket"]))
            # .get: alan Worker cevabinda HIC yoksa (17 Ara oncesi) KeyError degil KIRMIZI.
            if s.get("kod") != 200 or s.get("boy_etiket") != s["etiket"] or s.get("birim") != ib:
                bozuk.append("%s/%s kod=%s hata=%s birim=%s istemci=%s boy=%r"
                             % (s["id"], s["etiket"], s.get("kod"), s.get("hata"),
                                s.get("birim"), ib, s.get("boy_etiket")))
        for b in bozuk[:10]:
            print("    ❌ " + b)
        kontrol(len(sonuc) == len(satirlar) and not bozuk,
                "H3 Worker her satiri 200 + istemciyle AYNI birim kurus + boy_etiket ile "
                "fiyatladi (%d/%d)" % (len(sonuc) - len(bozuk), len(satirlar)))
    finally:
        shutil.rmtree(gecici, ignore_errors=True)

    rc = 1 if HATALAR else 0
    print("\nBOY_ODEME urun=%d etiket=%d H1=%s H2=%s H3=%s RC=%d"
          % (len(boylu), sum(len(p["boy_secenekleri"]) for p in boylu),
             "YESIL" if not [h for h in HATALAR if "H1" in h or "/" in h] else "KIRMIZI",
             "YESIL" if not [h for h in HATALAR if h.startswith("H2")] else "KIRMIZI",
             "YESIL" if not [h for h in HATALAR if h.startswith("H3")] else "KIRMIZI", rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
