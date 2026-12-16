/*
 * MT6785 (rosemary) ramoops panic log, milestones and console mirror.
 *
 * The phone's pstore/ramoops area (0x4d010000, 0xe0000 bytes, reserved in the
 * Android device tree) is read from Android after a reboot
 * (/sys/fs/pstore/console-ramoops-0 and pmsg-ramoops-0).
 *
 * Zones, from Android's kernel command line (ramoops.mem_size=0xe0000,
 * console_size=0x40000, pmsg_size=0x10000, no ftrace): dmesg at 0 (0x90000),
 * console at 0x90000 (0x40000), pmsg at 0xd0000 (0x10000). Each zone starts
 * with Linux's persistent_ram_buffer (drivers/pstore/ram_core.c):
 *   uint32_t sig ("DBGC"); uint32_t start; uint32_t size; uint8_t data[];
 * The pstore device-tree node has no ECC.
 *
 * Channels:
 *  - console zone: a mirror of the console text (a ring), so a boot that hangs
 *    still leaves its whole log for Android to read.
 *  - pmsg zone: boot milestones ("M<n>") and the panic text.
 *  - framebuffer bands: the milestone number as solid bands, for the time
 *    before any mapping exists (console text is readable now, bands are not).
 */
#include <stdarg.h>
#include <stdint.h>
#include <stddef.h>

#define RAMOOPS_MAGIC       0x43474244u
#define RAMOOPS_HDR         12u
#define RAMOOPS_CONSOLE_OFF 0x8f000u
#define RAMOOPS_CONSOLE_SZ  0x40000u
#define RAMOOPS_DMESG_OFF   0x0u
#define RAMOOPS_DMESG_SZ    0x90000u
#define RAMOOPS_PMSG_OFF    0xd0000u
#define RAMOOPS_PMSG_SZ     0x10000u

#define RAMOOPS_PHYS        0x4d010000ULL
#define RAMOOPS_SIZE        0xe0000ULL

extern unsigned int startup_phase;
extern unsigned long virtual_space_start;
extern volatile uint32_t *mapple_fbcon_buffer(uint32_t *stride);

static uintptr_t ramoops_va;
static size_t ramoops_len;
static uint32_t mirror_pos;             /* ring position in the console zone */
static uint32_t mirror_size;            /* valid bytes in it */
static uint32_t mirror_ready;
static uint32_t header_seen;

static void
ramoops_write(size_t off, size_t zone, const char *text, size_t len);

/*
 * Diagnostic channel that cannot be misread: a row of solid 24x40 px bands,
 * one per bit, LSB leftmost (white = 1, black = 0). Row r is y in [r*48, r*48+40).
 */
static void
ramoops_band(uint32_t row, uint32_t value)
{
	uint32_t stride;
	volatile uint32_t *fb = mapple_fbcon_buffer(&stride);
	uint32_t bits = (value & 0xffffff00u) | 0xa5u;   /* painted rows are never all-black */
	uint32_t y0 = row * 48;

	if (fb == NULL) {
		return;
	}
	for (uint32_t b = 0; b < 32; b++) {
		uint32_t color = ((bits >> b) & 1) ? 0xffffffffu : 0xff000000u;
		uint32_t x0 = b * 24;
		for (uint32_t y = 0; y < 40; y++) {
			volatile uint32_t *line = fb + (y0 + y) * (stride / 4) + x0;
			for (uint32_t x = 0; x < 24; x++) {
				line[x] = color;
			}
		}
	}
}

/* Map the area once, when the VM can (virtual_space_start != 0). 0 on failure. */
static uintptr_t
ramoops_map(void)
{
	extern uintptr_t ml_io_map_wcomb(uint64_t phys, uint64_t size);

	if (ramoops_va != 0) {
		return ramoops_va;
	}
	if (virtual_space_start == 0) {
		return 0;
	}
	uintptr_t va = ml_io_map_wcomb(RAMOOPS_PHYS, RAMOOPS_SIZE);
	if (va != 0) {
		ramoops_va = va;
		ramoops_len = RAMOOPS_SIZE;
	}
	return va;
}

/*
 * A boot milestone, for the host: "M<n>" in the pmsg zone. If the area cannot
 * be mapped yet, the number is painted as a band instead.
 */
