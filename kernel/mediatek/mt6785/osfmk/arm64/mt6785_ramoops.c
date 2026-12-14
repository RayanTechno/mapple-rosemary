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
#define RAMOOPS_CONSOLE_OFF 0x90000u
#define RAMOOPS_CONSOLE_SZ  0x40000u
#define RAMOOPS_PMSG_OFF    0xd0000u
#define RAMOOPS_PMSG_SZ     0x10000u

static uintptr_t ramoops_va;
static size_t ramoops_len;

void
mt6785_ramoops_init(uintptr_t va, size_t size)
{
	ramoops_va = va;
	ramoops_len = size;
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
	*(volatile uint32_t *)(base + 4) = 0;            /* start: the oldest byte */
	*(volatile uint32_t *)(base + 8) = (uint32_t)len; /* size: bytes stored */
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
		return;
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
	ramoops_write(RAMOOPS_PMSG_OFF, RAMOOPS_PMSG_SZ, text, (size_t)n);
	ramoops_write(RAMOOPS_CONSOLE_OFF, RAMOOPS_CONSOLE_SZ, text, (size_t)n);
}
