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

## 2026-12-15: what the phone's pstore held (adb, Android slot b, Magisk root)

- `pmsg-ramoops-0` was exactly `CPU: CPU registration timeout @MappleCPU.cpp:145`, with
  no loader header (`=== kept for the host by the kernel: ...`). So an XNU run panicked
  in `MappleCPU::startAll` (iokit/Kernel/arm/MappleCPU.cpp): the 10 s wait for every
  topology CPU to register expired. The loader's own host-keep copy did not run after
  it, or the text would have been replaced.
- `boot_a` on the phone (`dd` of /dev/block/by-name/boot_a, read only) hashes to
  `image-a14/boot-xnu.img` (sha256 64703c840713...), so the panic is the last run's,
  the a14 image. The boot used the payload's own command line ("safe boot ... no boot
  record" in the console): `device.conf`'s `cpus=8`, and the shim's ADT carries all
  eight CPU nodes. So the topology asks for 8 CPUs and fewer than 8 registered.
- The `console-ramoops-0` ring is shared and persistent: the loader appends to it
  across boots (`plog_putc` only resets an invalid or full header) and XNU's panic hook
  writes into it too. Its content mixes runs (a `DBGC` header with the panic text sits
  in the middle, after loader lines), so it cannot be read as one boot's log.
- Android's ramoops parameters, read from
  `/sys/module/ramoops/parameters` on the phone: `mem_address=0x4d010000`,
  `mem_size=0xe0000`, `record_size=0x1000`, `ftrace_size=0x1000`,
  `pmsg_size=0x10000`, `console_size=0x40000`, `ecc=0`. This confirms the zone
  offsets `mt6785_ramoops.c` and mtkdbg.h use: dmesg records `0..0x8f000`, console
  `0x8f000`, ftrace `0xcf000`, pmsg `0xd0000`.
