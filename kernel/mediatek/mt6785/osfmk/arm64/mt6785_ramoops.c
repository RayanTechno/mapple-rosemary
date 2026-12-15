/*
 * MT6785 (rosemary) ramoops panic log.
 *
 * Writes the XNU panic text into the phone's pstore/ramoops area (0x4d010000,
 * 0xe0000 bytes, reserved in the Android device tree) so it can be read from
 * Android after a reboot: /sys/fs/pstore/pmsg-ramoops-0 and console-ramoops-0.
 *
 * Zones, from Android's kernel command line (ramoops.mem_size=0xe0000,
 * console_size=0x40000, pmsg_size=0x10000, no ftrace): dmesg at 0 (0x90000),
 * console at 0x90000 (0x40000), pmsg at 0xd0000 (0x10000).
 * Each zone starts with Linux's persistent_ram_buffer (drivers/pstore/ram_core.c):
 *   uint32_t sig ("DBGC"); uint32_t start; uint32_t size; uint8_t data[];
 * The pstore device-tree node has no ECC.
 *
 * Every mapping attempt is reported as a row of solid bands on the
 * framebuffer (mapple_fbcon_band): the panel renders solid fills correctly
 * even though console text is sheared, so one photo decodes the state.
 */
#include <stdarg.h>
#include <stdint.h>
#include <stddef.h>

#define RAMOOPS_MAGIC       0x43474244u
#define RAMOOPS_HDR         12u
#define RAMOOPS_CONSOLE_OFF 0x90000u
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

static void
ramoops_write(size_t off, size_t zone, const char *text, size_t len);

/*
 * Diagnostic channel that cannot be misread: a row of solid 24x40 px bands,
 * one per bit, LSB leftmost (white = 1, black = 0). Solid fills are the one
 * thing this panel renders correctly, so a photo of the screen decodes the
 * value exactly. Row r occupies y in [r*48, r*48+40).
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

/*
 * Which stride does the display actually scan? Draw the same shapes with the
 * two candidates: a 1-px, 400-row vertical line and a 100x100 square each.
 * The true stride renders them straight; the other shears by 8 px per row.
 * t = 0: 4352 (LK's default constant), t = 1: 4320 (1080 pixels, no padding).
 */
static void
ramoops_selftest(void)
{
	static const uint32_t strides[2] = { 4352, 4320 };
	uint32_t fb_stride;
	volatile uint32_t *fb = mapple_fbcon_buffer(&fb_stride);
	uint32_t y0 = 1800;

	if (fb == NULL) {
		return;
	}
	for (uint32_t t = 0; t < 2; t++) {
		volatile uint8_t *base = (volatile uint8_t *)fb;
		uint32_t stride = strides[t];
		uint32_t x0 = 100 + t * 500;
		for (uint32_t y = 0; y < 400; y++) {
			*(volatile uint32_t *)(base + (uint64_t)(y0 + y) * stride + x0 * 4) = 0xffffffffu;
		}
		for (uint32_t y = 0; y < 100; y++) {
			volatile uint32_t *line = (volatile uint32_t *)(base + (uint64_t)(y0 + y) * stride) + x0 + 200;
			for (uint32_t x = 0; x < 100; x++) {
				line[x] = t ? 0xff00ff00u : 0xffff0000u;
			}
		}
	}
}

static void
ramoops_report(uint32_t row, uint32_t value)
{
	ramoops_band(row, value);
}

/* What the kernel itself reads back from the console zone header and data. */
static uint32_t
ramoops_readback(void)
{
	volatile uint8_t *b;

	if (ramoops_va == 0) {
		return 0;
	}
	b = (volatile uint8_t *)(ramoops_va + RAMOOPS_CONSOLE_OFF);
	return (uint32_t)b[RAMOOPS_HDR] | ((uint32_t)b[0] << 8) |
	    ((uint32_t)b[4] << 16) | ((uint32_t)b[8] << 24);
}

/* Push the written data out of the cache: a reset keeps only what reached DRAM. */
static void
ramoops_flush(void)
{
	uintptr_t p;

	if (ramoops_va == 0) {
		return;
	}
	for (p = ramoops_va; p < ramoops_va + ramoops_len; p += 64) {
		__asm__ volatile("dc civac, %0" : : "r"(p) : "memory");
	}
	__asm__ volatile("dsb sy" ::: "memory");
}

