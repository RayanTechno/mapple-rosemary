#!/usr/bin/env python3
"""Teach the upstream mtkloader the MT6785 (rosemary) differences.

The loader's UFS, pstore, park and core paths are the same MediaTek code the
MT6781 build uses; what changes on rosemary is the free DRAM window and the
display controller's addresses (plus, later, the Goodix touch controller).

ci/assemble.sh resets mapple/loader to upstream, so this is applied on every
run. A changed upstream block is an error, not a silent fallback.
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])

LOADER = ROOT / "mtkloader.c"
DBG = ROOT / "mtkdbg.h"

OLD_GUARD = """/* XNU's view of memory: one contiguous range that nothing else (LK, Android, TEE, ATF, the
 * framebuffer) uses; 0xc0000000-0xfe000000 is free DRAM on this board. */
/* realme 8i (4 GB): the largest free range, up to dramc-rk0 at 0x13ffff000 (2 GB; DRAM ends at 0x140000000) */
#define XNU_PHYS_BASE       0xc0000000ULL
#define XNU_MEM_SIZE        0x7fffc000ULL
#define DRAM_END_GB         5
#define SOC_IS_MT6781       1
"""

NEW_GUARD = """/* XNU's view of memory: one contiguous range that nothing else (LK, Android, TEE, ATF, the
 * framebuffer) uses. The window differs per board; the rest of the MediaTek loader paths are
 * shared. */
#if defined(SOC_MT6781)
#define SOC_IS_MT6781       1
/* realme 8i (4 GB): the largest free range, up to dramc-rk0 at 0x13ffff000 (2 GB; DRAM ends at 0x140000000) */
#define XNU_PHYS_BASE       0xc0000000ULL
#define XNU_MEM_SIZE        0x7fffc000ULL
#define DRAM_END_GB         5
#elif defined(SOC_MT6785)
/* rosemary (6 GB): the largest free range the BRIEF's live tree leaves is 0xffe00000 up to
 * 0x1be000000 (the top dramc-rk1 reservation is at 0x1bffff000). adt.py uses the same pair. */
#define SOC_IS_MT6785       1
/* The MT6781 UFS, pstore, park and core paths are the generic MediaTek ones; rosemary uses
 * them until an MT6785-specific difference is found. Touch is off (XNU_TOUCH_ILI=0). */
#define SOC_IS_MT6781       1
#define XNU_PHYS_BASE       0xffe00000ULL
#define XNU_MEM_SIZE        0xbe200000ULL
#define DRAM_END_GB         7
#else
#error "mtkloader: define SOC_MT6781 or SOC_MT6785"
#endif
"""

OLD_DISPLAY = """/* LK's framebuffer (mblock "framebuffer"), and the OVL0 layer LK shows it on. */
/* realme 8i: LK triple-buffers in its mblock, 0xa18000 apart, on layer 1 (mtkloader SOC_PROBE) */
#define LK_FB_BASE           0x771b0000ULL
#define LK_FB_SIZE           0x1e50000ULL
#define LK_FB_PITCH          4320u      /* 1080 pixels, no padding */
#define LK_FB_PITCH_MAX      8192u
#define PANEL_W              1080u
#define PANEL_H              2412u
#define OVL_FB_LAYER         1

#define DISP_MUTEX_EN        0x14001020ULL
#define DISP_MUTEX_RUN       0x14001024ULL

#define OVL0_BASE            0x14005000ULL
"""

NEW_DISPLAY = """/* LK's framebuffer (mblock "framebuffer"), and the OVL0 layer LK shows it on. */
#define OVL_FB_LAYER         1
#define LK_FB_PITCH_MAX      8192u

#if defined(SOC_MT6785)
/* rosemary: LK triple-buffers in its mblock on layer 1; 1080 pixels rounded up to 1088 */
#define LK_FB_BASE           0x7bd20000ULL
#define LK_FB_SIZE           0x22e0000ULL
#define LK_FB_PITCH          4352u
#define PANEL_W              1080u
#define PANEL_H              2400u
#define DISP_MUTEX_EN        0x14016020ULL
#define DISP_MUTEX_RUN       0x14016024ULL
#define OVL0_BASE            0x14008000ULL
#else
/* realme 8i: LK triple-buffers in its mblock, 0xa18000 apart, on layer 1 (mtkloader SOC_PROBE) */
#define LK_FB_BASE           0x771b0000ULL
#define LK_FB_SIZE           0x1e50000ULL
#define LK_FB_PITCH          4320u      /* 1080 pixels, no padding */
#define PANEL_W              1080u
#define PANEL_H              2412u
#define DISP_MUTEX_EN        0x14001020ULL
#define DISP_MUTEX_RUN       0x14001024ULL
#define OVL0_BASE            0x14005000ULL
#endif
"""

def replace(path, old, new):
    s = path.read_text()
    if new in s:
        return
    if old not in s:
        sys.exit(f"{path}: expected block not found:\n{old[:200]}")
    path.write_text(s.replace(old, new, 1))

replace(LOADER, OLD_GUARD, NEW_GUARD)
replace(DBG, OLD_DISPLAY, NEW_DISPLAY)

# The first dmesg record zone, which only XNU writes: its header says whether XNU's
# ramoops writes (the PE_init_platform marker, the panic text) ever landed in DRAM.
# Android's record_size is 0x1000, so the one XNU write spans several record zones.
OLD_ZONES = """#define RAMOOPS_CONSOLE      0x4d09f000ULL
#define RAMOOPS_CONSOLE_SIZE 0x40000u
#define RAMOOPS_SIG          0x43474244u
"""
NEW_ZONES = """#define RAMOOPS_CONSOLE      0x4d09f000ULL
#define RAMOOPS_CONSOLE_SIZE 0x40000u
/* the dmesg record zones, first at the base: Android's record_size is 0x1000 each (read from
 * /sys/module/ramoops/parameters on the phone), so one XNU write spans several of them;
 * nothing else writes there, so its header is the proof that XNU's writes land in DRAM */