- The pmsg write is proof that `mt6785_ramoops_panic` wrote through a working mapping.
  `pe_init.o`/`debug.o` in the last build reference the two functions, so they were
  compiled in. It does not prove the early `PE_init_platform` mapping: the a14 kernel
  also carries a panic-time retry (`mt6785_ramoops.c`: map on first use when the early
  mapping is absent), which was in the built tree but not in the repo until now. The
  first dmesg record zone (XNU's writes) is still not exposed: `/sys/fs/pstore` lists
  only console and pmsg, and Android has no `/dev/mem`. The loader now prints that
  zone's header and first text at boot, so the next run settles it.
- To tell the early mapping from the retry: the a15 kernel was built without the retry
  (the repo had none), so if a run of it had produced pmsg text the early mapping
  would be proven. Its run left no evidence, so this is still open.
- The loader now reports the dmesg zone; the MappleCPU timeout panic now carries
  `requested`, `selected`, `registered` and a per-core reason string
  (`K` registered, `L` no logical-cpu-id, `R` no/bad reg, `N` logical id past the
  topology, `M` reg disagrees, `I` IOCPU::start failed, `S` no CPU name, `?` never
  reached the driver), since only the panic text reaches the host.
- That diagnostic image (a15) was flashed to boot_a and slot a made active, but the
  phone came back in fastboot and pstore was byte-identical afterwards: the run left
  no evidence (the loader did not write, so it may not have run at all). boot_a was
  reverted to a14 and slot b (Android) restored; a15 stays in ~/rosemary-build.

## Next

1. The CPU registration timeout is the visible XNU blocker: run the new panic and read
   the reason string. If it is `L`, the nubs exist for CPUs the topology left out
   (`cpus=` vs the ADT); if `?`, IOKit matching never reached the driver.
2. Settle whether a reset keeps DRAM (a warm reset from XNU into fastboot, via misc
   `boot-fastboot`, avoids the power button).
3. Or make text readable without the console: check whether the visible buffer is the
   one being written (a single solid square at a known position, not full-screen bands).
4. Root cause: build the HFS+ root from an IPSW (none on this Mac yet) instead of the
   APFS `xnusys`, which the kernel cannot mount.

## fbdiag (found 2026-12-14, not run yet)

`tree/mapple/loader/mtk/loader/fbdiag.c` is a display diagnostic that runs before Android and
reports where the panel scans, OVL0 layer 0's setup, and whether DRAM survives the watchdog
reset that ends XNU runs (a marker at 0x4d0df000 plus probe patterns). Its `build_fbdiag.sh`
chains it in front of Android's kernel, but `mtk/tools/chainboot.py` and `mkbootimg` are not
in the Open Mapple tree this port assembled, so it cannot be built yet. The loader's
`unpack_bootv2.py` exists; a small chainboot replacement can pack the image from it.

## Decisive pstore test (2026-12-15)

XNU was made to fill the pstore console zone with a 250 KB A-Z pattern at boot if
`ml_io_map_wcomb(0x4d010000, 0xe0000)` succeeded. The record read from Android after the
boot_a attempt was still 6,665 bytes of loader text, with no pattern. So the mapping
does not succeed (or the code does not run) in XNU. The loader writes the same physical
address successfully with MMU off. Fix: use a mapping that works at that boot stage -
declare 0x4d010000 in the ADT as a device region and write through the physmap, or move
the writer to a later init point where io_map is usable, then confirm with the same
A-Z test before wiring the panic text.

## Pstore layout and XNU write (2026-12-15, later)

- Android's kernel command line is the authority for the ramoops layout:
  `ramoops.mem_address=0x4d010000 mem_size=0xe0000 console_size=0x40000 pmsg_size=0x10000`
  (dmesg at 0, console at 0x90000, pmsg at 0xd0000). The writer had the console at
  0x8f000 (12 bytes early), from mtkdbg.h; fixed.
- `pmsg-ramoops-0` held `CPU: CPU registration timeout @MappleCPU.cpp:145`, i.e. XNU
  panic text DID reach the pmsg zone at some point. Its age is unknown (pstore survives
  reboots and the file cannot be deleted even as root), so a build marker is now
  prefixed to the text to date future records.
- The console zone still holds only the loader's log after every attempt, and a
  full-zone A-Z fill has never appeared: the console write has never landed.
- The panic screen's text is sheared horizontally, as if the stride used for drawing
  differs from the one the display scans. LK reads the real OVL0 pitch at runtime
  (`mtkloader.c`) and only falls back to `LK_FB_PITCH` (4352); 4352 was never measured.
  A self-test now draws a vertical line and a square with both 4352 and 4320 at panic
  time so a photo shows which one the display scans straight.

## Console readable: the real pitch is OVL0's (2026-12-15, R19)

- The panel's pitch is NOT the ADT's 4352. The loader now reads LK's OVL0 pitch
  register, hands it to XNU as `fbpitch=`, and fbcon uses it: the console text is
  readable (photo). The `LK_FB_PITCH` constants in mtkdbg.h were guesses.
- The loader's own `fb ... pitch ...` line did not survive into the saved log (the
  log is folded head/tail), so the exact number is proven only by the readable
  screen; the register value is the loader's `fb_pitch`.
- With the console readable, the boot showed: all 8 CPUs registered and started
  (`CPU: 8/8 CPUs initialized, SGI1 verified`), the DRAM holes listed for the VM,
  then I2C timeouts to address 0x34 interleaved with audio/PMIC lines. The last
  screen ends in the audio amplifier/PMIC area; whether it is a hang or slow
  probing is unknown.
- `pmsg-ramoops-0` still holds the old 48-byte `CPU: CPU registration timeout`
  record (no build marker): it is stale, from a much older boot - that panic is
  not the current one.
- Milestones M1-M4 (kernel_bootstrap, bsd_init, root mounted, before the init
  exec) are now written to the pmsg zone so any boot, even a hang, says how far
  it got.

