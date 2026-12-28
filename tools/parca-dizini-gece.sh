#!/bin/bash
# parca-dizini-gece.sh — PARCA DOSYA DIZINI gece zinciri (21 Ara 2026, Okan: "gece zincirini simdi kur, bekleme").
#
# Zincir: (1) toplayici Mod B (pruvo-hasat, MaCiT'in betigi; artimli, butceli)
#         (2) yukleyici `tools/parca-dizini.py yukle <ndjson>` (ayri D1 pruvo-parca-dizini)
#         (3) BASARIYLA yuklenen dosya SILINIR. Yukleme hatasi -> dosya KALIR, ertesi gece yeniden denenir.
# Iz birakmaz: veri /private/tmp/parca-dizin/ (gecici), log tek dosya, her kosumda ustune yazilir.
# Calistiran: launchd `com.pruvo.parca-dizini-gece` (makine uykudaysa uyaninca kosar). Sir YOK.
#
# Kurallar:
#  - Baska bir toplayici kosuyorsa (MaCiT'in elle kosumu) zincir HICBIR SEY yapmaz: yari yazilmis dosya yuklenmez.
#  - Zincir bu kosumda toplamadiysa yalniz OLGUN dosyalar yuklenir (>= PARCA_GECE_OLGUN_DK dakikadir
#    degismemis) -> MaCiT'in teslim oncesi jq sayimina pay kalir.
#  - Toplayici F3 butce bayragini (--cu-butce) tanimiyorsa toplama ATLANIR (Cults3D gunluk sinirini
#    korumasiz asmamak icin), yukleme yine yapilir.
# Cikti son satiri: GECE TOPLAMA=<hal> YUKLENEN_DOSYA=<n> YUKLENEN_SATIR=<n> KALAN_DOSYA=<n> HATA=<n> rc=<n>
set -u

KOK="${PARCA_GECE_KOK:-/Users/okan/dev/pruvo}"
HASAT="${PARCA_GECE_HASAT:-/Users/okan/dev/pruvo-hasat}"
DIZIN="${PARCA_GECE_DIZIN:-/private/tmp/parca-dizin}"
PY="${PARCA_GECE_PYTHON:-/opt/homebrew/bin/python3}"
TOPLA="${PARCA_GECE_TOPLA:-1}"               # 0 = toplama yok, yalniz yukle (test)
KURU="${PARCA_GECE_KURU:-0}"                 # 1 = yukleyici --kuru, dosya silinmez
OLGUN_DK="${PARCA_GECE_OLGUN_DK:-60}"
# koseli parantez: desen kendi komut satirini eslemez (grep/pgrep klasik tuzagi)
DESEN="${PARCA_GECE_PGREP_DESEN:-[Pp]ython.*parca_dizin_topla[.]py}"
SURE_SAAT="${PARCA_GECE_SURE_SAAT:-3}"
# Cults3D gunluk hakki ~300 istek (28 Ara 2026: 300 gece + 7 gunduz istekte sinir geldi):
# gece en fazla 150, gunduz ekleme isine ~150 kalir
CU_BUTCE="${PARCA_GECE_CU_BUTCE:-150}"
YUKLEYICI="$KOK/tools/parca-dizini.py"
TOPLAYICI="$HASAT/olcum/parca_dizin_topla.py"
TERIMLER="$HASAT/kalibrasyon/parca-dizin-terimler.txt"

echo "GECE BASLADI $(date '+%Y-%m-%dT%H:%M:%S%z')"
mkdir -p "$DIZIN"
KILIT="$DIZIN/.gece-kilit"
if ! mkdir "$KILIT" 2>/dev/null; then
  echo "GECE TOPLAMA=KILITLI YUKLENEN_DOSYA=0 YUKLENEN_SATIR=0 KALAN_DOSYA=- HATA=0 rc=0"
  exit 0
fi
trap 'rmdir "$KILIT" 2>/dev/null' EXIT