#define RAMOOPS_DMESG        0x4d010000ULL
#define RAMOOPS_SIG          0x43474244u
"""

OLD_CHOICE = """	fbc.base = 0;
	dbg_puts(xnu ? (XNU_DEFAULT ? "boot: Darwin / XNU\\n" : "boot: Darwin / XNU (requested)\\n") : "boot: Android\\n");
	fbc.base = screen;
"""

NEW_CHOICE = OLD_CHOICE + """	{
		/* What the last XNU left in ramoops' first dmesg record zone: its header and the
		 * start of the text. XNU writes there at PE_init_platform (a marker line) and on a
		 * panic; console and pmsg are shared with this program, this zone is not. */
		volatile struct ramoops_hdr *h = (volatile struct ramoops_hdr *)RAMOOPS_DMESG;
		uint32_t size = h->size;

		out("pstore dmesg: sig ");
		out_hex(h->sig);
		out(" start ");
		out_dec(h->start);
		out(" size ");
		out_dec(size);
		if (h->sig == RAMOOPS_SIG && size > 0 && size <= 0xff4) {
			out(" text '");
			for (uint32_t i = 0; i < 32 && i < size; i++) {
				char c = *(volatile char *)(RAMOOPS_DMESG + sizeof(struct ramoops_hdr) + i);
				out_putc(c >= 32 && c < 127 ? c : '.');
			}
			out("'");
		}
		out("\\n");
	}
"""

replace(DBG, OLD_ZONES, NEW_ZONES)
replace(LOADER, OLD_CHOICE, NEW_CHOICE)

# MARK_RUNNING before the shim jumps into XNU: after any reset (watchdog or the
# power button) the next loader run rescues the XNU log and chains Android by
# itself, instead of booting XNU again in a loop.
OLD_SHIM_MARK = """\tout("\\nstarting the shim\\n");
\tmarker_set(0);
"""
NEW_SHIM_MARK = """\tout("\\nstarting the shim\\n");
\t/* NXRN: a reset while XNU runs makes the next loader run rescue the log and
\t * chain Android (mtkloader_main), instead of booting XNU again. */
\tmarker_set(MARK_RUNNING);
"""
replace(LOADER, OLD_SHIM_MARK, NEW_SHIM_MARK)

# The display's real pitch is OVL0's, not a constant: print it to the pstore log
# and hand it to XNU (fbpitch=) so fbcon stops guessing between 4320 and 4352.
OLD_PITCH_ARGS = """static void safe_boot_args(char *cl, int marked)
"""
NEW_PITCH_ARGS = """/* The display's real pitch (OVL0), for XNU's fbcon: it is not guessable from the ADT. */
static void fbpitch_args(char *cl)
{
	char *at = cl;

	while (*at) {
		at++;
	}
	if ((uint32_t)(at - cl) + 24 >= BOOT_LINE_LENGTH) {
		out("fbpitch: no room on the command line\n");
		return;
	}
	for (const char *s = " fbpitch="; *s; s++) {
		*at++ = *s;
	}
	char digits[12];
	int n = 0;
	uint32_t v = fb_pitch;
	do {
		digits[n++] = (char)('0' + v % 10);
		v /= 10;
	} while (v);
	while (n) {
		*at++ = digits[--n];
	}
	*at = 0;
}

static void safe_boot_args(char *cl, int marked)
"""
OLD_DISPLAY_FIND = """\tdisplay_find();
\tdisplay_alpha_off();
"""
NEW_DISPLAY_FIND = """\tdisplay_find();
\tout("fb ");
\tout_hex(fb_base);
\tout(" pitch ");
\tout_dec(fb_pitch);
\tout("\\n");
\tfbpitch_args((char *)(rd + PAYLOAD_XNU_CMDLINE));
\tdisplay_alpha_off();
"""
replace(LOADER, OLD_PITCH_ARGS, NEW_PITCH_ARGS)
replace(LOADER, OLD_DISPLAY_FIND, NEW_DISPLAY_FIND)
print("patch-loader: MT6785 memory window, display and the dmesg zone report")
