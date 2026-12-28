#!/usr/bin/env python3
# EMEKLI - Okan 19 Tem: bu platformda arama YAPILMAZ (parity-backfill'den cikarildi).
"""PRUVO CGTrader toplu listeleme araci (PARALEL + concurrency-safe). IKI MOD:

  SATICI MODU  : bir satici profilinin TUM urunlerini listeler (author-scoped).
     python3 tools/cgt-ekle.py "https://www.cgtrader.com/3d-print-models?author=<satici>" [list|final]
  MARKA MODU   : cgt-ara.py'nin urettigi ADAY URL LISTESINI isler (TUM saticilar, author-scoping YOK).
     python3 tools/cgt-ekle.py --marka [list|final] <url1> <url2> ...
     python3 tools/cgt-ekle.py --marka --kuru  <url1> <url2> ...   # KURU: yazmaz, fiyat+meta gosterir

Amac (her iki mod): urunu siteye LISTELEMEK (satin almadan). Siparis gelince model CGTrader'dan
alinip uretilir. Ucretli kaynak -> `lisans` YOK, atif YOK (ticari mahremiyet). Maliyet (USD) +
link gizli `.urun-kaynaklari.json`'a yazilir.

Her urun PARALEL islenir: fetch + gorsel indir + ICERIK (gorsel secimi + Turkce baslik/aciklama/
kategori/marka) -> thing-icerik.py (emekli motor, ChatGPT aboneliginden; urun basina marjinal maliyet YOK
+ Claude kotasindan ayri) + R2 upload. Yazma: .urunler.lock dosya KILIDI altinda urunler.json'u
O AN yeniden okuyup ekler (stale snapshot degil) -> baska oturum ayni anda yazsa bile EZMEZ.
COMMIT ETMEZ. Sonda gozden gecirme tablosu basar.

FIYAT: TL = round(USD × 100). Aktif indirim JSON-LD'yi sasirtabilir -> INDIRIMSIZ fiyatla dogrula.
STL/olcu YOK (dosya henuz bizde degil).
"""
import collections, concurrent.futures, fcntl, importlib.util, json, os, re, subprocess, sys, tempfile, time

# Kok betigin KENDI konumundan turetilir (tools/<dosya> -> kok = ust dizin).
# Mutlak hardcoded yol CI runner checkout'unda (/home/runner/work/pruvo/pruvo) DOSYA YOK verirdi.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
IMGROOT = os.path.join(ROOT, ".thing-cache")
URUNLER = os.path.join(ROOT, "urunler.json")
KAYNAK = os.path.join(ROOT, ".urun-kaynaklari.json")
LOCK = os.path.join(ROOT, ".urunler.lock")
PY = sys.executable or "python3"
# R2 anahtar turetme TEK KAYNAK (satir-ici kopya YASAK, bkz tools/r2_anahtar.py)
_r2spec = importlib.util.spec_from_file_location("r2_anahtar", os.path.join(TOOLS, "r2_anahtar.py"))
r2k = importlib.util.module_from_spec(_r2spec); _r2spec.loader.exec_module(r2k)
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
WORKERS = int(os.environ.get("PRUVO_WORKERS", "6"))


def fetch(url):
    tmp = os.path.join(tempfile.gettempdir(), "cgt_%d.html" % (abs(hash(url)) % 10**8))
    subprocess.run(["curl", "-sSL", "-A", UA, url, "-o", tmp], check=False)
    return open(tmp, encoding="utf-8", errors="ignore").read() if os.path.exists(tmp) else ""


def profil_urunleri(profil_url):
    urls, seen = [], set()
    for page in range(1, 12):
        sep = "&" if "?" in profil_url else "?"
        html = fetch(profil_url + "%spage=%d" % (sep, page))
        if not html:
            break
        found = re.findall(r'/3d-print-models/[a-z0-9-]+/[a-z0-9-]+/[a-z0-9-]+', html)
        yeni = [u for u in dict.fromkeys(found) if u not in seen]
        if not yeni:
            break
        for u in yeni:
            seen.add(u); urls.append("https://www.cgtrader.com" + u)
        time.sleep(1.0)
    return urls


