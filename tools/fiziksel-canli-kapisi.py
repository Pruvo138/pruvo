#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FIZIKSEL CANLI KAPISI — hazir ticari malda "canli worker NE TAHSIL EDER" olcumu.

NEDEN VAR (olculmus korluk, 1 Agu):
  Canli shop worker paketi BAYAT kaldi (30 Tem 20:30 – 1 Agu 01:58 penceresi). Bedeli PARA:
  `tur == "fiziksel"` olan 676 hazir ticari malda malzeme/renk carpani HALA uygulaniyordu.
  Bayat bir localStorage sepet satiri (ASA + "Diger") liste fiyatinin 1,840 katini tahsil
  ediyordu — 16.400 TL'lik bir termostat muhafazasi icin canli uc 30.176,00 TL dondu.
  UI o satiri artik URETEMEZ ama sepet localStorage'da YASAR; istemcide secici gizlemek
  bu yolu KAPATMAZ.

  🔴 ASIL KUSUR KORLUKTU: o an `tools/konfigur-canli-kapisi.py` rc=0 ve
  `tools/canli-saglik-kapisi.py` rc=0 idi. Sebep: canli-saglik K4 (KART) ekseni
  konfigur-canli-kapisi'ye DEVREDIYOR, o da yalnizca KONFIGURLU (17) urunu olcuyor.
  `tur`/fiziksel fiyat yolu icin CANLI HICBIR EKSEN YOKTU. Ayni sinif korluk 30 Tem'de de
  yasandi (worker deploy edilmemis, kart kanali 2 gun kapali) ve AYNI BICIMDE tekrar etti.

CEKIRDEK IDDIA (bu evde verilmis isletme karari, secenekler.js TUR_FIZIKSEL blogu):
  fiziksel uruntte malzeme/renk SECIMI KARSILIKSIZDIR -> HER secim kombinasyonu LISTE
  FIYATIDIR. Baski (ozel uretim) uruntte carpan MESRUDUR ve uygulanmalidir.

OLCULEN DORT IDDIA (her prova ayri ayri):
  A  CANLI LISTE     fiziksel uruntte canli birim_kurus == liste kurusu (her kombinasyonda).
                     Ihlali = MUSTERIDEN FAZLA/EKSIK TAHSILAT. Bu iddia depodaki koddan
                     TURETILMEZ; dogrudan isletme kuralidir.
  B  DEPO LISTE      AYNI iddia YEREL KAHIN'de (depo HEAD'inin KENDI worker kodu, offline
                     kosturulur). A kirmizi + B yesil -> CANLI PAKET BAYAT (deploy gerekir).
                     A kirmizi + B kirmizi -> kural DEPODA da kirik (once kod duzelir).
                     Teshisi ayiran eksen budur.
  C  NESIL           canli birim_kurus == yerel kahin birim_kurus (fiziksel VE baski, TUM
                     provalarda). "Canli paket depodaki kaynakla ayni nesli tasiyor mu"
                     sorusunun UCUZ sinyali: deploy EDILMEMIS worker'i, fiziksel kurala
                     bagli olmadan da yakalar (yarin baska bir fiyat kolu degisirse de calisir).
  D  AYIRT EDICI GUC baski (ozel uretim) KONTROL TABANI: en pahali kombinasyonda canli birim
                     liste fiyatindan BUYUK olmali (carpan uygulanmali), taban kombinasyonda
                     (PLA+Siyah) liste fiyatina ESIT olmali. Bu iddia iki isi birden yapar:
                     (1) yanlis-pozitif butcesi — baski urunlerinde carpan MESRUDUR, nobetci
                     onlari YAKMAZ; (2) provanin KENDI ayirt edici gucunu kanitlar — carpan
                     her yerde kalksa "A yesil" ANLAMSIZ olurdu, bu iddia o hali KIRMIZI yakar.

YAN ETKI YOK: POST /api/shop/fiyat PROVA ucudur — siparis ACMAZ, D1'e YAZMAZ, iyzico'ya
  GITMEZ, Telegram/e-posta GONDERMEZ, olcum olayi GONDERMEZ. Yapisal kanit CI'da:
  shop/test/fiyat-prova.mjs D1 run() ve global fetch sayaclarini SAYAR (prova cagrisinda 0).
  Bu kapi yalnizca POST atar; hicbir sey yazmaz, hicbir sir okumaz, DEPLOY ETMEZ.

IKI KOL — HANGISI NEREDE KOSAR:
  * OFFLINE KOL (`--kendini-test`): ag YOK. Saf karar mantigi + HTTP kod eslemesi (sahte
    urlopen) + KIRMIZI-MUTASYON + gercek katalogla yanlis-pozitif nobeti + YEREL KAHIN'in
    fiilen kosmasi. CI'da (deploy.yml) BLOKLAYICI kosan kol BUDUR. node ISTER (setup-node
    bloklayici on-kosul); node yoksa KIRMIZI verir, sessiz yesil YOK.
  * CANLI KOL (bayraksiz kosum): ag ISTER. CI'da BILEREK kosmaz — canli sonuc olcumu bir
    DEPLOY KAPISI degil IZLEME isidir; tek gecici DNS hatasi tum ekibin yayinini durdururdu
    ([[kapi-kapsam-eksen-secimi]]). Sahibi tools/canli-saglik-kapisi.py K6 eksenidir:
    o arac bu dosyayi bulup CAGIRIR, bulamazsa ARAC-YOK -> ARIZA -> OLCULEMEDI.

CIKIS KODLARI (ucu de ANLAMLI — "olculemedi" ASLA yesil sayilmaz):
  0 PARITE      — dort iddia da tuttu.
  1 DRIFT       — en az bir iddia ihlal edildi (fazla/eksik tahsilat, bayat paket, taninmayan
                  urun ya da ayirt edici gucun kaybi).
  2 OLCULEMEDI  — ag/uc/node erisilemedi, 429, bozuk cevap ya da OLCULECEK FIZIKSEL URUN YOK.
                  Drift KANITI yok, ama parite de KANITLANMADI -> sessiz yesil VERILMEZ.

CANLI KOLUN ZAMANLANMIS EVI (1 Agu): `.github/workflows/paket-tazelik-alarmi.yml`.
  O is akisinin `push` tetikleyicisi YOKTUR ve hicbir is ona `needs:` ile bagli degildir
  -> buradaki KIRMIZI hicbir yayini durdurmaz, yalnizca GitHub bildirimi dusurur.
  `--gh-ozet` o is akisi icindir: durumu makine-okunur bicimde `$GITHUB_OUTPUT`a
  (durum=parite|drift|olculemedi) ve insan-okunur bicimde `$GITHUB_STEP_SUMMARY`ye yazar.
  🔴 NEDEN ARACIN KENDISI YAZAR: cikis kodunu KABUKTA yakalamak (`rc=0; ... || rc=1`)
  tools/is-akisi-kapisi.py Bolum D'ye gore BEYANSIZ FAIL-OPEN'dir; ozeti burada yazinca
  is akisi satiri DUZ kalir ve cikis kodu dogrudan konusur.

KULLANIM:
    python3 tools/fiziksel-canli-kapisi.py                  # CANLI kol (ag ISTER)
    python3 tools/fiziksel-canli-kapisi.py --uc https://.../api/shop/fiyat
    python3 tools/fiziksel-canli-kapisi.py --adet 5         # kac fiziksel urun ornekleniyor
    python3 tools/fiziksel-canli-kapisi.py --gh-ozet        # + GitHub is ozeti/ciktisi
    python3 tools/fiziksel-canli-kapisi.py --kendini-test   # OFFLINE kol (CI'da bu kosar)
