//! rosemaryctl: one entry point for debugging the Redmi Note 10S iOS port.
//!
//! It wraps the two existing CLIs instead of reimplementing them:
//! - `op10tool` (akshaynexus/iOSPlus10): boot logs of the last boots, USB command server;
//! - `oneios-tool` (akshaynexus/OneiOS): symbolization, session logs, phone staging.
//!
//! Install them with:
//!   cargo install --git https://github.com/akshaynexus/iOSPlus10 op10tool
//!   cargo install --git https://github.com/akshaynexus/OneiOS oneios-tool

use anyhow::{bail, Context, Result};
use clap::{Args, Parser, Subcommand};
use std::path::{Path, PathBuf};
use std::process::Command;

#[derive(Parser)]
#[command(
    name = "rosemaryctl",
    version,
    about = "Redmi Note 10S (rosemary) iOS port: one entry point over op10tool and oneios-tool"
)]
struct Cli {
    #[command(subcommand)]
    cmd: Cmd,
}

#[derive(Subcommand)]
enum Cmd {
    /// Kernel boot log of the last boots (op10tool bootlog ARGS...)
    BootLog(Passthrough),
    /// Show the newest panic; arguments after `--` go to `oneios-tool sym kernel`
    Panic(PanicArgs),
    /// Live console: usblog.sh over USB (native) or oneios-tool phone log (hosted)
    Log(LogArgs),
    /// Command to the kernel USB command server (op10tool ctl ARGS...)
    Ctl(Passthrough),
    /// Anything else oneios-tool does (sym, log, image, phone, ...)
    Oneios(Passthrough),
}

#[derive(Args)]
struct Passthrough {
    #[arg(trailing_var_arg = true, allow_hyphen_values = true)]
    args: Vec<String>,
}

#[derive(Args)]
struct PanicArgs {
    /// The boot log to read (default: the newest bootlog-*.txt in --dir)
    #[arg(long)]
    log: Option<PathBuf>,
    /// Where the boot logs are (op10tool bootlog --out)
    #[arg(long, default_value = "logs")]
    dir: PathBuf,
    /// Arguments to `oneios-tool sym kernel` (for example --kernel out/kernel/kernel.kc)
    #[arg(last = true)]
    sym: Vec<String>,
}

#[derive(Args)]
struct LogArgs {
    /// Hosted boot: read the phone logs over adb (oneios-tool phone log)
    #[arg(long)]
    adb: bool,
    /// Path to usblog.sh (native boot; default USBLOG_SH or
    /// ../REFS/akshaynexus-iOSPlus10/scripts/debug/usblog.sh)
    #[arg(long)]
    usblog: Option<PathBuf>,
    /// Extra arguments for the chosen command
    #[arg(trailing_var_arg = true, allow_hyphen_values = true)]
    rest: Vec<String>,
}

fn main() -> Result<()> {
    match Cli::parse().cmd {
        Cmd::BootLog(p) => run(&tool("OP10TOOL", "op10tool"), &with("bootlog", p.args)),
        Cmd::Ctl(p) => run(&tool("OP10TOOL", "op10tool"), &with("ctl", p.args)),
        Cmd::Oneios(p) => run(&tool("ONEIOS_TOOL", "oneios-tool"), &p.args),
        Cmd::Log(a) => log(a),
        Cmd::Panic(a) => panic(a),
    }
}

/// The program to run: an environment override if it is set, else the name on PATH.
fn tool(env: &str, name: &str) -> String {
    match std::env::var(env) {
        Ok(v) if !v.trim().is_empty() => v,
        _ => name.to_string(),
    }
}

fn with(first: &str, rest: Vec<String>) -> Vec<String> {
    let mut v = vec![first.to_string()];
    v.extend(rest);
    v
}

fn run(program: &str, args: &[String]) -> Result<()> {
    let status = Command::new(program)
        .args(args)
        .status()
        .with_context(|| {
            format!(
                "cannot start `{program}`; install it with cargo install --git (see the README) or set OP10TOOL / ONEIOS_TOOL"
            )
        })?;
    if !status.success() {
        bail!("`{program} {}` exited with {status}", args.join(" "));
    }
    Ok(())
}

fn log(a: LogArgs) -> Result<()> {
    if a.adb {
        return run(&tool("ONEIOS_TOOL", "oneios-tool"), &with("phone", with("log", a.rest)));
    }
    let script = a
        .usblog
        .or_else(|| std::env::var_os("USBLOG_SH").map(PathBuf::from))
        .unwrap_or_else(|| PathBuf::from("../REFS/akshaynexus-iOSPlus10/scripts/debug/usblog.sh"));
    if !script.is_file() {
        bail!(
            "usblog.sh not found at {}; pass --usblog PATH or set USBLOG_SH (it is in akshaynexus/iOSPlus10 scripts/debug/)",
            script.display()
        );
    }
    let mut args = vec![script.display().to_string()];
    args.extend(a.rest);
    run("sh", &args)
}

fn panic(a: PanicArgs) -> Result<()> {
    let log = match a.log {
        Some(p) => p,
        None => newest_bootlog(&a.dir)?,
    };
    let text = std::fs::read_to_string(&log).with_context(|| format!("read {}", log.display()))?;
    let lines: Vec<&str> = text.lines().collect();
    match lines.iter().rposition(|l| l.to_ascii_lowercase().contains("panic")) {
        Some(i) => {
            println!("== {} (panic at line {})", log.display(), i + 1);
            for l in &lines[i.saturating_sub(8)..] {
                println!("{l}");
            }
        }
        None => {
            println!("== {} (no panic line; tail)", log.display());
            for l in lines.iter().rev().take(60).rev() {
                println!("{l}");
            }
        }
    }
    if !a.sym.is_empty() {
        run(&tool("ONEIOS_TOOL", "oneios-tool"), &with("sym", with("kernel", a.sym)))?;
    }
    Ok(())
}

fn newest_bootlog(dir: &Path) -> Result<PathBuf> {
    let mut best: Option<(std::time::SystemTime, PathBuf)> = None;
    for entry in std::fs::read_dir(dir).with_context(|| format!("read {}", dir.display()))? {
        let path = entry?.path();
        let name = match path.file_name().and_then(|n| n.to_str()) {
            Some(n) => n,
            None => continue,
        };
        if !(name.starts_with("bootlog-") && name.ends_with(".txt")) {
            continue;
        }
        let time = path.metadata()?.modified()?;
        if best.as_ref().map_or(true, |(t, _)| time > *t) {
            best = Some((time, path));
        }
    }
    best.map(|(_, p)| p).with_context(|| {
        format!("no bootlog-*.txt in {} (run `rosemaryctl boot-log` first)", dir.display())
    })
}
