# rosemaryctl

One entry point for debugging the Redmi Note 10S iOS port. It wraps the two existing
CLIs and does not reimplement them.

## Install

```sh
cargo install --git https://github.com/akshaynexus/iOSPlus10 op10tool
cargo install --git https://github.com/akshaynexus/OneiOS oneios-tool
cargo install --path tools/rosemaryctl     # or: cargo run --manifest-path tools/rosemaryctl/Cargo.toml -- ...
```

`OP10TOOL` and `ONEIOS_TOOL` override the program paths.

## Commands

| Command | Runs | Use |
| --- | --- | --- |
| `rosemaryctl boot-log [N] [--file DUMP] [--out DIR]` | `op10tool bootlog` | read the kernel boot log of the last boots |
| `rosemaryctl panic [--log FILE] [--dir DIR] [-- SYM_ARGS...]` | none, then `oneios-tool sym kernel` | show the newest panic, then symbolize its addresses |
| `rosemaryctl log [--adb] [--usblog PATH]` | `usblog.sh` (native) / `oneios-tool phone log` (hosted) | follow the live console |
| `rosemaryctl ctl ping\|reboot\|bootloader\|...` | `op10tool ctl` | command server over USB |
| `rosemaryctl oneios <tool> ...` | `oneios-tool` | everything else (`sym`, `log`, `image`, `phone`, ...) |

The native boot uses the USB Ethernet console of the kernel (UDP 5140 log, 5141 commands);
`usblog.sh` configures the host address and is in `akshaynexus/iOSPlus10`
`scripts/debug/`. The hosted path is for a boot under Android/adb.