def ld_urun(html):
    """Sayfadaki TUM ld+json bloklarindan Product dugumunu dondurur (yoksa None).
    31 Eki 2026: CGTrader JSON-LD'yi `@graph` dizisine tasidi (WebPage + Product + ...);
    eski kod yalniz ILK blogun KOK nesnesini okuyordu -> baslik "?", fiyat bos."""
    for blok in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S):
        try:
            veri = json.loads(blok.strip())
        except Exception:
            continue
        yigin = veri if isinstance(veri, list) else [veri]
        while yigin:
            n = yigin.pop(0)
            if not isinstance(n, dict):
                continue
            if isinstance(n.get("@graph"), list):
                yigin.extend(n["@graph"])
            tip = n.get("@type")
            if tip == "Product" or (isinstance(tip, list) and "Product" in tip):
                return n
    return None


def indirim_yuzdesi(html):
    """Gorunur indirim rozeti (`>-50%<`). 31 Eki 2026: eski `-(\\d{1,2})%` sayfadaki CSS'i
    (`translateX(-50%)`) indirim sanip final modda fiyati YARIYA dusuruyordu."""
    pcts = re.findall(r'>\s*-(\d{1,2})\s*%\s*<', html)
    return int(collections.Counter(pcts).most_common(1)[0][0]) if pcts else 0


def urun_verisi(url, author=None):
    html = fetch(url)
    if not html:
        return None
    if author and ("/designers/" + author).lower() not in html.lower():   # slug kucuk harf olabilir
        return {"_yanlis_yazar": True}
    d = ld_urun(html)
    baslik = usd = None
    if d:
        baslik = (d.get("name") or "").split("|")[0].strip() or None
        off = d.get("offers") or {}
        off = off if isinstance(off, dict) else (off[0] if off else {})
        usd = off.get("price") or off.get("lowPrice")   # LISTE (indirimsiz) fiyati
    disc = indirim_yuzdesi(html)
    imgs = re.findall(r'https://img-new\.cgtrader\.com/items/(\d+)/[a-z0-9]+/[a-z0-9-]+\.(?:webp|jpg|png)', html)
    galeri = list(dict.fromkeys(re.findall(
        r'https://img-new\.cgtrader\.com/items/\d+/[a-z0-9]+/[a-z0-9-]+\.(?:webp|jpg|png)', html)))
    return {"itemid": imgs[0] if imgs else None, "baslik": baslik, "usd": usd, "disc": disc,
            "galeri": galeri, "link": url}