void
mt6785_ramoops_init(uintptr_t va, size_t size)
{
	ramoops_va = va;
	ramoops_len = size;
	ramoops_report(0, (uint32_t)va);
	if (va != 0) {
		/* Unmistakable proof that the mapping works: fill the whole zone. */
		volatile uint8_t *z = (volatile uint8_t *)(va + RAMOOPS_CONSOLE_OFF + RAMOOPS_HDR);
		for (size_t i = 0; i < RAMOOPS_CONSOLE_SZ - RAMOOPS_HDR; i++) {
			z[i] = (uint8_t)('A' + (i % 26));
		}
		*(volatile uint32_t *)(va + RAMOOPS_CONSOLE_OFF + 4) = 0;
		*(volatile uint32_t *)(va + RAMOOPS_CONSOLE_OFF + 8) = RAMOOPS_CONSOLE_SZ - RAMOOPS_HDR;
		*(volatile uint32_t *)(va + RAMOOPS_CONSOLE_OFF) = RAMOOPS_MAGIC;
		ramoops_flush();
		ramoops_report(1, ramoops_readback());   /* expect data 'A', magic 0x44 */
	}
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
	 * stored bytes (mtkdbg.h's plog_putc has the same layout). */
	*(volatile uint32_t *)(base + 4) = (uint32_t)(len < cap ? len : 0);
	*(volatile uint32_t *)(base + 8) = (uint32_t)len;
	for (i = 0; i < len; i++) {
		base[RAMOOPS_HDR + i] = (uint8_t)text[i];
	}
	__asm__ volatile("dsb sy" ::: "memory");
}

extern int vsnprintf(char *, size_t, const char *, va_list);

/*
 * Progress marker for the host: overwrite the pmsg record with "M<n>" at each
 * init milestone. The mapping is made on the first call (VM is up by then, the
 * phase where io_map is known to work). If it cannot be made, the number is
 * shown as a band instead so the screen still says where the boot got to.
 */
void
mt6785_ramoops_milestone(uint32_t n)
{
	char buf[12];
	int len = 0;

	if (ramoops_va == 0) {
		extern uintptr_t ml_io_map_wcomb(uint64_t phys, uint64_t size);
		if (virtual_space_start == 0) {
			ramoops_band(8, 0x100u | n);
			return;
		}
		uintptr_t va = ml_io_map_wcomb(RAMOOPS_PHYS, RAMOOPS_SIZE);
		if (va == 0) {
			ramoops_band(8, 0x200u | n);
			return;
		}
		ramoops_va = va;
		ramoops_len = RAMOOPS_SIZE;
	}
	buf[len++] = 'M';
	if (n >= 10) {
		buf[len++] = (char)('0' + n / 10);
	}
	buf[len++] = (char)('0' + n % 10);
	ramoops_write(RAMOOPS_PMSG_OFF, RAMOOPS_PMSG_SZ, buf, (size_t)len);
	ramoops_flush();
}

void
mt6785_ramoops_panic(const char *fmt, va_list *args)
{
	/* 4-byte build marker so a record read from Android can be dated. */
	static char text[4096];
	va_list copy;
	int n, i;

	/* Mute the console first: everything drawn after this stays on screen
	 * (the text is unreadable anyway, the bands are not). */
	{
		extern int disableConsoleOutput;
		disableConsoleOutput = 1;
	}
	ramoops_report(2, (uint32_t)ramoops_va);         /* mapping at panic entry */
	ramoops_report(4, (uint32_t)startup_phase);      /* < STARTUP_SUB_KMEM: io_map uses the boot window */
	ramoops_report(7, (uint32_t)virtual_space_start);
	ramoops_selftest();                             /* which stride does the panel scan? */
	if (ramoops_va == 0) {
		extern uintptr_t ml_io_map_wcomb(uint64_t phys, uint64_t size);
		uintptr_t va = 0;
		if (virtual_space_start != 0) {          /* else io_map would map over VA 0 */
			va = ml_io_map_wcomb(RAMOOPS_PHYS, RAMOOPS_SIZE);
		}
		ramoops_report(3, va ? (uint32_t)va : 0xd0d00001u); /* the retry's result */
		if (va == 0) {
			return;
		}
		mt6785_ramoops_init(va, RAMOOPS_SIZE);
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
	text[1] = '1';
	text[2] = '8';
	text[3] = ' ';
	n += 4;
	ramoops_write(RAMOOPS_DMESG_OFF, RAMOOPS_DMESG_SZ, text, (size_t)n);
	ramoops_write(RAMOOPS_PMSG_OFF, RAMOOPS_PMSG_SZ, text, (size_t)n);
	ramoops_write(RAMOOPS_CONSOLE_OFF, RAMOOPS_CONSOLE_SZ, text, (size_t)n);
	ramoops_flush();
	ramoops_report(5, ramoops_readback());           /* what the kernel sees after writing */
	/* ramoopsreset: warm-reset the phone so the log can be read from Android
	 * (a power-button reset may not keep DRAM). */
	{
		extern int PE_parse_boot_argn(const char *arg_string, void *arg_ptr, int max_len);
		unsigned int wait = 0;
		if (PE_parse_boot_argn("ramoopsreset", &wait, sizeof(wait))) {
			ramoops_report(6, 0xca000001u);  /* reached the reset */
			register uint64_t x0 __asm__("x0") = 0x84000009ULL; /* PSCI SYSTEM_RESET */
			__asm__ volatile("smc #0" : "+r"(x0) : : "x1", "x2", "x3", "memory");
		}
	}
}