"""
import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
URUNLER_VARSAYILAN = os.path.join(ROOT, "urunler.json")
UC_VARSAYILAN = "https://pruvo3d.com/api/shop/fiyat"

# 🔴 TEK DIZE — secenekler.js TUR_FIZIKSEL / tools/arama.py _TUR_FIZIKSEL / build.py ile AYNI
# fail-closed kural: YALNIZ tam "fiziksel" dizesi hazir ticari mal demektir (kirpma/kucultme
# YOK). Bu sabit yalnizca ORNEKLEM SECIMINDE kullanilir; fiyat kurali burada TEKRARLANMAZ
# (liste kurusu secenekler.js fiyatSayisi'ndan, hesap depo worker'indan gelir).
TUR_FIZIKSEL = "fiziksel"

# Kontrol tabani, olculen fiziksel urunlerle AYNI kategoriden secilir: boylece kontrol ile
# denek arasindaki TEK fark `tur` alani olur (kategori/fonksiyonellik degisken degildir).
KONTROL_KATEGORI = "Marin"

# Prova kombinasyonlari. "Diger" renk `renk_ozel` ISTER (worker aksi halde 400 verir).
# ASA+Diger = EN PAHALI kombinasyon (1,60 x 1,15 = 1,840) — 1 Agu'da canlida olculen sapma
# tam olarak budur. PETG+Beyaz iki carpani AYIRIR (malzeme VAR, renk YOK).
KOMBINASYONLAR = [
    ("PLA", "Siyah", "", "taban"),
    ("PETG", "Beyaz", "", "malzeme"),
    ("ASA", "Diğer", "turuncu", "en-pahali"),
]
# Kontrol tabaninda iki uc yeter: carpansiz taban + en pahali (ayirt edici guc).
KONTROL_KOMBINASYONLARI = [KOMBINASYONLAR[0], KOMBINASYONLAR[2]]

ADET_VARSAYILAN = 3          # ornekleme alinan fiziksel urun sayisi
GECIKME_VARSAYILAN = 0.35    # FIYAT_RATE_LIMIT 60/60 sn

# R2/edge urllib UA 403 dersi ([[r2-urllib-ua-403-tuzagi]]): ciplak python-urllib UA'si edge
# tarafindan bot sayilip 403 yiyebilir -> tarayici UA'si kullanilir.
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


# ---------------------------------------------------------------- orneklem
def _anahtar(pid, malzeme, renk):
    return "%s|%s|%s" % (pid, malzeme, renk)


def katalog_fiziksel_ihlali(urunler):
    """OKAN 6 Eki 2026: fiziksel sinif SILINDI. Gercek katalog bacaginin iddiasi artik
    "katalogda tur=fiziksel = 0"dir. Doner: None = temiz, metin = sinif GERI DONDU."""
    fiz = [u.get("id") for u in urunler if u.get("tur") == TUR_FIZIKSEL]
    if not fiz:
        return None
    return ("katalogda tur=fiziksel %d kayit (ornek %s) — sinif Okan 6 Eki emriyle "
            "SILINDI, geri gelmemeli" % (len(fiz), fiz[:3]))


def orneklem_sec(urunler, adet=ADET_VARSAYILAN):
    """(problar, urun_kayitlari) — DETERMINISTIK secim (rastgelelik YOK: ayni katalog ayni
    provayi verir, kosumlar karsilastirilabilir).

    Fiziksel urunler id'ye gore siralanip esit araliklarla `adet` tanesi alinir (bas/orta/son
    -> katalogun farkli partileri ornege girer). Kontrol tabani AYNI kategoriden, `tur`SUZ,
    parametrik/konfigur OLMAYAN, fiyati DOLU bir baski urunudur.

    🔴 FIYAT BURADA AYRISTIRILMAZ: "16.400 TL" -> 1640000 cevrimi secenekler.js
    fiyatSayisi'nindir (yerel kahin doner). Burada ikinci bir ayristirici YOKTUR
    ([[ikiz-tanim-sessiz-ayrisma]])."""
    fiz = sorted([u for u in urunler
                  if u.get("tur") == TUR_FIZIKSEL and u.get("fiyat")
                  and not u.get("parametrik") and not u.get("konfigur")],
                 key=lambda u: u["id"])
    secili = []
    if fiz and adet > 0:
        n = min(adet, len(fiz))
        for i in range(n):
            secili.append(fiz[(i * (len(fiz) - 1)) // max(1, n - 1) if n > 1 else 0])
    # Mukerrer secimi ele (kucuk katalogda araliklar cakisabilir), sirayi koru.
    gorulen, denekler = set(), []
    for u in secili:
        if u["id"] not in gorulen:
            gorulen.add(u["id"])
            denekler.append(u)

    kontroller = [u for u in sorted(urunler, key=lambda x: x.get("id") or "")
                  if u.get("kategori") == KONTROL_KATEGORI and not u.get("tur")
                  and not u.get("parametrik") and not u.get("konfigur") and u.get("fiyat")]
    kontrol = kontroller[len(kontroller) // 2] if kontroller else None

    problar = []
    for u in denekler:
        for malzeme, renk, ozel, etiket in KOMBINASYONLAR:
            problar.append({"id": u["id"], "sinif": "FIZIKSEL", "malzeme": malzeme,
                            "renk": renk, "renk_ozel": ozel, "kombinasyon": etiket,
                            "anahtar": _anahtar(u["id"], malzeme, renk)})
    if kontrol is not None:
        for malzeme, renk, ozel, etiket in KONTROL_KOMBINASYONLARI:
            problar.append({"id": kontrol["id"], "sinif": "BASKI", "malzeme": malzeme,
                            "renk": renk, "renk_ozel": ozel, "kombinasyon": etiket,
                            "anahtar": _anahtar(kontrol["id"], malzeme, renk)})
    kayitlar = denekler + ([kontrol] if kontrol is not None else [])
    return problar, kayitlar


def d1_satiri(u):
    """Canli D1'in `urunler` satirinin ikizi — YALNIZ sepetiFiyatla'nin SELECT ettigi kolonlar
    (tools/d1-sync.py KOLONLAR ile ayni alan adlari; fiyat HAM DIZE olarak durur)."""
    return {"id": u.get("id"), "baslik": u.get("baslik") or "", "kategori": u.get("kategori") or "",
            "fiyat": u.get("fiyat") or "", "parametrik": 1 if u.get("parametrik") else 0,
            "gorsel": (u.get("gorseller") or [""])[0],
            "konfigur": json.dumps(u["konfigur"], ensure_ascii=False) if u.get("konfigur") else "",
            "tur": TUR_FIZIKSEL if u.get("tur") == TUR_FIZIKSEL else ""}


# ---------------------------------------------------------------- yerel kahin (offline)
# 🔴 KAHIN = DEPONUN KENDI WORKER KODU. Fiyat kurali burada YENIDEN YAZILMAZ: shop/src/*.js
# oldugu gibi yuklenir ve GERCEK `POST /api/shop/fiyat` handler'i sahte bir D1 ile kosturulur.
# Ikinci bir hesap kopyasi olsaydi kapi kendi kopyasini dogrular, ayrisma gorunmezdi.
# Gecici agac shop/ ALTINDA AYNI DERINLIKTE kurulur ki kaynaklardaki "../../secenekler.js",
# "../../konfigur.js", "../../jenerator/..." goreli yollari GERCEK depoya cozulsun; JSON
# import satirlari icerige gomulur (Node surumunden bagimsiz olsun diye).
KAHIN_BETIGI = r"""
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const KOK = %(kok)s;
const GIRDI_YOL = %(girdi)s;
const SHOP = path.join(KOK, "shop");
const SRC = path.join(SHOP, "src");
const ONEK = "src-fizcanli-tmp-";

for (const ad of fs.readdirSync(SHOP)) {
  if (ad.startsWith(ONEK)) { fs.rmSync(path.join(SHOP, ad), { recursive: true, force: true }); }
}
const dizin = path.join(SHOP, ONEK + process.pid);
fs.mkdirSync(dizin, { recursive: true });
process.on("exit", () => { fs.rmSync(dizin, { recursive: true, force: true }); });

for (const ad of fs.readdirSync(SRC)) {
  // 🔴 `.mjs` DE KOPYALANIR (31 Agu 2026): ayna shop/src'in TAMAMINI temsil etmeli;
  // `.js` suzgeci shop/src/kanal-sinif.mjs'i disarida birakip yonet.js'i dusuruyordu.
  if (!/\.m?js$/.test(ad)) { continue; }
  const ham = fs.readFileSync(path.join(SRC, ad), "utf8");
  const gomulu = ham.replace(
    /^import\s+([A-Za-z_$][\w$]*)\s+from\s+"([^"]+\.json)";[ \t]*$/gm,
    (tam, isim, rel) => {
      const icerik = fs.readFileSync(path.resolve(SRC, rel), "utf8").trim();
      JSON.parse(icerik);
      return "const " + isim + " = " + icerik + ";";
    });
  if (/\bfrom\s+"[^"]*\.json"/.test(gomulu)) {
    throw new Error("JSON import gomulemedi (" + ad + ") — desen guncellenmeli");
  }
  fs.writeFileSync(path.join(dizin, ad), gomulu);
}

