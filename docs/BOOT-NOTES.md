# Boot notes

2026-12-12, Redmi Note 10S (rosemary), boot_a, `fastboot flash boot_a` then
`fastboot --set-active=a`. Nothing here is a working iOS boot yet.

## What was proven on the phone

- `fastboot boot` is refused by this bootloader: `Booting FAILED (usb_read failed with
  status e00002ed)`. The image was sent OK. Tests use `fastboot flash boot_a` and slot a;
  slot b (Android) is restored with `fastboot --set-active=b`.
- The full chain starts: the shim runs (its red diagnostic screen), and after the
  framebuffer fix the loader jumps into XNU, which panics. That is the same state the base
  repo's STATUS.md describes.
- The shim's own check `LK FB != FB_BASE` halted the first boots: LK's framebuffer is
  `0x7bd20000` (atag,videolfb), while the port's console.h had `0x7c716000`. Fixed.
- A calibration fill (64-row color bands from the shim) maps 1:1 to the panel: base
  `0x7bd20000`, stride 4352, 1080 wide are right.
- Text does not render, though: the shim's 3x font and the kernel's consoles both come out
  as vertical streaks, while solid fills are perfect. The shim's font data and its
  compiled glyph loop were checked on the host (font table correct, assembly correct), so
  the cause is still unknown.
- The panic text on screen is unreadable in both the video console and (with the video
  console disabled) the ADT framebuffer console.

## Backups (on this Mac, outside git)

`~/rosemary-build/inputs/boot_a.img` and `boot_b.img`: 67,108,864-byte stock boot images
(they differ from each other).

## Next

Make the panic readable without the screen: write the panic text into the ramoops/pstore
region (reserved at 0x4d010000, 0xe0000, also used by Android), then read it from Android
(`/sys/fs/pstore` over adb). The exact pstore layout is read from the phone's device tree
first.