if pgrep -f "$DESEN" >/dev/null 2>&1; then
  echo "BASKA TOPLAYICI KOSUYOR -> dokunulmadi"
  echo "GECE TOPLAMA=BASKA_KOSUM YUKLENEN_DOSYA=0 YUKLENEN_SATIR=0 KALAN_DOSYA=- HATA=0 rc=0"
  exit 0
fi

# (1) TOPLAMA
TOPLAMA="ATLANDI"
if [ "$TOPLA" != "1" ]; then
  TOPLAMA="KAPALI"
elif [ ! -f "$TOPLAYICI" ]; then
  TOPLAMA="ATLANDI_TOPLAYICI_YOK"
elif [ ! -f "$TERIMLER" ]; then
  TOPLAMA="ATLANDI_TERIM_DOSYASI_YOK"
elif ! "$PY" -I "$TOPLAYICI" --help 2>/dev/null | grep -q -- "--cu-butce"; then
  TOPLAMA="ATLANDI_BUTCE_BAYRAGI_YOK"
else
  "$PY" -I "$TOPLAYICI" --terim-dosyasi "$TERIMLER" --durum "$DIZIN/durum.json" --cikti "$DIZIN/" \
        --sure-saat "$SURE_SAAT" --cu-butce "$CU_BUTCE" </dev/null | tail -5
  trc=${PIPESTATUS[0]}
  if [ "$trc" = "0" ]; then TOPLAMA="KOSTU"; else TOPLAMA="HATA_rc$trc"; fi
fi
echo "TOPLAMA=$TOPLAMA"

# (2) YUKLEME + (3) SILME
yuklenen=0; satir=0; hata=0; kalan=0
for f in "$DIZIN"/*.ndjson; do
  [ -e "$f" ] || continue
  if [ "$TOPLAMA" != "KOSTU" ] && [ "$OLGUN_DK" -gt 0 ] && [ -n "$(find "$f" -mmin -"$OLGUN_DK" 2>/dev/null)" ]; then
    echo "TAZE (<${OLGUN_DK} dk) bekletildi: $f"; kalan=$((kalan + 1)); continue
  fi
  if [ "$KURU" = "1" ]; then
    cikti=$(cd "$KOK" && "$PY" "$YUKLEYICI" yukle "$f" --kuru 2>&1); yrc=$?
  else
    cikti=$(cd "$KOK" && "$PY" "$YUKLEYICI" yukle "$f" 2>&1); yrc=$?
  fi
  son=$(printf '%s\n' "$cikti" | grep -E '^YUKLENEN=' | tail -1)
  echo "DOSYA $(basename "$f") rc=$yrc $son"
  # red gerekcesi dosya silinmeden once loga dussun (21 Ara: parti-003 RED=1 gerekcesi kayboldu)
  printf '%s\n' "$cikti" | grep -E '^RED ' | head -20
  if [ "$yrc" = "0" ] && [ -n "$son" ]; then
    n=$(printf '%s' "$son" | sed -E 's/^YUKLENEN=([0-9]+).*/\1/')
    satir=$((satir + n)); yuklenen=$((yuklenen + 1))
    if [ "$KURU" = "1" ]; then kalan=$((kalan + 1)); else rm -f "$f"; fi
  else
    printf '%s\n' "$cikti" | tail -5
    hata=$((hata + 1)); kalan=$((kalan + 1))
  fi
done

if [ "$KURU" != "1" ] && [ "$yuklenen" -gt 0 ]; then
  (cd "$KOK" && "$PY" "$YUKLEYICI" durum 2>&1 | grep -E '^TOPLAM=')
fi
rc=0; [ "$hata" -gt 0 ] && rc=1
case "$TOPLAMA" in HATA_*) rc=1 ;; esac
echo "GECE TOPLAMA=$TOPLAMA YUKLENEN_DOSYA=$yuklenen YUKLENEN_SATIR=$satir KALAN_DOSYA=$kalan HATA=$hata rc=$rc"
exit $rc