const mod = await import(pathToFileURL(path.join(dizin, "index.js")).href);
const S = globalThis.PRUVO_SECENEK;
if (!S || typeof S.fiyatSayisi !== "function") {
  throw new Error("secenekler.js yuklenemedi — liste fiyati kaynagi YOK");
}

const girdi = JSON.parse(fs.readFileSync(GIRDI_YOL, "utf8"));

/* Sahte D1: gercek D1 gibi PROJEKSIYON yapar (satir yalniz SECILEN kolonlari tasir), boylece
   SELECT'ten dusen bir kolon burada sessizce "hala var" gorunmez. YAZMA yolu BILEREK PATLAR:
   prova ucu D1'e yazarsa bu kahin gurultuyle olur (yan etkisizlik burada da olculur). */
function d1Sahte(satirlar) {
  const harita = new Map(satirlar.map((u) => [u.id, u]));
  return {
    prepare(sql) {
      const secilen = ((/SELECT ([^]*?) FROM /.exec(sql) || [])[1] || "")
        .split(",").map((a) => a.trim()).filter(Boolean);
      return {
        bind(...arg) {
          return {
            async all() {
              return { results: arg.map((id) => harita.get(id)).filter(Boolean).map((u) => {
                if (!secilen.length || secilen.includes("*")) { return u; }
                const o = {};
                for (const c of secilen) { if (c in u) { o[c] = u[c]; } }
                return o;
              }) };
            },
            async first() { return null; },
            async run() { throw new Error("PROVA YOLU D1'E YAZDI — yan etkisizlik IHLALI"); },
          };
        },
      };
    },
  };
}

const ENV = {
  SITE_URL: "https://pruvo3d.com",
  KATALOG: d1Sahte(girdi.urunler),
  FIYAT_RATE_LIMIT: { async limit() { return { success: true }; } },
};

const yerel = {};
for (const p of girdi.problar) {
  const kalem = { id: p.id, malzeme: p.malzeme, renk: p.renk, adet: 1 };
  if (p.renk_ozel) { kalem.renk_ozel = p.renk_ozel; }
  const istek = new Request("https://pruvo3d.com/api/shop/fiyat", {
    method: "POST",
    headers: { "Content-Type": "application/json", "CF-Connecting-IP": "127.0.0.1" },
    body: JSON.stringify({ sepet: [kalem] }),
  });
  const cevap = await mod.default.fetch(istek, ENV, { waitUntil() {} });
  let govde = {};
  try { govde = await cevap.json(); } catch (e) { govde = {}; }
  let sonuc;
  if (cevap.status === 200) {
    const s = (govde.satirlar || [])[0];
    sonuc = (s && Number.isInteger(s.birim_kurus))
      ? ["ok", s.birim_kurus] : ["hata", "beklenmeyen cevap bicimi"];
  } else if (cevap.status === 400) {
    sonuc = ["400", String(govde.hata || "?")];
  } else {
    sonuc = ["hata", "HTTP " + cevap.status];
  }
  yerel[p.anahtar] = sonuc;
}

/* LISTE KURUSU TEK KAYNAK: secenekler.js fiyatSayisi ("16.400 TL" -> 16400). Bu dosyada
   ikinci bir fiyat ayristiricisi YOKTUR. */
