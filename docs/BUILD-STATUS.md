# Build status

2026-12-12, macOS 15.8.3 (x86_64), no Xcode (Command Line Tools only), Rust 1.100.1,
zig 0.17.1. Nothing has run on the phone yet.

## What builds

| Artifact | Size | How |
| --- | --- | --- |
| `mtkloader-mt6785.bin` (and mt6781) | 33,344 B | `ci/build.sh`, clang + LLD |
| `shim.Image` | 139,264 B | `ci/build.sh` |
| `mapple-install` (aarch64 Linux) | 144,976 B | `ci/build.sh`, zig cc |
| `mapple-install-host` (macOS) | 101,432 B | `ci/build.sh`, cc |
| `kernel-mt6785` | 17,191,032 B | `ci/linux/kernel.sh mt6785`, Mach-O 64-bit arm64 |

## Host setup that was needed

- Xcode Command Line Tools (git, clang, make, python3).
- `ld.lld` is not in the CLT: a wrapper over the LLD bundled with Rust provides it.
- zig from ziglang.org for the aarch64-linux-musl installer.
- The XNU harness is `KittenPro/hakios-xnu-kernel`'s `xnu-deps` (`setup.sh --stage1`). It is
  kept at `~/hakios-xnu-kernel` because the workspace path contains a space and the XNU
  makefiles do not quote paths.
- `xnu-deps/hostinc/hostcompat.h` was made to compile on macOS too (guards around
  `program_invocation_short_name`/`getprogname`, `byteswap.h` and the BSD `setmode`/`getmode`).
- Stage 2 (`libfirehose_kernel.a`, `libpthread_kext.a`) is built by hand against this tree's
  `BUILD/obj/EXPORT_HDRS`, then the kernel is relinked.

Builds are made from a clone at `~/rosemary-build/port` for the same space reason.

## Next

Make the solo boot image with `mapple-install chain` (it needs the phone's stock boot
image and DTB), wire the debug console, then `fastboot boot` it - not flash.
