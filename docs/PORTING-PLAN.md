# Porting plan: iOS on the Redmi Note 10S (rosemary)

Approved 2026-12-11. Base: Open Mapple, forked from `KittenPro/mapple-rosemary`.

## What the research found

### The phone
- Redmi Note 10S / POCO M5s, `rosemary` (M2101K7BL/BNY/BG/BI), MediaTek Helio G95,
  **MT6785V/CD**: 2x Cortex-A76 @ 2.05 GHz + 6x Cortex-A55 @ 2.0 GHz (the vendor dts
  wrongly says A75), GICv3, 13 MHz timer, PSCI over SMC.
- GPU: **Mali-G76 MC4** (Bifrost, product 0x7211) at 0x13040000, mfgcfg 0x13fbf000;
  Panfrost in Mesa and mainline Linux supports it. Measured on begonia (same SoC):
  GPU_ID 72110000, shader mask 0xf, tiler 1, L2 1, MMU features 0x2830 (VA48/PA40).
- UFS 2.2 at 0x11270000, A/B slots, LPDDR4X. XNU DRAM window 0xffe00000 + 0xbe200000.
- Display: 1080x2400 AMOLED `dsi_panel_k7_38_0c_0a_fhdp_video`, LK framebuffer
  0x7bd20000 (vram 0x22e0000, pitch 4352), OVL0 0x14008000.
- Touch: vendor dts says Goodix GT9885; mainline mt6785-linux drives **FT3418** and it
  works on this phone: read the controller on the device before choosing a driver.
- Wi-Fi/BT: CONNSYS at 0x18002000, MT6631; mainline drives it ("gen4m") and Wi-Fi works.
- MT6359 PMIC (VGPU11 575 mV, SRAM_GPU 850 mV), MT6360 charger/flash, MT6359 audio codec
  with AW87xxx amplifier, ADSP, SCP, modem.
- Bootloader: Xiaomi LK, unlockable (wipes data); `fastboot boot` was used on the same-chip
  Redmi Note 8 Pro, `fastboot flash boot_a` works on rosemary.

### The tracker (https://hackios.appaiproxy.com/device/redmi-note-10s)
- This phone: boot works (Reddit claim, iOS 16.7, CPU rendering), touch and GPU in
  progress; no repos or porting records.
- Closest port: **Redmi Note 8 Pro (`begonia`, same MT6785 + Mali-G76 MC4)**,
  `tuxymuxy/ios-begonia`: iOS 16, touch works, GLES through Mesa Panfrost (~4.19 fps);
  `kKekerem/begonia-ios` (iOS 18), `criollojoel10/hakios-begonia` (chainloader, logs).
- Same chip family: `redmi-note-9`/`merlinx` (MT6768, UniXNU record, GPU implemented).
- Same GPU generation: Galaxy S10 (`b1lte`, Mali-G76 MP12) with working Metal on iOS 26;
  `realme-8i` (MT6781) and `s20` (Mali-G77) as Metal/Panfrost references.
- Known graphics failures: white widgets need a hardware HEVC encoder
  (VideoToolbox backed by MediaCodec); black UI means a failing Metal path; GPU faults
  need recovery and logging.

### What already exists for this phone
`KittenPro/mapple-rosemary` (MIT): the rosemary Open Mapple overlay. XNU builds on
Linux, the loader patches are MT6785, a solo boot image is made, and a first run reached
`Jumping to XNU` with an unreadable red panic screen. Touch, GPU, CONNSYS and the MT6359
key path are unported; its `device.conf` sets `gpu none` because `mapple_gpu_mali` targets
Valhall (G57), while ours is Bifrost (G76).

## Base
Open Mapple (`open-mapple/manifest`), port repo = fork of `KittenPro/mapple-rosemary`
main at 2e1f2b5. References and commits: `REFS.md`.

## Steps
0. Prerequisites: Rust, gh, Xcode command line tools, GitHub login; unlock is already
   done. Nothing is flashed without an explicit yes.
1. Workspace and first commit: references in REFS/, tracker skill, .gitignore,
   AGENTS.md, `tools/rosemaryctl`, REFS.md, this plan.
2. Tracker: login, repo-add OWNER/REPO --device redmi-note-10s, repo-lineage
   (fork-of KittenPro/mapple-rosemary; uses open-mapple/manifest, tuxymuxy/ios-begonia,
   kalpakprod/mt6785-linux, akshaynexus/iOSPlus10, akshaynexus/OneiOS), status-set the
   first areas in progress.
3. First image with debugging: assemble, build loader/shim/installer, build XNU on Linux
   (CI), then `fastboot boot` (not flash) with a readable console: mtkloader console,
   XNU early console on the MTK UART, persistent boot log on userdata (idea of iOSPlus10
   patch 0367), panic kept alive over USB (0360 idea; the negroni DWC3 transport is a
   reference, the MTK gadget is new). `rosemaryctl boot-log`/`panic`/`log` reads it.
4. Memory map and board: validate the ADT, DRAM window, ramoops (0x4d010000), keypad,
   EINT, PMIC, GPIO, I2C against the live phone.
5. Screen: inherited LK framebuffer first, then DSI/OVL0.
6. Storage: UFS, read-only root first; the HFS+ root from the user's IPSW; writing
   userdata erases Android data (ask first).
7. Touch and buttons: the real touch controller, MT6359 keypad.
8. GPU: G76 through Mesa Panfrost + NIR; reuse begonia's G76 power/clock work, the
   mapple_gpu_mali front end and S10's Metal-on-G76; record every symptom in gpu-issues.
9. Wi-Fi/BT: CONNSYS/MT6631 (new XNU driver, mainline as reference).
10. Audio: MT6359 + AW87xxx (mainline says the DSP firmware stalls).
11. Later: video encode, camera, modem, sensors, battery, fingerprint.
