# Research: what to reuse, per area

Consolidated from the gathered references (`REFS.md`) on 2026-12-11. Every line names
its source file so it can be checked. Nothing here is proven on this phone unless it says
so.

## Boot chain and debugging

| What | Source to read | Use |
| --- | --- | --- |
| MT6785 loader patches, solo boot image, AVB tail kept | `KittenPro/mapple-rosemary` `ci/patch-loader.py`, `ci/patch-mka.py`, `build/mapple/installer/mapple-install.c` | the start of our image; a first run already reached `Jumping to XNU` (their `docs/STATUS.md`) |
| XNU build without Xcode | `KittenPro/mapple-rosemary` `ci/linux/kernel.sh`, `ci/linux/harness.patch`, `ci/linux/README.md` | kernel build on a Linux host (GitHub Actions) |
| Persistent boot log on userdata | `akshaynexus/iOSPlus10` `patches/xnu/README-bootlog.md`, `0367-negroni-bootlog.patch` | the design to port: last 8 boots survive a lost USB link |
| Panic keeps USB alive | `akshaynexus/iOSPlus10` `patches/xnu/README-panic.md`, `0360-negroni-panic-usb.patch` | the design; its DWC3 transport is Qualcomm-only |
| Live console over USB Ethernet | `akshaynexus/iOSPlus10` `scripts/debug/usblog.sh`, `docs/usb-network.md`, `patches/xnu/README-usb.md` | host side (address, settime, keepalive) and the UDP 5140/5141 protocol |
| Chainloader logs (MTK) | `criollojoel10/hakios-begonia` | ramoops/microSD logging on the same SoC |
| Hosted debug over adb | `akshaynexus/OneiOS` `docs/booter.md`, `kernel/patches/oneios-hosted/README.md`, `tools/oneios-tool/README.md` | only if a hosted boot is ever used; `oneios-tool phone log`, `log`, `ioslog` |

## Memory, board, display, storage

| What | Source | Use |
| --- | --- | --- |
| DRAM map and reservations | `KittenPro/mapple-rosemary` `device/xiaomi/rosemary/docs/BRIEF.md` (live tree dump) | ADT values; validate on the phone |
| DRAM window, framebuffer, OVL0, mutex | same repo `ci/patch-loader.py`, `device.conf` | already in the loader patch |
| Panel, DSI, brightness | `kalpakprod/mt6785-linux` `mt6785-xiaomi-rosemary-display.dtsi` | S6E8FC0 panel, two GPIO rails (14, 127), simple-framebuffer fallback |
| UFS | `kalpakprod/mt6785-linux` (root on UFS), `KittenPro/mapple-rosemary` `device.conf` (`mp_ufslun=2`), `tuxymuxy/ios-begonia` `docs/STORAGE.md` | controller 0x11270000, LUN 2, read-only root first |
| Boot via fastboot | `kalpakprod/mt6785-linux` README (`boot_a` flashing), `tuxymuxy/ios-begonia` `docs/PORTING.md` (temporary boot on begonia) | prefer `fastboot boot`; writes only with an explicit yes |

## Touch, buttons, PMIC

| What | Source | Use |
| --- | --- | --- |
| FT3418 touch | `kalpakprod/mt6785-linux` (works on this phone) | the driver to port |
| GT9885 claim | `LineageOS/android_device_xiaomi_rosemary` `touchscreen.dtsi`, `KittenPro/mapple-rosemary` `device.conf` status | a tree fact, not a measured one: read the controller first |
| Keypad, EINT, PMIC nodes | `KittenPro/mapple-rosemary` `adt.py` (partly ported) | MT6359 path needs the common code's MT6358/6366 drivers checked |

## GPU (Mali-G76 MC4, Bifrost)

| What | Source | Use |
| --- | --- | --- |
| G76 measured on the same SoC | `tuxymuxy/ios-begonia` `docs/GPU.md` | GPU_ID 0x7211, shader mask 0xf, tiler 1, L2 1, MMU 0x2830 (VA48/PA40); power domains MFG0/1 + 4 shader; MT6359 VGPU11 575 mV, SRAM_GPU 850 mV; clock 0x13fbf000 |
| G76 Metal works | `malthiscode/ios-b1lte` (Galaxy S10, G76 MP12, iOS 26) | the Metal-on-G76 path to read |
| Metal front end | `open-mapple/mapple_gpu_mali` | AIR -> NIR path and the Panfrost-DRM-shaped kernel UAPI; its direct ISA compiler is Valhall-only |
| Not for G76 | `ios-begonia` `docs/METAL_INTEGRATION_REVIEW.md` warning, `device.conf` `gpu none` | do not reuse G57 power sequences or the Valhall ISA path |
| Known failures | tracker `gpu-issues` (white widgets = no hardware HEVC encoder; black UI = failing Metal path) | log each symptom with `gpu-issue-add` |

## Wi-Fi, audio, video encode

| What | Source | Use |
| --- | --- | --- |
| Wi-Fi gen4m | `kalpakprod/mt6785-linux` (works on this phone), CONNSYS 0x18002000, MT6631 | hardware reference; no XNU driver exists yet |
| Audio | `kalpakprod/mt6785-linux` (sound card registers; DSP firmware stalls), MT6359 + AW87xxx | late step |
| HEVC encoder for widgets | `akshaynexus/OneiOS` `kernel/patches/oneios-hosted/codec/README.md`, `runtime/bridges/encoder` | the design to back VideoToolbox with the phone's encoder |