void
mt6785_ramoops_milestone(uint32_t n)
{
	char buf[12];
	int len = 0;

	extern int printf(const char *, ...);
	{
		extern void mapple_fbcon_clear(void);
		mapple_fbcon_clear();
	}
	{
		/* Where does the time go? Raw ticks (13 MHz timebase): before the
		 * clear, after it, and after the text. */
		uint64_t t0, t1, t2;
		__asm__ volatile("isb; mrs %0, cntpct_el0" : "=r"(t0));
		{
			extern void mapple_fbcon_clear(void);
			mapple_fbcon_clear();
		}
		__asm__ volatile("isb; mrs %0, cntpct_el0" : "=r"(t1));
		printf("\n################ M%u ################ t=%llu clear=%llu\n", n, t0, t1 - t0);
		__asm__ volatile("isb; mrs %0, cntpct_el0" : "=r"(t2));
		printf("M%u: text=%llu\n", n, t2 - t1);
	}
	if (ramoops_map() == 0) {
		ramoops_band(8 + n, 0x400u | n);
		printf("M%u: not mapped yet (virtual_space_start=%lx)\n", n, virtual_space_start);
		return;
	}
	if (!header_seen) {
		volatile uint32_t *pm = (volatile uint32_t *)(ramoops_va + RAMOOPS_PMSG_OFF);
		volatile uint32_t *co = (volatile uint32_t *)(ramoops_va + RAMOOPS_CONSOLE_OFF);
		header_seen = 1;
		printf("headers before: pmsg %08x %u %u, console %08x %u %u\n",
		    pm[0], pm[1], pm[2], co[0], co[1], co[2]);
	}
	buf[len++] = 'M';
	if (n >= 10) {
		buf[len++] = (char)('0' + n / 10);
	}
	buf[len++] = (char)('0' + n % 10);
	ramoops_write(RAMOOPS_PMSG_OFF, RAMOOPS_PMSG_SZ, buf, (size_t)len);
	/* The mapping may be cached: clean the header and data lines to DRAM, or
	 * a power cycle keeps only the old record. */
	for (uintptr_t a = (ramoops_va + RAMOOPS_PMSG_OFF) & ~63UL;
	    a < ramoops_va + RAMOOPS_PMSG_OFF + 64; a += 64) {
		__asm__ volatile("dc civac, %0" : : "r"(a) : "memory");
	}
	__asm__ volatile("dsb sy" ::: "memory");
	{
		volatile uint32_t *pm = (volatile uint32_t *)(ramoops_va + RAMOOPS_PMSG_OFF);
		printf("M%u: pmsg now '%.*s' (hdr %08x %u %u)\n", n, len, buf, pm[0], pm[1], pm[2]);
	}
}

/*
 * Every console character, into the console zone's ring, so the log of a boot
 * that hangs is still there for Android. Called from the framebuffer console
 * itself: it must never print or recurse, and does nothing before the mapping
 * exists.
 */
void
mt6785_ramoops_console_putc(char c)
{
	volatile uint8_t *base;
	uint32_t cap;

	if (ramoops_va == 0) {
		return;
	}
	base = (volatile uint8_t *)(ramoops_va + RAMOOPS_CONSOLE_OFF);
	cap = RAMOOPS_CONSOLE_SZ - RAMOOPS_HDR;
	if (!mirror_ready) {
		mirror_pos = 0;
		mirror_size = 0;
		*(volatile uint32_t *)(base + 0) = RAMOOPS_MAGIC;
		mirror_ready = 1;
	}
	base[RAMOOPS_HDR + mirror_pos] = (uint8_t)c;
	mirror_pos = (mirror_pos + 1) % cap;
	if (mirror_size < cap) {
		mirror_size++;
	}
	*(volatile uint32_t *)(base + 4) = mirror_pos;
	*(volatile uint32_t *)(base + 8) = mirror_size;
}

static void
ramoops_write(size_t off, size_t zone, const char *text, size_t len)
{
	volatile uint8_t *base;
	size_t cap, i;

	if (ramoops_va == 0 || off + zone > ramoops_len) {
		return;
	}
	base = (volatile uint8_t *)(ramoops_va + off);
	cap = zone - RAMOOPS_HDR;
	if (len > cap) {
		len = cap;
	}
	*(volatile uint32_t *)(base + 0) = RAMOOPS_MAGIC;
	/* Linux's persistent_ram: start is the next write position, size the
	 * stored bytes. */
	*(volatile uint32_t *)(base + 4) = (uint32_t)(len < cap ? len : 0);
	*(volatile uint32_t *)(base + 8) = (uint32_t)len;
	for (i = 0; i < len; i++) {
		base[RAMOOPS_HDR + i] = (uint8_t)text[i];
	}
	__asm__ volatile("dsb sy" ::: "memory");
}

extern int vsnprintf(char *, size_t, const char *, va_list);

void
mt6785_ramoops_panic(const char *fmt, va_list *args)
{
	/* 4-byte build marker so a record read from Android can be dated. */
	static char text[4096];
	va_list copy;
	int n, i;

	/* Mute the console after this: the rest of the panic output is mirrored
	 * into pstore anyway. */
	{
		extern int disableConsoleOutput;
		disableConsoleOutput = 1;
	}
	if (ramoops_map() == 0) {
		ramoops_band(2, (uint32_t)ramoops_va);
		ramoops_band(4, (uint32_t)startup_phase);
		ramoops_band(7, (uint32_t)virtual_space_start);
		return;
	}
	va_copy(copy, *args);
	n = vsnprintf(text, sizeof(text) - 4, fmt, copy);
	va_end(copy);
	if (n <= 0) {
		return;
	}
	if ((size_t)n > sizeof(text) - 5) {
		n = (int)sizeof(text) - 5;
	}
	for (i = n; i >= 0; i--) {
		text[i + 4] = text[i];
	}
	text[0] = 'R';
	text[1] = '2';
	text[2] = '2';
	text[3] = ' ';
	n += 4;
	ramoops_write(RAMOOPS_DMESG_OFF, RAMOOPS_DMESG_SZ, text, (size_t)n);
	ramoops_write(RAMOOPS_PMSG_OFF, RAMOOPS_PMSG_SZ, text, (size_t)n);
	__asm__ volatile("dsb sy" ::: "memory");
}
