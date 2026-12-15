/*
 * MT6785 (rosemary) ramoops panic log.
 *
 * Writes the XNU panic text into the phone's pstore/ramoops area (0x4d010000,
 * 0xe0000 bytes, reserved in the Android device tree) so it can be read from
 * Android after a reboot: /sys/fs/pstore/pmsg-ramoops-0 and console-ramoops-0.
 *
 * Zones, from Android's boot command line (mem_size 0xe0000, console 0x40000,
 * pmsg 0x10000, no ftrace): dmesg at 0, console at 0x90000, pmsg at 0xd0000.
 * Each zone starts with Linux's persistent_ram_buffer (drivers/pstore/ram_core.c):
 *   uint32_t sig ("DBGC"); uint32_t start; uint32_t size; uint8_t data[];
 * The pstore device-tree node has no ECC.
 *
 * The area is mapped once at boot (mt6785_ramoops_init); the panic path only
 * copies bytes into it.
 */
#include <stdarg.h>
#include <stdint.h>
#include <stddef.h>

#define RAMOOPS_MAGIC       0x43474244u
#define RAMOOPS_HDR         12u
#define RAMOOPS_CONSOLE_OFF 0x8f000u
#define RAMOOPS_CONSOLE_SZ  0x40000u
#define RAMOOPS_DMESG_OFF   0x0u
#define RAMOOPS_DMESG_SZ    0x8f000u
#define RAMOOPS_PMSG_OFF    0xd0000u
#define RAMOOPS_PMSG_SZ     0x10000u

static uintptr_t ramoops_va;
static size_t ramoops_len;

static void
ramoops_write(size_t off, size_t zone, const char *text, size_t len);

void
mt6785_ramoops_init(uintptr_t va, size_t size)
{
	ramoops_va = va;
	ramoops_len = size;
	if (va != 0) {
		/* Unmistakable proof that the mapping works: fill the whole zone. */
		volatile uint8_t *z = (volatile uint8_t *)(va + RAMOOPS_CONSOLE_OFF + RAMOOPS_HDR);
		for (size_t i = 0; i < RAMOOPS_CONSOLE_SZ - RAMOOPS_HDR; i++) {
			z[i] = (uint8_t)('A' + (i % 26));
		}
		*(volatile uint32_t *)(va + RAMOOPS_CONSOLE_OFF + 4) = 0;
		*(volatile uint32_t *)(va + RAMOOPS_CONSOLE_OFF + 8) = RAMOOPS_CONSOLE_SZ - RAMOOPS_HDR;
		*(volatile uint32_t *)(va + RAMOOPS_CONSOLE_OFF) = RAMOOPS_MAGIC;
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

void
mt6785_ramoops_panic(const char *fmt, va_list *args)
{
	static char text[4096];
	va_list copy;
	int n;

	if (ramoops_va == 0) {
		/* The early mapping did not happen: try once here (kernel_map is up). */
		extern uintptr_t ml_io_map_wcomb(uint64_t phys, uint64_t size);
		uintptr_t va = ml_io_map_wcomb(0x4d010000ULL, 0xe0000ULL);
		if (va == 0) {
			return;
		}
		mt6785_ramoops_init(va, 0xe0000ULL);
	}
	va_copy(copy, *args);
	n = vsnprintf(text, sizeof(text), fmt, copy);
	va_end(copy);
	if (n <= 0) {
		return;
	}
	if ((size_t)n >= sizeof(text)) {
		n = (int)sizeof(text) - 1;
	}
	/* the dmesg zone: Android reads it at boot and prints it into its own dmesg */
	ramoops_write(RAMOOPS_DMESG_OFF, RAMOOPS_DMESG_SZ, text, (size_t)n);
	ramoops_write(RAMOOPS_PMSG_OFF, RAMOOPS_PMSG_SZ, text, (size_t)n);
	ramoops_write(RAMOOPS_CONSOLE_OFF, RAMOOPS_CONSOLE_SZ, text, (size_t)n);
	/* ramoopsreset: warm-reset the phone so the log can be read from Android
	 * (a power-button reset may not keep DRAM). */
	{
		extern int PE_parse_boot_argn(const char *arg_string, void *arg_ptr, int max_len);
		unsigned int wait = 0;
		if (PE_parse_boot_argn("ramoopsreset", &wait, sizeof(wait))) {
			register uint64_t x0 __asm__("x0") = 0x84000009ULL; /* PSCI SYSTEM_RESET */
			__asm__ volatile("smc #0" : "+r"(x0) : : "x1", "x2", "x3", "memory");
		}
	}
}