def indir_gorseller(itemid, galeri, n=6):
    d = os.path.join(IMGROOT, "cgt-" + itemid); os.makedirs(d, exist_ok=True)
    saved = []
    for u in galeri:
        if len(saved) >= n:
            break
        raw = os.path.join(tempfile.gettempdir(), "cgtimg_%d" % (abs(hash(u)) % 10**8))
        subprocess.run(["curl", "-sSL", "-A", UA, u, "-o", raw], check=False)
        if not os.path.exists(raw) or os.path.getsize(raw) < 4000:
            continue
        jpg = os.path.join(d, "g%d.jpg" % (len(saved) + 1))
        subprocess.run(["sips", "-s", "format", "jpeg", "-Z", "1400", raw, "--out", jpg],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(jpg):
            saved.append(jpg)
    return d, saved


def sips_upload(local_jpg, key):
    small = os.path.join(tempfile.gettempdir(), "up_" + os.path.basename(key))
    subprocess.run(["sips", "-Z", "1000", "-s", "formatOptions", "80", local_jpg, "--out", small],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    r = subprocess.run([PY, os.path.join(TOOLS, "r2-upload.py"), small, key],
                       capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.strip().startswith("https://"):
            return line.strip()
    return None


def tl_fiyat(usd, disc=0, mode="list"):
    """list = indirimsiz liste × 100 (rhymiespb). final = indirimli × 100 (liste × (1-%)) (3D-Wizzard)."""
    try:
        p = float(usd)
        if mode == "final" and disc:
            p = p * (1 - disc / 100.0)
        return "%d TL" % round(p * 100)
    except Exception:
        return ""


def process_one(url, author, mode="list"):
    """PARALEL calisir; urunler.json'a DOKUNMAZ. Sadece fetch+emekli motor+upload yapip sonuc doner."""
    try:
        v = urun_verisi(url, author)
        if v and v.get("_yanlis_yazar"):
            return {"url": url, "durum": "ATLA: baska satici/oneri"}
        if not v or not v.get("itemid") or not v.get("galeri"):
            return {"url": url, "durum": "HATA: veri/gorsel yok"}
        itemid = v["itemid"]; key = "cgt-" + itemid
        d, imgs = indir_gorseller(itemid, v["galeri"])
        if not imgs:
            return {"url": url, "durum": "HATA: gorsel inmedi"}
        json.dump({"id": key, "baslik": v.get("baslik") or itemid, "tasarimci": "", "lisans": "",
                   "olcu_mm": None, "stl_adet": 0, "gorseller": [os.path.basename(p) for p in imgs]},
                  open(os.path.join(d, "meta.json"), "w"), ensure_ascii=False)
        subprocess.run([PY, os.path.join(TOOLS, "thing-icerik.py"), key], capture_output=True, text=True)
        onerip = os.path.join(d, "oneri.json")
        if not os.path.exists(onerip):
            return {"url": url, "durum": "HATA: emekli motor oneri yok"}
        o = json.load(open(onerip))
        uid = re.sub(r"[^a-z0-9]+", "-", (o.get("baslik") or itemid).lower()).strip("-")[:60] or itemid
        # R2 gorsel anahtari KAYNAK-ID'den (itemid) turer, baslik-slug'indan (uid) DEGIL: iki
        # farkli urun ayni basligi uretse bile anahtarlari cakismaz (bkz tools/gorsel-anahtar-test.py).
        # merge_safe eski yorumu "gorsel URL'leri etkilenmez" der; iste bu yuzden id -itemid ile
        # ayrilirken gorseller ESKI uid anahtarinda kalip EZILIYORDU. uid, JSON id + SEO URL icin kalir.
        # Anahtar tek kaynak r2_anahtar.gkey() ile turetilir (7 Agu 2026 KraL hukmu: CGTrader
        # oneki tiresiz "cgt", bkz tools/r2_anahtar.py); eski satir-ici "cgt-"+itemid kopyasi
        # tireli anahtar uretiyordu, artik yalniz local cache/meta id'si (key) icin kullanilir.
        gkey = r2k.gkey("CGTrader", itemid)
        secili = o.get("sec_gorseller") or sorted(os.path.basename(p) for p in imgs)
        urls = []
        for i, fn in enumerate(secili, 1):
            fp = os.path.join(d, fn)
            if os.path.exists(fp):
                uu = sips_upload(fp, "urunler/%s-%d.jpg" % (gkey, i))
                if uu:
                    urls.append(uu)
        if not urls:
            return {"url": url, "durum": "HATA: yuklenemedi"}
        urun = {"id": uid, "kategori": o.get("kategori", "Otomobil"), "marka": o.get("marka", []),
                "baslik": o.get("baslik", itemid), "aciklama": o.get("aciklama", ""),
                "fiyat": tl_fiyat(v.get("usd"), v.get("disc", 0), mode), "gorseller": urls}   # lisans YOK
        src = {"kaynak": "CGTrader", "link": url, "tur": "satin-alma", "usd_liste": v.get("usd"),
               "indirim_pct": v.get("disc", 0), "fiyat_modu": mode, "itemid": itemid, "baski": "",
               "not": "listeleme; sipariste satin al+uret"}
        return {"url": url, "durum": "STAGED", "urun": urun, "src": src, "itemid": itemid,
                "usd": v.get("usd"), "disc": v.get("disc", 0), "fiyat": urun["fiyat"],
                "kategori": urun["kategori"], "marka": urun["marka"], "gorsel": len(urls),
                "baslik": urun["baslik"]}
    except Exception as e:
        return {"url": url, "durum": "HATA: %s" % str(e)[:120]}


def _atomic_write(path, obj, **kw):
    """json.dump'i once gecici dosyaya yazip os.replace ile devreye alir; yaziyi yarida
    kesen bir crash/kill orijinal dosyayi asla yarim/bozuk birakmaz."""
    tmp = path + ".tmp-" + str(os.getpid())
    with open(tmp, "w") as f:
        if os.path.exists(path):   # hedefin izni korunur (gizli defter 0600 kalir)
            os.chmod(tmp, os.stat(path).st_mode & 0o777)
        json.dump(obj, f, **kw)
    os.replace(tmp, path)


def merge_safe(staged):
    """Dosya KILIDI altinda urunler.json'u O AN okuyup ekler (stale snapshot degil)."""
    lockf = open(LOCK, "w")
    fcntl.flock(lockf, fcntl.LOCK_EX)
    try:
        urunler = json.load(open(URUNLER))
        kaynak = json.load(open(KAYNAK))
        mevcut = {p["id"] for p in urunler}
        yeni = []
        for s in staged:
            urun = s["urun"]; uid = urun["id"]
            if uid in mevcut:                      # o an cakisiyorsa itemid ekle (gorsel URL'leri etkilenmez)
                uid = uid + "-" + s["itemid"]; urun["id"] = uid
            mevcut.add(uid); yeni.append(urun)
            kaynak[uid] = s["src"]
        for u in reversed(yeni):
            urunler.insert(0, u)
        _atomic_write(URUNLER, urunler, ensure_ascii=False, indent=2)
        _atomic_write(KAYNAK, kaynak, ensure_ascii=False, indent=1)
        return len(yeni), len(urunler)
    finally:
        fcntl.flock(lockf, fcntl.LOCK_UN); lockf.close()


def _kosur_ve_raporla(urls, author, mode):
    """PARALEL isle + kilit altinda merge + gozden gecirme tablosu. SATICI ve MARKA modu ortak.
    author=None -> MARKA modu (process_one'daki 'baska satici' kontrolu author None'da atlanir)."""
    print("Islenecek urun:", len(urls), "| paralel worker:", WORKERS, flush=True)
    sonuc = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(process_one, u, author, mode): u for u in urls}
        done = 0
        for f in concurrent.futures.as_completed(futs):
            r = f.result(); sonuc.append(r); done += 1
            print("  (%d/%d) %s %s" % (done, len(urls), r.get("durum"),
                  r["urun"]["id"] if r.get("durum") == "STAGED" else ""), flush=True)
    staged = [s for s in sonuc if s.get("durum") == "STAGED"]
    n, toplam = merge_safe(staged) if staged else (0, "?")
    print("\n" + "=" * 74)
    print("STAGED (commit ETMEDIM — fiyatlari INDIRIMSIZ CGTrader fiyatiyla dogrula):")
    for s in sorted(sonuc, key=lambda x: x.get("durum") != "STAGED"):
        if s.get("durum") == "STAGED":
            print("  ✔ %-38s | %-10s | usd:%s -%d%% -> %s | g:%d | %s"
                  % (s["urun"]["id"], s["kategori"], s["usd"], s["disc"], s["fiyat"], s["gorsel"], s["marka"]))
        else:
            print("  ✘", s["url"], "->", s["durum"])
    print("-" * 74)
    print("%s urun STAGE edildi (fiyat modu: %s), urunler.json toplam %s." % (n, mode, toplam))
    print("SONRAKI: fiyatlari dogrula -> yedekle + commit + push (lisans alani YOK, isimsiz commit).")


def main(profil_url, mode="list"):
    """SATICI MODU — bir satici profilinden urunleri kesfedip isler (author-scoped)."""
    am = re.search(r'author=([a-zA-Z0-9_-]+)', profil_url)
    author = am.group(1) if am else None
    print("SATICI MODU | Profil:", profil_url, "| satici:", author, "| FIYAT MODU:", mode,
          "(list=indirimsiz×100, final=indirimli×100)", flush=True)
    urls = profil_urunleri(profil_url)
    _kosur_ve_raporla(urls, author, mode)


def main_marka(urls, mode="list"):
    """MARKA MODU — cgt-ara.py'nin aday URL listesini isler; author-scoping YOK (TUM saticilar)."""
    print("MARKA MODU | aday URL:", len(urls), "| FIYAT MODU:", mode,
          "(list=indirimsiz×100, final=indirimli×100)", flush=True)
    _kosur_ve_raporla(urls, None, mode)


def kuru(urls, mode="list"):
    """KURU MOD (MARKA): urunler.json'a YAZMAZ, R2/emekli motor CAGIRMAZ. Her aday icin baslik + USD +
    TL(×100) + galeri sayisi dogru geliyor mu gosterir (canli duman testi)."""
    print("KURU MOD (yazma YOK) | aday:", len(urls), "| FIYAT MODU:", mode, "| kaynak: CGTrader\n", flush=True)
    for u in urls:
        v = urun_verisi(u, None)          # author None -> satici kontrolu atlanir
        if not v or not v.get("itemid"):
            print("  ✘ %s -> veri/gorsel yok" % u); print(); continue
        print("  ✔ %s" % u)
        print("     baslik : %s" % (v.get("baslik") or "?")[:70])
        print("     usd    : %s  (indirim -%d%%)" % (v.get("usd"), v.get("disc", 0)))
        print("     TL(×100): %s  [mode=%s]" % (tl_fiyat(v.get("usd"), v.get("disc", 0), mode), mode))
        print("     itemid : %s | galeri gorsel: %d" % (v.get("itemid"), len(v.get("galeri") or [])))
        print()


def kendini_test():
    """Ag YOK: ld_urun + indirim_yuzdesi sentetik sayfalarla. rc 0 = hepsi gecti."""
    def ld(o):
        return '<script type="application/ld+json">' + json.dumps(o) + '</script>'
    urun = {"@type": "Product", "name": "KTM Parca | 3D Print Model",
            "offers": {"@type": "Offer", "price": "2.99", "priceCurrency": "USD"}}
    css = '<style>.a{transform:translateX(-50%)}.b{top:-50%}</style>'
    vakalar = [
        ("@graph icinde Product (31 Eki bicimi)",
         ld({"@context": "https://schema.org/", "@graph": [{"@type": "WebPage", "name": "X"}, urun]}),
         ("KTM Parca", "2.99")),
        ("kok Product (eski bicim)", ld(urun), ("KTM Parca", "2.99")),
        ("liste kok", ld([{"@type": "BreadcrumbList"}, urun]), ("KTM Parca", "2.99")),
        ("Product ikinci blokta", ld({"@type": "Organization"}) + ld(urun), ("KTM Parca", "2.99")),
        ("bozuk blok + gecerli blok", '<script type="application/ld+json">{bozuk</script>' + ld(urun),
         ("KTM Parca", "2.99")),
        ("Product yok", ld({"@type": "WebPage", "name": "X"}), (None, None)),
    ]
    kalan = 0
    for ad, html, bek in vakalar:
        d = ld_urun(html)
        got = ((d.get("name") or "").split("|")[0].strip(), d["offers"]["price"]) if d else (None, None)
        ok = got == bek
        kalan += not ok
        print("  %s %s -> %s" % ("GECTI" if ok else "KALDI", ad, got))
    for ad, html, bek in [("CSS translateX(-50%) indirim DEGIL", css, 0),
                          ("gorunur rozet >-50%<", css + '<span class="d">-50%</span>', 50),
                          ("sayfada yuzde yok", "<p>x</p>", 0)]:
        got = indirim_yuzdesi(html)
        ok = got == bek
        kalan += not ok
        print("  %s %s -> %s" % ("GECTI" if ok else "KALDI", ad, got))
    print("SONUC: %s — %d kaldi" % ("YESIL" if kalan == 0 else "KIRMIZI", kalan))
    return 1 if kalan else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--kendini-test"]:
        sys.exit(kendini_test())
    if not args:
        sys.exit('Kullanim: python3 tools/cgt-ekle.py "<profil url>" [list|final]   (SATICI MODU)\n'
                 '     ya da python3 tools/cgt-ekle.py --marka [--kuru] [list|final] <url1> <url2> ...')
    if args[0] == "--marka":
        rest = args[1:]
        kuru_mod = "--kuru" in rest
        rest = [a for a in rest if a != "--kuru"]
        mode = "list"
        if rest and rest[0] in ("list", "final"):
            mode = rest[0]; rest = rest[1:]
        urls = [a for a in rest if a.startswith("http")]
        if not urls:
            sys.exit("MARKA MODU: en az bir aday URL ver (http...). "
                     "Kuru: --marka --kuru <url...>")
        if kuru_mod:
            kuru(urls, mode)
        else:
            main_marka(urls, mode)
    else:
        mode = args[1] if len(args) > 1 and args[1] in ("list", "final") else "list"
        main(args[0], mode)
