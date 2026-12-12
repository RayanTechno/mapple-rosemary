# AGENTS.md

iOS on the Redmi Note 10S (`rosemary`, MediaTek Helio G95 / MT6785, Mali-G76 MC4), built on
Open Mapple. This tree is a fork of `KittenPro/mapple-rosemary`; the gathered references
are listed in `REFS.md` and live in `../REFS/`.

## iOSOnAnd tracker

This port is tracked at https://hackios.appaiproxy.com/device/redmi-note-10s.

Follow the iosonand-tracker skill: `.claude/skills/iosonand-tracker/SKILL.md`
(latest at https://hackios.appaiproxy.com/SKILL.md).

- Ask once how tracker updates and release posts should go (`auto`, `ask`, `off`) and keep
  the answer in `~/.config/iosonand/agent-prefs.json` (never committed).
- Update the page after a phone boot or a release, as that answer says; read the prefs
  before each update.
- Always ask and show the file and caption before uploading any image or video.
- Only claim what a log, capture or pushed doc shows; unproven stays unknown.
- No personal data, vendor files or API keys. `cli.mjs`, `TRACKER_QUEUE.md` and `.env*`
  are git-ignored; the tracker token stays in the CLI's saved login or `TRACKER_TOKEN`.

## Language and crate rule

Rust first for every new tool, loader and service; keep a thin C/C++ shim only where Rust
cannot go (XNU itself, IOKit's C++ interfaces, patches to existing C/C++ code, vendor ABIs).

- Use popular crates.io libraries for standard formats and protocols before writing them:
  `uefi`, `android-sparse`, `lzfse_rust`, `lzma-rs`, `flate2`, `zip`, `plist`,
  `simple_asn1`, `object`, `goblin`, `gimli`, `addr2line`, `macos-unifiedlogs`, `ureq`,
  `clap`.
- Import akshaynexus's existing crates from `OneiOS`/`iOSPlus10` as Cargo git dependencies
  (`oneios-image`, `oneios-log`, `oneios-ioslog`, `oneios-sym`, `oneios-ksym`,
  `oneios-phone`, ...) instead of copying their code.
- Install and call the existing CLIs instead of reimplementing them:
  `cargo install --git https://github.com/akshaynexus/iOSPlus10 op10tool` and
  `cargo install --git https://github.com/akshaynexus/OneiOS oneios-tool`.
- Write new code only when neither covers the need, and credit every reused crate with
  its license.
