# Boot notes

2026-12-12 and 2026-12-14, Redmi Note 10S (rosemary), boot_a, `fastboot flash boot_a`
then `fastboot --set-active=a`. Nothing here is a working iOS boot yet.

## What was proven on the phone

- `fastboot boot` is refused by this bootloader: `Booting FAILED (usb_read failed with
  status e00002ed)`. Tests use `fastboot flash boot_a` and slot a; slot b (Android) is
  restored with `fastboot --set-active=b`.
- The full chain starts: the shim runs, `mtkloader` jumps into XNU, and XNU panics.
- The shim's own check `LK FB != FB_BASE` halted the first boots: LK's framebuffer is
  `0x7bd20000` (atag,videolfb), the port's console.h had `0x7c716000`. Fixed to LK's.
- A calibration fill (64-row color bands from the shim) maps 1:1 to the panel: base
  `0x7bd20000`, stride 4352, width 1080 are right.
- Text does not render: the shim's 3x font and the kernel's video and framebuffer
  consoles all come out as streaks, while solid fills are perfect. The shim's font table
  and its compiled glyph loop were checked on the host and are correct. Cause unknown.
- The panic text is unreadable on screen in every console.

## Panic log through pstore (2026-12-14)

- The phone's ramoops area is `0x4d010000`, `0xe0000`, attached by Android with
  `ecc: 0/0` (no ECC); the device-tree node has no ECC either. The loader's
  `mtkdbg.h` has the exact layout: records at 0, console at `0x4d09f000`
  (`0x40000`), pmsg at `0x4d0e0000` (`0x10000`), header `sig/start/size` where
  `start` is the next write position.
- `mt6785_ramoops.c` maps it at boot and copies the panic text into the dmesg, pmsg and
  console zones; `ramoopsreset=1` makes the panic warm-reset the phone.
- No XNU record has been read back yet. After a panic and a power-button reset to
  Android, neither the pstore dmesg dump nor pmsg/console held our text, and the phone
  did not reset itself (the boot-arg path or the mapping is not executing as intended).
- Android's own pmsg is rewritten every boot, so pmsg cannot carry the panic.

## Backups (on this Mac, outside git)

- `~/rosemary-build/inputs/boot_a.img`, `boot_b.img`: stock boot images.
- `~/rosemary-backup/partitions-20261212-224448/`: critical partitions (boot, vbmeta,
  dtbo, vendor_boot, lk, md1img, preloader, tee/gz/scp/sspm/spmfw, audio/cam DSP,
  persist, nvram, nvdata, nvcfg, protect1/2, misc, metadata, proinfo, seccfg, frp, efuse
  and the GPT primary/backup), with a SHA-256 manifest.

- The loader's own console output IS readable from Android: after a boot_a attempt,
  `/sys/fs/pstore/console-ramoops-0` starts with the mtkloader banner ("boot: Darwin /
  XNU (requested)", "== mtkloader: Darwin/XNU on realme 8i (MT6781) ==" - the banner
  string is the MT6781 reference's, not the phone's) and its device-tree dump. So DRAM
  survives the power-button reset into Android and the pstore console channel works.
  XNU's write is the part that does not happen yet: its mapping of 0x4d010000 at
  PE_init_platform time is the remaining suspect.

## Next

1. Settle whether a reset keeps DRAM (a warm reset from XNU into fastboot, via misc
   `boot-fastboot`, avoids the power button).
2. Or make text readable without the console: check whether the visible buffer is the
   one being written (a single solid square at a known position, not full-screen bands).
3. Root cause: build the HFS+ root from an IPSW (none on this Mac yet) instead of the
   APFS `xnusys`, which the kernel cannot mount.

## fbdiag (found 2026-12-14, not run yet)

`tree/mapple/loader/mtk/loader/fbdiag.c` is a display diagnostic that runs before Android and
reports where the panel scans, OVL0 layer 0's setup, and whether DRAM survives the watchdog
reset that ends XNU runs (a marker at 0x4d0df000 plus probe patterns). Its `build_fbdiag.sh`
chains it in front of Android's kernel, but `mtk/tools/chainboot.py` and `mkbootimg` are not
in the Open Mapple tree this port assembled, so it cannot be built yet. The loader's
`unpack_bootv2.py` exists; a small chainboot replacement can pack the image from it.
