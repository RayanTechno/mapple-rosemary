#!/bin/bash
# Build the MT6785 solo boot image on the host: the steps mka does, without Xcode.
#
#   STOCK_BOOT=<backup of your phone's boot partition> ci/host-mka.sh
#
# Inputs (override with the environment):
#   KERNEL     out/ci/kernel-mt6785        from ci/linux/kernel.sh mt6785
#   LOADER     out/ci/mtkloader-mt6785.bin from ci/build.sh
#   SHIM       out/ci/shim.Image           from ci/build.sh
#   INSTALLER  out/ci/mapple-install-host  from ci/build.sh
#   STOCK_BOOT (required)                  a backup of the phone's boot partition
#   W          out/image                  where the ADT, payload, xnup and boot image go
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-$ROOT/tree}
OUT=${OUT:-$ROOT/out/ci}
W=${W:-$ROOT/out/image}
KERNEL=${KERNEL:-$OUT/kernel-mt6785}
LOADER=${LOADER:-$OUT/mtkloader-mt6785.bin}
SHIM=${SHIM:-$OUT/shim.Image}
INSTALLER=${INSTALLER:-$OUT/mapple-install-host}
STOCK_BOOT=${STOCK_BOOT:?set STOCK_BOOT to a backup of the phone boot partition}
DEV=$TREE/device/xiaomi/rosemary
BM=$TREE/build/mapple
mkdir -p "$W"

# conf KEY FILE: the value of a device.conf/common.conf line (tab separated), like mka's conf.
conf() { awk -F'\t' -v k="$1" '{ for (i = 1; i < NF; i++) if ($i == k) { print $(i + 1); exit } }' "$2"; }
# merge BASE EXTRA: EXTRA's key=value words replace BASE's, or are appended (mka's merge).
merge() {
	local out=" $1 " kv
	for kv in $2; do
		case $out in
		*" ${kv%%=*}="*) out=$(echo "$out" | sed "s| ${kv%%=*}=[^ ]*| $kv|") ;;
		*) out="$out$kv " ;;
		esac
	done
	echo $out
}

ADT_FLAGS=$(conf adt "$DEV/device.conf")
[ "$(conf resize "$DEV/device.conf")" != 1 ] || ADT_FLAGS="$ADT_FLAGS --resize"
CMDLINE=${CMDLINE:-$(merge "$(conf cmdline "$TREE/vendor/mapple/config/common.conf") $(conf cmdline "$DEV/device.conf")" \
	"$(conf "$(conf install "$DEV/device.conf" || echo dev)_cmdline" "$DEV/device.conf")")}
KVER=mapple-mt6785-g$(git -C "$TREE/kernel/mediatek/common" rev-parse --short=8 HEAD)
[ -z "$(git -C "$TREE/kernel/mediatek/common" status --porcelain --untracked-files=no)" ] || KVER=$KVER-dirty

echo "== ADT"
# shellcheck disable=SC2086
python3 "$BM/tools/mkadt.py" "$W/rosemary.adt" --soc="$BM/tools/soc/mt6785.py" --device="$DEV/adt.py" $ADT_FLAGS
echo "== payload ($KVER)"
echo "$CMDLINE"
python3 "$BM/tools/mkpayload.py" "$KERNEL" "$W/rosemary.adt" "$W/xnu.bin" --cmdline "$CMDLINE"
echo "== xnup"
python3 "$BM/tools/mkxnup.py" -o "$W/xnup.bin" --kernel-version "$KVER" shim="$SHIM" xnu="$W/xnu.bin"
echo "== boot image"
SOLO=
[ "$(conf chain "$DEV/device.conf")" != solo ] || SOLO=--no-android
"$INSTALLER" chain "$STOCK_BOOT" "$LOADER" "$W/xnup.bin" $SOLO --out "$W/boot-xnu.img"