const liste = {};
for (const u of girdi.urunler) {
  const n = S.fiyatSayisi(u.fiyat);
  liste[u.id] = (n == null) ? null : n * 100;
}
console.log(JSON.stringify({ liste: liste, yerel: yerel }));
"""


def yerel_kahin(problar, kayitlar, node=None, zaman_asimi=180):
    """(liste_kurus, yerel_sonuclar) — depo HEAD'inin KENDI worker kodunu OFFLINE kosturur.
    Ag YOK, siparis YOK, depo agaci commit edilebilir halde KALIR (gecici dizin silinir).

    Hata halinde SystemExit DEGIL, ("hata", metin) sozlugu doner: kahin olculemedi diye kapi
    PATLAMAZ, OLCULEMEDI (rc 2) sinifina duser."""
    girdi = {"urunler": [d1_satiri(u) for u in kayitlar], "problar": problar}
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8",
                                     delete=False) as f:
        json.dump(girdi, f, ensure_ascii=False)
        girdi_yol = f.name
    betik = KAHIN_BETIGI % {"kok": json.dumps(ROOT), "girdi": json.dumps(girdi_yol)}
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", encoding="utf-8",
                                     delete=False) as f:
        f.write(betik)
        betik_yol = f.name
    try:
        p = subprocess.run([node or os.environ.get("NODE", "node"), betik_yol],
                           capture_output=True, text=True, timeout=zaman_asimi)
    except (OSError, subprocess.SubprocessError) as e:
        return ({}, {"__hata__": "node kosturulamadi: %s" % e})
    finally:
        os.unlink(betik_yol)
        os.unlink(girdi_yol)
    if p.returncode != 0:
        return ({}, {"__hata__": "yerel kahin kosmadi (exit %d): %s"
                                 % (p.returncode, (p.stderr or p.stdout or "")[-400:])})
    satirlar = (p.stdout or "").strip().splitlines()
    if not satirlar:
        return ({}, {"__hata__": "yerel kahin bos cikti verdi"})
    try:
        veri = json.loads(satirlar[-1])
    except ValueError as e:
        return ({}, {"__hata__": "yerel kahin ciktisi ayristirilamadi: %s" % e})
    yerel = {k: tuple(v) for k, v in (veri.get("yerel") or {}).items()}
    return (veri.get("liste") or {}, yerel)


# ---------------------------------------------------------------- canli okuma
def _prova(uc, govde, zaman_asimi=15):
    """Tek canli prova. Doner: ("ok", kurus) | ("400", hata_kodu) | ("hata", metin).

    Ag/HTTP katmani BURADA izole — karar mantigi (karsilastir) bu fonksiyonu SAHTELEYEREK
    offline sinanabilir; ikinci bir kod yolu yoktur."""
    ham = json.dumps(govde).encode("utf-8")
    istek = urllib.request.Request(uc, data=ham, method="POST", headers={
        "Content-Type": "application/json", "User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(istek, timeout=zaman_asimi) as y:
            veri = json.loads(y.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            veri = json.loads(e.read().decode("utf-8"))
        except Exception:
            return ("hata", "HTTP %d (govde okunamadi)" % e.code)
        if e.code == 429:
            return ("hata", "429 hiz siniri")
        if e.code == 400:
            return ("400", str(veri.get("hata") or "?"))
        return ("hata", "HTTP %d: %s" % (e.code, veri.get("hata") or "?"))
    except Exception as e:                                   # ag/DNS/TLS/zaman asimi
        return ("hata", type(e).__name__ + ": " + str(e))
    satirlar = veri.get("satirlar")
    if not isinstance(satirlar, list) or len(satirlar) != 1:
        return ("hata", "beklenmeyen cevap bicimi")
    k = satirlar[0].get("birim_kurus")
    if not isinstance(k, int):
        return ("hata", "birim_kurus sayisal degil")
    return ("ok", k)


def canli_oku(problar, uc, gecikme=GECIKME_VARSAYILAN, prova=_prova):
    """{anahtar: sonuc} — her prova icin bir istek. `prova` disaridan verilebilir
    (kendini-test sahte katmani kullanir)."""
    out = {}
    for i, p in enumerate(problar):
        if i and gecikme:
            time.sleep(gecikme)
        kalem = {"id": p["id"], "malzeme": p["malzeme"], "renk": p["renk"], "adet": 1}
        if p.get("renk_ozel"):
            kalem["renk_ozel"] = p["renk_ozel"]
        out[p["anahtar"]] = prova(uc, {"sepet": [kalem]})
    return out


# ---------------------------------------------------------------- karar (SAF)
def _yon(fark):
    return "EKSIK" if fark < 0 else "FAZLA"


def karsilastir(problar, liste, yerel, canli):
    """SAF karar fonksiyonu (ag YOK, dosya YOK) -> (durum, satirlar).
    durum: "PARITE" | "DRIFT" | "OLCULEMEDI"    satirlar: [(sinif, anahtar, aciklama)]

    SINIF ONCELIGI (bilerek, konfigur-canli-kapisi ile AYNI): DRIFT KANITI olcum arizasini
    EZER. Bir uruntte fazla tahsilat kaniti varken baska bir uruntte ag hatasi olmasi kapiyi
    "olculemedi"ye DUSUREMEZ — elimizde ZATEN para kaybettiren bir bulgu var."""
    satirlar = []
    drift = 0
    ariza = 0

    # 🔴 BOS ORNEKLEM = OLCULEMEDI. "Olculecek fiziksel urun bulamadim" ASLA yesil degildir:
    # `tur` alani katalogtan toptan dusse (ya da secim suzgeci bozulsa) kapi SESSIZ YESIL
    # yanardi ve tam da korumasi gereken 676 urun olcumsuz kalirdi.
    if not [p for p in problar if p["sinif"] == "FIZIKSEL"]:
        return ("OLCULEMEDI", [("ARIZA", "-", "ORNEKLEMDE FIZIKSEL URUN YOK — kapinin "
                                "koruduğu sinif olculemedi (katalogda `tur` alani dustu mu?)")])
    if not [p for p in problar if p["sinif"] == "BASKI"]:
        return ("OLCULEMEDI", [("ARIZA", "-", "KONTROL TABANI YOK — yanlis-pozitif butcesi ve "
                                "provanin ayirt edici gucu olculemez")])

    kahin_hatasi = yerel.get("__hata__")
    if kahin_hatasi:
        ariza += 1
        satirlar.append(("ARIZA", "-", "YEREL KAHIN olculemedi — " + str(kahin_hatasi)))

    for p in problar:
        ah = p["anahtar"]
        etiket = "%s [%s %s]" % (p["id"], p["malzeme"], p["renk"])
        lk = liste.get(p["id"])
        c = canli.get(ah)
        y = yerel.get(ah)

        # -- (A) CANLI LISTE: fiziksel uruntte HER kombinasyon liste fiyatidir.
        if c is None:
            ariza += 1
            satirlar.append(("ARIZA", etiket, "canli sonuc YOK"))
        elif c[0] == "400":
            drift += 1
            if c[1] == "bilinmeyen-urun":
                satirlar.append(("TANIMIYOR", etiket,
                                 "canli worker urunu D1'de BULAMIYOR (katalog senkronu eksik) "
                                 "— kart kanali bu uruntte KAPALI"))
            else:
                satirlar.append(("TANIMIYOR", etiket,
                                 "canli worker kalemi REDDEDIYOR (400 " + str(c[1]) +
                                 ") — kart kanali KAPALI, kalem WhatsApp'a duser"))
        elif c[0] != "ok":
            ariza += 1
            satirlar.append(("ARIZA", etiket, "canli olculemedi — " + str(c[1])))
        elif not isinstance(lk, int) or lk <= 0:
            ariza += 1
            satirlar.append(("ARIZA", etiket, "liste kurusu OKUNAMADI (fiyat alani bos/bozuk)"))
        elif p["sinif"] == "FIZIKSEL":
            if c[1] != lk:
                drift += 1
                fark = c[1] - lk
                satirlar.append(("SAPMA", etiket,
                                 "HAZIR TICARI MALDA CARPAN UYGULANMIS: canli %d kurus, liste "
                                 "%d kurus (fark %+d kurus = %s tahsilat, x%.3f)"
                                 % (c[1], lk, fark, _yon(fark), c[1] / float(lk))))
        elif p["sinif"] == "BASKI":
            # -- (D) AYIRT EDICI GUC / yanlis-pozitif butcesi. Baski uruntte carpan MESRUDUR;
            # kapi onu YAKMAZ. Ama en pahali kombinasyon liste fiyatina ESITSE prova artik
            # hicbir carpani goremiyor demektir -> "A yesil" ANLAMSIZ olur.
            if p["kombinasyon"] == "en-pahali" and c[1] <= lk:
                drift += 1
                satirlar.append(("AYIRT-EDICI-YOK", etiket,
                                 "KONTROL TABANI: baski uruntte en pahali kombinasyon liste "
                                 "fiyatini ASMIYOR (canli %d <= liste %d) — ya baski fiyati "
                                 "geriledi ya da prova ayirt edici gucunu KAYBETTI"
                                 % (c[1], lk)))
            elif p["kombinasyon"] == "taban" and c[1] != lk:
                drift += 1
                satirlar.append(("LISTE-SAPMASI", etiket,
                                 "KONTROL TABANI: carpansiz kombinasyonda canli %d kurus, depo "
                                 "listesi %d kurus — canli D1 fiyati depo ile AYRISMIS"
                                 % (c[1], lk)))

        # -- (B) DEPO LISTE: ayni iddia YEREL KAHIN'de. Teshisi ayiran eksen (bayat paket mi,
        # depoda da kirik mi).
        if (p["sinif"] == "FIZIKSEL" and not kahin_hatasi and y is not None
                and y[0] == "ok" and isinstance(lk, int) and lk > 0 and y[1] != lk):
            drift += 1
            satirlar.append(("REPO-KIRIK", etiket,
                             "DEPO HEAD'inin worker kodu da liste fiyatini vermiyor: yerel %d "
                             "kurus, liste %d kurus — once KOD duzelir, deploy sonra"
                             % (y[1], lk)))

        # -- (C) NESIL: canli paket depodaki kaynakla ayni nesli tasiyor mu (fiziksel kurala
        # BAGLI OLMAYAN, genel sinyal — yarin baska bir fiyat kolu degisse de calisir).
        if kahin_hatasi or y is None:
            pass
        elif y[0] == "hata":
            ariza += 1
            satirlar.append(("ARIZA", etiket, "yerel kahin olculemedi — " + str(y[1])))
        elif c is not None and c[0] == "ok" and y[0] == "ok" and c[1] != y[1]:
            drift += 1
            satirlar.append(("NESIL", etiket,
                             "CANLI PAKET BAYAT: canli %d kurus, depo HEAD'inin kodu %d kurus "
                             "(fark %+d kurus) — Worker yeniden yayinlanmali"
                             % (c[1], y[1], c[1] - y[1])))
        elif c is not None and c[0] == "400" and y[0] == "ok":
            # Kalem canlida REDDEDILIYOR ama depo kodu onu FIYATLIYOR -> bayat paket.
            # (Drift zaten yukarida TANIMIYOR olarak sayildi; burada yalniz TESHIS eklenir.)
            satirlar.append(("NESIL", etiket,
                             "CANLI PAKET BAYAT: canli kalemi 400 ile reddederken depo "
                             "HEAD'inin kodu %d kurus hesapliyor" % y[1]))
        elif c is not None and c[0] == "ok" and y[0] == "400":
            drift += 1
            satirlar.append(("NESIL", etiket,
                             "canli %d kurus tahsil ederken depo HEAD'inin kodu kalemi "
                             "REDDEDIYOR (400 %s)" % (c[1], y[1])))

    if drift:
        return ("DRIFT", satirlar)
    if ariza:
        return ("OLCULEMEDI", satirlar)
    return ("PARITE", satirlar)


# SINIF-YOK (Okan 6 Eki 2026): katalogda fiziksel kayit 0 -> carpan sorusu konusuz;
# olculen iddia "sinif geri gelmedi"dir (rc 0). Sinif geri gelirse DRIFT (SINIF-DONDU).
DURUM_KOD = {"PARITE": 0, "DRIFT": 1, "OLCULEMEDI": 2, "SINIF-YOK": 0}
SORUN_SINIFLARI = ("SAPMA", "TANIMIYOR", "NESIL", "REPO-KIRIK", "AYIRT-EDICI-YOK",
                   "LISTE-SAPMASI", "ARIZA", "SINIF-DONDU")


# ---------------------------------------------------------------- CI gorunurlugu
# DURUM -> MAKINE ETIKETI. Zamanlanmis alarm is akisi damgayi YALNIZ "parite" etiketinde
# uretir; yani DRIFT de OLCULEMEDI de damga DOGURMAZ ve nabiz kapisi (A4 ekseni) o
# sessizligi bir sonraki olcumde KIRMIZI yakar. Bu tablonun tek "parite" degeri olmasi
# `--kendini-test` E6 iddiasiyla KILITLIDIR: bir gun OLCULEMEDI de "parite"ye eslenirse
# alarm SIFIR olcumu damgalardi (uzlastiricinin 20:47Z dersi, bu kez fiyat yolunda).
DURUM_ETIKET = {"PARITE": "parite", "DRIFT": "drift", "OLCULEMEDI": "olculemedi",
                "SINIF-YOK": "sinif-yok"}

OZET_BASLIK = {
    "PARITE": "✅ Canli paket TAZE — hazir ticari malda tahsilat LISTE FIYATI",
    "DRIFT": "🔴 CANLI FIYAT YOLU SAPMIS — musteriden yanlis tutar ya da kalem odenemiyor",
    "OLCULEMEDI": "⚪ OLCULEMEDI — parite KANITLANMADI (sessiz yesil VERILMEZ)",
    "SINIF-YOK": "✅ Katalogda fiziksel sinif YOK (Okan 6 Eki: silindi) — geri gelmedi",
}

OZET_NE_YAPMALI = {
    "DRIFT": ("REPO-KIRIK satiri VARSA once KODU duzelt (deploy bir sey duzeltmez); "
              "yoksa shop Worker'ini YENIDEN YAYINLA ve bu alarmi tekrar kostur."),
    "OLCULEMEDI": ("Ag/uc/node erisilemedi, hiz sinirina takildi ya da orneklem BOS. "
                   "Bu bir DRIFT KANITI DEGIL, ama parite de kanitlanmadi -> damga "
                   "DOGMAZ ve nabiz kapisi A4 ekseni bu sessizligi sayar."),
}


def gh_ozet_metni(durum, satirlar, problar, uc):
    """SAF (ag YOK, dosya YOK) -> GitHub is ozeti icin markdown blogu.

    Ayri fonksiyon cunku METNIN kendisi de olculur: bayat paket halinde ozetin
    "yeniden yayinla" demesi `--kendini-test` E5 iddiasiyla kilitlidir (sessiz/anlamsiz
    bir ozet, kirmizi kadar zararlidir: kimse ne yapacagini bilmez)."""
    fiz = len([p for p in problar if p["sinif"] == "FIZIKSEL"])
    kon = len([p for p in problar if p["sinif"] == "BASKI"])
    sayim = {s: len([x for x in satirlar if x[0] == s]) for s in SORUN_SINIFLARI}
    sat = ["### " + OZET_BASLIK[durum],
           "",
           "* uc: `%s`" % uc,
           "* prova: %d fiziksel + %d kontrol (baski)" % (fiz, kon),
           "* sapma %d · tanimiyor %d · nesil %d · repo-kirik %d · ayirt-edici-yok %d · "
           "liste-sapmasi %d · olculemeyen %d"
           % (sayim["SAPMA"], sayim["TANIMIYOR"], sayim["NESIL"], sayim["REPO-KIRIK"],
              sayim["AYIRT-EDICI-YOK"], sayim["LISTE-SAPMASI"], sayim["ARIZA"]),
           ""]
    sorunlu = [x for x in satirlar if x[0] in SORUN_SINIFLARI]
    if sorunlu:
        sat.append("```")
        for sinif, ah, aciklama in sorunlu[:20]:
            sat.append("%-16s %s — %s" % (sinif, ah, aciklama))
        sat.append("```")
        sat.append("")
    if durum in OZET_NE_YAPMALI:
        sat.append("**NE YAPILMALI:** " + OZET_NE_YAPMALI[durum])
        sat.append("")
        sat.append("_Bu is akisi yayin yolundan TAMAMEN AYRIDIR (`push` tetikleyicisi YOK, "
                   "hicbir is ona `needs:` ile bagli degil) — buradaki kirmizi hicbir "
                   "yayini durdurmaz._")
    return "\n".join(sat) + "\n"


def gh_yaz(durum, satirlar, problar, uc, ortam=None):
    """`$GITHUB_OUTPUT` -> `durum=<etiket>` · `$GITHUB_STEP_SUMMARY` -> ozet blogu.

    Doner: (etiket, yazilan_dosya_sayisi). Ortam degiskeni YOKSA yazmaz (yerel kosumda
    zararsiz); yazma hatasi OLCUMU DUSURMEZ — cikis kodu her halukarda karar_kodudur."""
    o = os.environ if ortam is None else ortam
    etiket = DURUM_ETIKET[durum]
    yazilan = 0
    for degisken, icerik in (("GITHUB_OUTPUT", "durum=%s\n" % etiket),
                             ("GITHUB_STEP_SUMMARY",
                              gh_ozet_metni(durum, satirlar, problar, uc))):
        yol = (o.get(degisken) or "").strip()
        if not yol:
            continue
        try:
            with open(yol, "a", encoding="utf-8") as f:
                f.write(icerik)
            yazilan += 1
        except OSError as e:                                  # noqa: PERF203
            print("UYARI: %s yazilamadi (%s) — cikis kodu yine de konusur" % (degisken, e))
    return etiket, yazilan


def rapor(durum, satirlar, problar, uc, sessiz=False):
    if sessiz:
        return DURUM_KOD[durum]
    fiz = len([p for p in problar if p["sinif"] == "FIZIKSEL"])
    kon = len([p for p in problar if p["sinif"] == "BASKI"])
    print("FIZIKSEL CANLI KAPISI")
    print("  uc        : " + uc)
    print("  prova     : %d fiziksel + %d kontrol (baski) = %d iddia kumesi"
          % (fiz, kon, len(problar)))
    sayim = {s: len([x for x in satirlar if x[0] == s]) for s in SORUN_SINIFLARI}
    print("  sapma: %d  tanimiyor: %d  nesil: %d  repo-kirik: %d  ayirt-edici-yok: %d  "
          "liste-sapmasi: %d  olculemeyen: %d"
          % (sayim["SAPMA"], sayim["TANIMIYOR"], sayim["NESIL"], sayim["REPO-KIRIK"],
             sayim["AYIRT-EDICI-YOK"], sayim["LISTE-SAPMASI"], sayim["ARIZA"]))
    for sinif, ah, aciklama in satirlar:
        print("    %-16s %s — %s" % (sinif, ah, aciklama))
    print("-" * 70)
    if durum == "PARITE":
        print("SONUC: YESIL ✅  — hazir ticari malda canli tahsilat LISTE FIYATI; canli paket "
              "depo HEAD'i ile ayni nesil.")
    elif durum == "DRIFT":
        print("SONUC: KIRMIZI ❌  — yukaridaki kalemlerde MUSTERIDEN YANLIS TUTAR tahsil "
              "ediliyor ya da kalem odenemiyor.")
        print("  COZUM (Okan/KraL kapisi — canli odeme yolu):")
        print("    1) REPO-KIRIK satiri VARSA once KODU duzelt (deploy bir sey duzeltmez).")
        print("    2) shop dizininden Worker'i yeniden yayinla.")
        print("    3) bu kapiyi tekrar kostur -> YESIL olmali.")
    elif durum == "SINIF-YOK":
        # 🔴 Okan 6 Eki 2026: fiziksel sinif SILINDI -> carpan sorusu konusuz; olculen
        # iddia "sinif geri gelmedi"dir (rc 0). Bu bir OLCULEMEDI DEGIL: `else` koluna
        # dusmesi (yanlis) "parite KANITLANMADI" yaziyordu. DURUM_ETIKET/DURUM_KOD/
        # damga kosulu DEGISTIRILMEZ (yalnizca metin).
        print("SONUC: YESIL ✅  — " + OZET_BASLIK["SINIF-YOK"] + "  [SINIF-YOK]")
    else:
        print("SONUC: ⚪ OLCULEMEDI — parite KANITLANMADI (sessiz yesil verilmez).")
        print("  Ag/uc/node erisilemedi, hiz sinirina takildi ya da orneklem BOS; tekrar kostur.")
    return DURUM_KOD[durum]


# ---------------------------------------------------------------- kendini test
def kendini_test(node=None):
    """OFFLINE kabul: karar mantigi + HTTP eslemesi + KIRMIZI-MUTASYON + yanlis-pozitif +
    YEREL KAHIN'in fiilen kosmasi. Ag YOK, depo dosyasi DEGISMEZ."""
    ham = ["FIZIKSEL CANLI KAPISI — KENDINI TEST (offline)"]
    kirmizi = 0

    def iddia(ad, kosul, detay=""):
        nonlocal kirmizi
        if kosul:
            ham.append("    ✅ " + ad)
        else:
            kirmizi += 1
            ham.append("    ❌ " + ad + (" — " + str(detay) if detay else ""))

    # Sentetik sahne: 1 fiziksel urun (liste 100000 krs) x 3 kombinasyon + 1 baski kontrolu.
    def sahne():
        problar = []
        for malzeme, renk, ozel, etiket in KOMBINASYONLAR:
            problar.append({"id": "fiz", "sinif": "FIZIKSEL", "malzeme": malzeme, "renk": renk,
                            "renk_ozel": ozel, "kombinasyon": etiket,
                            "anahtar": _anahtar("fiz", malzeme, renk)})
        for malzeme, renk, ozel, etiket in KONTROL_KOMBINASYONLARI:
            problar.append({"id": "bas", "sinif": "BASKI", "malzeme": malzeme, "renk": renk,
                            "renk_ozel": ozel, "kombinasyon": etiket,
                            "anahtar": _anahtar("bas", malzeme, renk)})
        liste = {"fiz": 100000, "bas": 100000}
        return problar, liste

    def saglikli(problar):
        """Her sey dogruyken beklenen sonuc kumesi: fiziksel HEP liste, baski carpanli."""
        out = {}
        for p in problar:
            if p["sinif"] == "FIZIKSEL":
                out[p["anahtar"]] = ("ok", 100000)
            elif p["kombinasyon"] == "taban":
                out[p["anahtar"]] = ("ok", 100000)
            else:
                out[p["anahtar"]] = ("ok", 184000)
        return out

    ham.append("  (A) KARAR MANTIGI")
    problar, liste = sahne()
    iyi = saglikli(problar)
    d, s = karsilastir(problar, liste, dict(iyi), dict(iyi))
    iddia("S1 her sey dogru -> PARITE (rc 0)", d == "PARITE" and DURUM_KOD[d] == 0,
          [x for x in s])

    # 🔴 1 AGU'DA CANLIDA OLCULEN VAKA: fiziksel uruntte ASA+"Diger" -> liste x1,840.
    bozuk = dict(iyi)
    bozuk[_anahtar("fiz", "ASA", "Diğer")] = ("ok", 184000)
    d, s = karsilastir(problar, liste, dict(iyi), bozuk)
    iddia("S2 fiziksel uruntte carpan uygulanmis (canli) -> DRIFT (rc 1)", d == "DRIFT", d)
    iddia("S2 teshis 'FAZLA tahsilat' + carpani soyluyor",
          any("FAZLA tahsilat" in a and "x1.840" in a for k, _, a in s if k == "SAPMA"),
          [a for k, _, a in s if k == "SAPMA"])
    iddia("S2 AYNI turda NESIL ekseni de konusuyor (canli != yerel kahin)",
          any(k == "NESIL" for k, _, a in s))

    eksik = dict(iyi)
    eksik[_anahtar("fiz", "PLA", "Siyah")] = ("ok", 50000)
    d, s = karsilastir(problar, liste, dict(iyi), eksik)
    iddia("S3 eksik tahsilat yonu EKSIK diye etiketleniyor",
          d == "DRIFT" and any("EKSIK tahsilat" in a for k, _, a in s if k == "SAPMA"))

    # Depoda da kirik: canli VE yerel kahin ayni yanlisi veriyor -> NESIL yesil, REPO-KIRIK.
    ikisi = dict(iyi)
    ikisi[_anahtar("fiz", "ASA", "Diğer")] = ("ok", 184000)
    d, s = karsilastir(problar, liste, dict(ikisi), dict(ikisi))
    iddia("S4 kural DEPODA da kirik -> REPO-KIRIK teshisi", d == "DRIFT" and
          any(k == "REPO-KIRIK" for k, _, a in s), [k for k, _, a in s])
    iddia("S4 bu halde NESIL (bayat paket) SUCLANMIYOR (yanlis teshis yok)",
          not any(k == "NESIL" for k, _, a in s), [k for k, _, a in s])

    # Bayat paket, fiziksel kuraldan BAGIMSIZ: baski urununde canli != yerel.
    nesil = dict(iyi)
    nesil[_anahtar("bas", "ASA", "Diğer")] = ("ok", 178250)
    d, s = karsilastir(problar, liste, dict(iyi), nesil)
    iddia("S5 baski urununde canli != depo -> NESIL (fiziksel kurala bagli OLMAYAN sinyal)",
          d == "DRIFT" and any(k == "NESIL" for k, _, a in s), [k for k, _, a in s])

    # Kontrol tabani: baski urununde carpan KALKMIS -> ayirt edici guc kaybi.
    kor = dict(iyi)
    kor[_anahtar("bas", "ASA", "Diğer")] = ("ok", 100000)
    d, s = karsilastir(problar, liste, dict(kor), dict(kor))
    iddia("S6 baskida carpan kalkti -> AYIRT-EDICI-YOK (kapi kendi korlugunu yakiyor)",
          d == "DRIFT" and any(k == "AYIRT-EDICI-YOK" for k, _, a in s), [k for k, _, a in s])

    # 🔴 YANLIS-POZITIF BUTCESI: baski urununde carpan MESRUDUR — kapi onu YAKMAZ.
    d, s = karsilastir(problar, liste, dict(iyi), dict(iyi))
    iddia("S7 baski (ozel uretim) urununde 1,840 carpan MESRU -> hicbir satir yanmiyor",
          d == "PARITE" and not any(x[1].startswith("bas") for x in s
                                    if x[0] in SORUN_SINIFLARI),
          [x for x in s])

    hata = dict(iyi)
    for a in list(hata):
        hata[a] = ("hata", "ag")
    d, s = karsilastir(problar, liste, dict(iyi), hata)
    iddia("S8 ag hatasi -> OLCULEMEDI (rc 2), ASLA yesil",
          d == "OLCULEMEDI" and DURUM_KOD[d] == 2, d)

    karma = dict(hata)
    karma[_anahtar("fiz", "ASA", "Diğer")] = ("ok", 184000)
    d, s = karsilastir(problar, liste, dict(iyi), karma)
    iddia("S9 ariza + sapma karisik -> DRIFT (kanit arizayi ezer)", d == "DRIFT", d)

    d, s = karsilastir(problar, liste, dict(iyi), {})
    iddia("S10 cevabi HIC gelmeyen prova -> OLCULEMEDI (sessiz atlanmaz)",
          d == "OLCULEMEDI", d)

    d, s = karsilastir(problar, liste, {"__hata__": "node yok"}, dict(iyi))
    iddia("S11 yerel kahin kosmadi -> OLCULEMEDI (kahinsiz parite ILAN EDILMEZ)",
          d == "OLCULEMEDI", d)

    d, s = karsilastir(problar, {"fiz": None, "bas": 100000}, dict(iyi), dict(iyi))
    iddia("S12 liste fiyati okunamadi -> OLCULEMEDI (0 TL'ye dusulmez)", d == "OLCULEMEDI", d)

    dortyuz = dict(iyi)
    dortyuz[_anahtar("fiz", "PLA", "Siyah")] = ("400", "bilinmeyen-urun")
    d, s = karsilastir(problar, liste, dict(iyi), dortyuz)
    iddia("S13 canlida TANINMAYAN urun -> DRIFT + D1 senkron teshisi",
          d == "DRIFT" and any("D1" in a for k, _, a in s if k == "TANIMIYOR"))

    # 🔴 BOS ORNEKLEM: katalogtan `tur` toptan dusse kapi SESSIZ YESIL yanmamali.
    d, s = karsilastir([p for p in problar if p["sinif"] == "BASKI"], liste,
                       dict(iyi), dict(iyi))
    iddia("S14 orneklemde FIZIKSEL urun YOK -> OLCULEMEDI (sessiz yesil YOK)",
          d == "OLCULEMEDI" and any("FIZIKSEL URUN YOK" in a for _k, _i, a in s), d)
    d, s = karsilastir([p for p in problar if p["sinif"] == "FIZIKSEL"], liste,
                       dict(iyi), dict(iyi))
    iddia("S15 KONTROL TABANI yoksa -> OLCULEMEDI (yanlis-pozitif butcesi olculemez)",
          d == "OLCULEMEDI", d)

    # ---- (B) HTTP KATMANI: kod -> sinif eslemesi (sahte urlopen, ag YOK)
    ham.append("  (B) HTTP KATMANI")

    class _SahteHata(urllib.error.HTTPError):
        def __init__(self, kod, govde):
            super().__init__("u", kod, "x", {}, io.BytesIO(json.dumps(govde).encode()))

    gercek = urllib.request.urlopen
    for ad, sahte_hata, beklenen in [
            ("400 bilinmeyen-urun -> ('400', ...)", _SahteHata(400, {"hata": "bilinmeyen-urun"}),
             "400"),
            ("429 -> ('hata', ...) (drift SAYILMAZ)", _SahteHata(429, {"hata": "cok-istek"}),
             "hata"),
            ("500 -> ('hata', ...)", _SahteHata(500, {"hata": "sunucu-hatasi"}), "hata")]:
        def _patlat(*a, **k):
            raise sahte_hata
        urllib.request.urlopen = _patlat
        try:
            tur, _ = _prova("http://ornek/uc", {"sepet": [{"id": "fiz"}]})
        finally:
            urllib.request.urlopen = gercek
        iddia("HTTP " + ad, tur == beklenen, tur)

    # ---- (C) KIRMIZI-MUTASYON: nobet NO-OP yapilinca ilgili senaryo YESILE donmeli
    # (donmuyorsa o senaryo bu satirlari OLCMUYOR demektir = olu iddia).
    ham.append("  (C) KIRMIZI-MUTASYON")
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        oz = f.read()
    sapma_sahne = dict(iyi)
    sapma_sahne[_anahtar("fiz", "ASA", "Diğer")] = ("ok", 184000)
    # 🔴 "SESSIZ GECTI" OLCUSU SINIF BAZLIDIR, sadece rc DEGIL: REPO-KIRIK gibi bazi eksenler
    # tek baslarina ASLA yalniz yanmaz (kural depoda kirikse ya canli da kiriktir -> SAPMA, ya
    # canli dogrudur -> NESIL). Yalniz rc'ye baksaydik o eksenin mutanti "hala DRIFT" gorunur
    # ve nobetci OLCULEMEZ olurdu. Bu yuzden her mutasyon icin KAYBOLMASI GEREKEN SINIF yazilir
    # ve once ORIJINALIN o sinifi FIILEN URETTIGI dogrulanir (bos iddia olmasin).
    #
    # ⚠️ CAPA METINLERI PARCALI YAZILIR: capa duz literal olsaydi bu tablonun KENDISI kaynakta
    # ikinci bir eslesme uretir ve "capa yok/cok" dalina duserdi.
    mutasyonlar = [
        ("MU1 fiziksel liste karsilastirmasi olduruldu (fazla tahsilat gorulmez)",
         "            if c[1] " + "!= lk:", "            if False:",
         dict(iyi), dict(sapma_sahne), "SAPMA"),
        ("MU2 NESIL ekseni olduruldu (bayat paket gorulmez)",
         "        elif c is not None and c[0] == \"ok\" and y[0] == \"ok\" and c[1] " +
         "!= y[1]:", "        elif False:",
         dict(iyi), nesil, "NESIL"),
        ("MU3 kontrol tabani (ayirt edici guc) olduruldu",
         '            if p["kombinasyon"] == "en-pahali" and c[1] ' + "<= lk:",
         "            if False:", dict(kor), dict(kor), "AYIRT-EDICI-YOK"),
        ("MU4 REPO-KIRIK ekseni olduruldu (depodaki kirik kural gorulmez)",
         '        if (p["sinif"] == "FIZIK' + 'SEL" and not kahin_hatasi and y is not None',
         "        if (False and y is not None", dict(ikisi), dict(ikisi), "REPO-KIRIK"),
        ("MU5 ariza -> PARITE'ye cevrildi (sessiz yesil)",
         '    if ariza:\n        return ("OLCULEMEDI", satirlar)', "    if False:\n        pass",
         dict(iyi), hata, None),
    ]
    for ad, capa, yerine, my, mc, kayip in mutasyonlar:
        if oz.count(capa) != 1:
            kirmizi += 1
            ham.append("    ❌ MUTASYON CAPASI YOK/COK (nobet yeniden yazilmis): " + ad)
            continue
        d_o, s_o = karsilastir(problar, liste, my, mc)
        if kayip is not None and not any(x[0] == kayip for x in s_o):
            kirmizi += 1
            ham.append("    ❌ BOS IDDIA: " + ad + " -> ORIJINAL '" + kayip + "' uretmiyor")
            continue
        if kayip is None and d_o != "OLCULEMEDI":
            kirmizi += 1
            ham.append("    ❌ BOS IDDIA: " + ad + " -> ORIJINAL OLCULEMEDI demiyor (" +
                       str(d_o) + ")")
            continue
        ns = {"__name__": "fck_mutant", "__file__": os.path.abspath(__file__)}
        exec(compile(oz.replace(capa, yerine), "<fck-mutant>", "exec"), ns)
        d_m, s_m = ns["karsilastir"](problar, liste, my, mc)
        if kayip is None:
            sessiz = (d_m != "OLCULEMEDI")
        else:
            sessiz = not any(x[0] == kayip for x in s_m)
        if not sessiz:
            kirmizi += 1
            ham.append("    ❌ OLU IDDIA: " + ad + " -> mutant HALA konusuyor (" +
                       str(d_m) + ")")
        else:
            ham.append("    ✅ " + ad + " -> mutant sessiz gecti (nobet YUK TASIYOR)")

    # ---- (D) GERCEK KATALOG + YEREL KAHIN (offline ama node ISTER)
    ham.append("  (D) GERCEK KATALOG + YEREL KAHIN (offline, node)")
    try:
        with open(URUNLER_VARSAYILAN, encoding="utf-8") as f:
            urunler = json.load(f)
    except Exception as e:
        urunler = None
        kirmizi += 1
        ham.append("    ❌ urunler.json okunamadi — " + str(e))
    if urunler is not None:
        # OKAN 6 Eki 2026: fiziksel sinif SILINDI -> gercek katalogdan fiziksel orneklem
        # ALINAMAZ. Bacak "katalogda fiziksel = 0" iddiasina doner; fiziksel fiyatlama
        # (liste fiyati / carpan yok) FIKSTURLU bolumlerde (A/B/C/E) AYNEN olculur.
        iddia("D1 gercek katalogda tur=fiziksel = 0 (Okan 6 Eki, sinif silindi)",
              katalog_fiziksel_ihlali(urunler) is None, katalog_fiziksel_ihlali(urunler))
        iddia("D1-N NEGATIF KONTROL: kataloga 1 fiziksel kayit donunce KIRMIZI",
              katalog_fiziksel_ihlali(urunler + [{"id": "sinama-fiziksel-donus",
                                                 "tur": TUR_FIZIKSEL}]) is not None)
        g_problar, g_kayitlar = orneklem_sec(urunler)
        iddia("D2 kontrol tabani (baski) secildi ve fiziksel URUN DEGIL",
              any(p["sinif"] == "BASKI" for p in g_problar)
              and not any(p["sinif"] == "FIZIKSEL" for p in g_problar))
        g_liste, g_yerel = yerel_kahin(g_problar, g_kayitlar, node=node)
        if g_yerel.get("__hata__"):
            kirmizi += 1
            ham.append("    ❌ YEREL KAHIN KOSMADI (fail-closed) — " + str(g_yerel["__hata__"]))
            ham.append("       deploy.yml setup-node BLOKLAYICI on-kosuldur; node olmadan "
                       "bu kol yesil SAYILMAZ.")
        else:
            kon = [p for p in g_problar
                   if p["sinif"] == "BASKI" and p["kombinasyon"] == "en-pahali"]
            iddia("D4 depo kodu BASKI urununde carpani UYGULUYOR (kontrol tabani anlamli)",
                  bool(kon) and all(g_yerel.get(p["anahtar"], ("?",))[0] == "ok"
                      and g_yerel[p["anahtar"]][1] > (g_liste.get(p["id"]) or 0) for p in kon),
                  [(p["anahtar"], g_yerel.get(p["anahtar"]), g_liste.get(p["id"]))
                   for p in kon])

    # ---- (E) ALARM KABLOSU: CI durum etiketi + damga kosulu (ONCE-KIRMIZI)
    # 🔴 NEDEN AYRI BOLUM: canli kol BUGUN YESIL. "Alarm calisiyor" iddiasi canli kosumla
    # KANITLANAMAZ; bayat paket senaryosu ancak FIKSTURLE gosterilebilir. Buradaki iddialar
    # tam olarak 1 Agu'da olculen hali (canli carpan uyguluyor, depo HEAD'i uygulamiyor)
    # is akisinin OKUDUGU ETIKETE kadar takip eder.
    ham.append("  (E) ALARM KABLOSU — durum etiketi + damga kosulu (once-kirmizi)")
    d_p, s_p = karsilastir(problar, liste, dict(iyi), dict(iyi))
    iddia("E1 PARITE -> etiket 'parite' (damga YALNIZ burada dogar)",
          DURUM_ETIKET[d_p] == "parite" and DURUM_KOD[d_p] == 0, d_p)

    # 1 AGU'DA CANLIDA OLCULEN HAL: fiziksel uruntte canli x1,840, depo HEAD'i liste.
    d_d, s_d = karsilastir(problar, liste, dict(iyi), bozuk)
    iddia("E2 BAYAT PAKET (canli carpan, depo HEAD'i temiz) -> etiket 'drift' + rc 1",
          DURUM_ETIKET[d_d] == "drift" and DURUM_KOD[d_d] == 1, d_d)
    d_n, s_n = karsilastir(problar, liste, dict(iyi), nesil)
    iddia("E2b FIYAT KURALINDAN BAGIMSIZ bayatlik (baski urununde nesil farki) -> 'drift'",
          DURUM_ETIKET[d_n] == "drift" and DURUM_KOD[d_n] == 1, d_n)

    d_o, s_o = karsilastir(problar, liste, dict(iyi), hata)
    iddia("E3 AG/UC ERISILEMEDI -> etiket 'olculemedi' + rc 2 (SESSIZ YESIL YOK)",
          DURUM_ETIKET[d_o] == "olculemedi" and DURUM_KOD[d_o] == 2, d_o)

    # 🔴 DAMGA KOSULU: is akisi `steps.olcum.outputs.durum == 'parite'` okur. Bu tabloda
    # "parite" degerini uretebilen TEK durum PARITE olmali; aksi halde DRIFT ya da
    # OLCULEMEDI bir kosum damga dogurur ve nabiz kapisi SIFIR olcumu "denetim yapildi"
    # sanardi (uzlastiricinin 20:47Z dersi).
    iddia("E4 'parite' etiketini ureten TEK durum PARITE (damga sifir olcumu damgalayamaz)",
          [k for k, v in DURUM_ETIKET.items() if v == "parite"] == ["PARITE"],
          DURUM_ETIKET)
    iddia("E4b uc durumun UCU DE ayri etiket tasir (etiket carpismasi yok)",
          len(set(DURUM_ETIKET.values())) == len(DURUM_ETIKET)
          and set(DURUM_ETIKET) == set(DURUM_KOD),
          DURUM_ETIKET)

    # GERCEK DOSYA YAZIMI: is akisinin okudugu `$GITHUB_OUTPUT` satiri BIREBIR olculur.
    with tempfile.TemporaryDirectory() as gecici:
        cikti = os.path.join(gecici, "gh-output")
        ozet = os.path.join(gecici, "gh-summary")
        sahte_ortam = {"GITHUB_OUTPUT": cikti, "GITHUB_STEP_SUMMARY": ozet}
        etiket, yazilan = gh_yaz(d_d, s_d, problar, "http://ornek/uc", sahte_ortam)
        with open(cikti, encoding="utf-8") as f:
            cikti_metin = f.read()
        with open(ozet, encoding="utf-8") as f:
            ozet_metin = f.read()
        iddia("E5 $GITHUB_OUTPUT satiri BIREBIR 'durum=drift'",
              cikti_metin == "durum=drift\n" and etiket == "drift" and yazilan == 2,
              repr(cikti_metin))
        iddia("E6 ozet bayat pakette NE YAPILACAGINI soyler (yeniden yayinla)",
              "yeniden yayinla" in ozet_metin.lower()
              and "CANLI FIYAT YOLU SAPMIS" in ozet_metin, ozet_metin[:200])
        iddia("E6b ozet 'bu kirmizi yayini durdurmaz' sozlesmesini YAZAR",
              "durdurmaz" in ozet_metin, ozet_metin[-200:])
        # OLCULEMEDI de AYRI bir ozet uretmeli (yesil ozet DEGIL).
        etiket2, _ = gh_yaz(d_o, s_o, problar, "http://ornek/uc", sahte_ortam)
        with open(cikti, encoding="utf-8") as f:
            cikti2 = f.read()
        iddia("E7 OLCULEMEDI ayri satir yazar ('durum=olculemedi'), 'parite' YAZMAZ",
              cikti2.endswith("durum=olculemedi\n") and etiket2 == "olculemedi",
              repr(cikti2))
    # Ortam degiskeni YOKKEN yazma denemesi olmamali (yerel kosum yan etkisiz).
    _e, y0 = gh_yaz(d_p, s_p, problar, "http://ornek/uc", {})
    iddia("E8 ortam degiskeni yokken HICBIR dosya yazilmaz (yerel kosum yan etkisiz)",
          y0 == 0, y0)

    # ---- (F) SINIF-YOK RAPORU: OLCULEMEDI DEGIL, YESIL (Okan 6 Eki 2026)
    # `rapor()`'in `else` koluna dusmesi "SONUC: ⚪ OLCULEMEDI" basiyordu — yanlis:
    # fiziksel sinif SILINDIYSE (Okan 6 Eki) carpan sorusu konusuz ve olculen iddia
    # "sinif geri gelmedi"dir. Rapor metni OLCULEMEDI DEMEZ, SINIF der.
    ham.append("  (F) SINIF-YOK RAPORU")
    _buf = io.StringIO()
    _eski_stdout = sys.stdout
    sys.stdout = _buf
    try:
        _rc = rapor("SINIF-YOK", [], [], "http://ornek/uc")
    finally:
        sys.stdout = _eski_stdout
    _rapor = _buf.getvalue()
    iddia("F1 SINIF-YOK raporu 'OLCULEMEDI' icermez (parite kanitlanmadi demiyor)",
          "OLCULEMEDI" not in _rapor, _rapor)
    iddia("F2 SINIF-YOK raporu 'SINIF' icerir (sinif geri gelmedi iddiasi gorunur)",
          "SINIF" in _rapor, _rapor)
    iddia("F3 SINIF-YOK raporu YESIL der ve rc 0 (DURUM_KOD degismedi)",
          "YESIL" in _rapor and _rc == 0 and DURUM_KOD["SINIF-YOK"] == 0, _rapor)

    print("\n".join(ham))
    print("-" * 70)
    print("SONUC: YESIL ✅ (kendini test)" if kirmizi == 0
          else "SONUC: KIRMIZI ❌ — %d iddia kaldi" % kirmizi)
    return 0 if kirmizi == 0 else 1


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--uc", default=UC_VARSAYILAN)
    ap.add_argument("--urunler", default=URUNLER_VARSAYILAN)
    ap.add_argument("--adet", type=int, default=ADET_VARSAYILAN,
                    help="ornekleme alinan fiziksel urun sayisi")
    ap.add_argument("--gecikme", type=float, default=GECIKME_VARSAYILAN,
                    help="istekler arasi bekleme (FIYAT_RATE_LIMIT 60/60 sn)")
    ap.add_argument("--node", default=None, help="node ikili yolu (varsayilan: $NODE ya da node)")
    ap.add_argument("--sessiz", action="store_true", help="yalniz cikis kodu")
    ap.add_argument("--gh-ozet", action="store_true", dest="gh",
                    help="durumu $GITHUB_OUTPUT (durum=...) ve $GITHUB_STEP_SUMMARY'ye yaz "
                         "(zamanlanmis alarm is akisi bunu okur)")
    ap.add_argument("--kendini-test", action="store_true", dest="kendini")
    a = ap.parse_args(argv)
    if a.kendini:
        return kendini_test(node=a.node)
    with open(a.urunler, encoding="utf-8") as f:
        urunler = json.load(f)
    problar, kayitlar = orneklem_sec(urunler, a.adet)
    sinif_ihlali = katalog_fiziksel_ihlali(urunler)
    if sinif_ihlali is None:
        # OKAN 6 Eki 2026: sinif silindi -> olculen iddia "katalogda fiziksel = 0".
        durum, satirlar = "SINIF-YOK", []
    elif not problar:
        durum, satirlar = ("OLCULEMEDI",
                           [("ARIZA", "-", "ORNEKLEMDE FIZIKSEL URUN YOK — katalogda `tur` "
                             "alani dustu mu?")])
    else:
        liste, yerel = yerel_kahin(problar, kayitlar, node=a.node)
        canli = canli_oku(problar, a.uc, a.gecikme)
        durum, satirlar = karsilastir(problar, liste, yerel, canli)
    if sinif_ihlali is not None:
        durum = "DRIFT"
        satirlar = [("SINIF-DONDU", "-", sinif_ihlali)] + list(satirlar)
    # 🔴 OZET RAPORDAN ONCE: bos orneklem yolu da damgasiz kalmali. Eskiden bu dal ERKEN
    # `return` ediyordu; ozet oraya baglanmasaydi "olculecek urun yok" hali is akisinda
    # ETIKETSIZ kalir ve damga kosulu tanimsiz bir cikti uzerinden okunurdu.
    if a.gh:
        gh_yaz(durum, satirlar, problar, a.uc)
    return rapor(durum, satirlar, problar, a.uc, a.sessiz)


if __name__ == "__main__":
    sys.exit(main())