## Where the session stopped (2026-12-15, night)

- The console is readable (fbpitch from OVL0), and the boot reaches bsd_init (M2)
  then stops and the hardware watchdog resets the phone in a loop. The last screen
  lines are around the audio bring-up, the MT6366 PMIC ("hwcid 0x5920 is not an
  MT6366") and I2C timeouts to 0x34 (the MT6371 PMU/torch on i2c5, which does not
  answer). Whether the stall is one of those drivers or something after them is
  still unknown.
- The pstore files in Android never change: the pmsg record still holds the old
  48-byte "CPU registration timeout" text even after the kernel wrote "M2" (shown
  on screen with a matching header readback). Either our mapping is not the real
  ramoops area or Android's records are frozen; the console record has been
  byte-identical (6665 bytes) across every boot, which suggests frozen.
- Next step, ready to build: fold the OVL0 pitch into the loader's FIRST log line.
  The head of the console record is always kept, so if the record is live, Android
  will show the exact pitch; if it still shows old text, the record is frozen and
  the pstore console cannot be used as-is.
- The display fix and the fbcon boot-arg override are in ci/patch-kernel.py; the
  loader pitch print/fbpitch pass are in ci/patch-loader.py.

## 2026-12-16: the pstore files are stale; the stall is in the audio bring-up

- The loader's first log line was changed to carry the OVL0 pitch; after a boot,
  Android's console-ramoops-0 still began with the OLD first line. The pstore files
  Android exposes are therefore stale records from an old boot, not this boot's, and
  cannot be used as a channel until that is understood.
- M2-M9 milestones went into bsd_init. The highest one ever printed is M2, and the
  screen ends in mapple_audio_init's PMIC/audio reads (the audio and torch probes are
  started unconditionally from bsd_init, and the torch driver starts from the audio
  one). The I2C timeouts to 0x34 are the MT6371 PMU/torch on i2c5 not answering.
- mapple_audio_init() is now gated behind the boot arg mp_audio_init=1, and the
  milestone prints are loud marker lines, so the next boot shows how far it gets.

## 2026-12-16, night: auto-return, and the creeping boot

- The loader's auto-return design exists upstream: a run is marked NXRN in DRAM
  (0x80000000), and the next loader run after a reset rescues XNU's log and chains
  Android (mtkloader_main). run_shim was clearing the marker to 0 before jumping to
  XNU, so every reset looped back into XNU. It now sets MARK_RUNNING, so a reset
  (watchdog or the power button) should return to Android by itself.
- The boot creeps: photos show M2 -> M18 -> M19 -> M13 -> M20 -> M14 with roughly
  60 s of wall time per step, and the code order is M18, M19, M13, M20, M14. The M14
  region ends with the WNC (WiFi) line. Whether the time goes into the framebuffer
  writes of the milestone itself or into the kernel is being measured with CNTPCT
  stamps around the clear and the text (the next build).
- Android's pstore files are stale (the loader's first line, changed on purpose, never
  appears in console-ramoops-0), so the screen stays the only channel.

## 2026-12-18, night: furthest boot yet, and where it stops

- Booting with `cpus=1` sidesteps the secondary-CPU bring-up that hung
  MappleCPU::startAll (a wait loop whose timeouts depend on the timer, which
  fires very rarely - the loader's notes record a heartbeat of 3 beats in 840 s).
  With one CPU the whole SMP block completes (`1/1 CPUs initialized, SGI1 verified`).
- The milestone list on screen (readable text now, one line per milestone) shows
  the boot walks M2 M10 M12 M18 M19 M13 M20 M14 M21 M23 M24 M25 and stops between
  M25 (bsd_bufferinit) and M26 (vfsinit) - in IOKitInitializeTime() or vfsinit().
  M28 was added right after IOKitInitializeTime to split those two.
- Working channels: the console text is readable (the display pitch came from
  OVL0), and the milestone list gives the progression in one photo.
