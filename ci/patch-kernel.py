#!/usr/bin/env python3
"""Add the MT6785 (rosemary) machine config to the assembled Open Mapple tree.

Applied to the upstream copy after ci/assemble.sh clones it, every run. The
changes are deliberately small:

  makedefs/MakeInc.def   MT6785 in the supported list and its flags
  config/MASTER.arm64.mt6781   the option that keeps its five drivers
  osfmk/conf/files.arm64       those five are config_mt6781, MT6785 has stubs
  iokit/conf/files.arm64       the MT6781 JPEG/MDP/Scaler layer is config_mt6781

The MT6785 flags also define ARM64_BOARD_CONFIG_MT6781: the common tree uses it
as its generic "MediaTek board" flag in 65 files. A separate MT6785 board
definition is future work, not a silent rename.
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])

def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_text()
    for old, new in pairs:
        if new in s:
            continue
        if old not in s:
            sys.exit(f"{rel}: expected text not found:\n{old}")
        s = s.replace(old, new, 1)
    p.write_text(s)

edit("makedefs/MakeInc.def", [
    ("SUPPORTED_ARM64_MACHINE_CONFIGS = BCM2837 T6000 T8101 T8103 VMAPPLE MT6781\n",
     "SUPPORTED_ARM64_MACHINE_CONFIGS = BCM2837 T6000 T8101 T8103 VMAPPLE MT6781 MT6785\n"),
    ("MACHINE_FLAGS_ARM64_MT6781 = -DARM64_BOARD_CONFIG_MT6781                -march=armv8.2-a+crypto\n",
     "MACHINE_FLAGS_ARM64_MT6781 = -DARM64_BOARD_CONFIG_MT6781                -march=armv8.2-a+crypto\n"
     "# MT6785 (rosemary) is not a third board yet: the common tree spells the\n"
     "# MediaTek family ARM64_BOARD_CONFIG_MT6781, so both defines are set.\n"
     "MACHINE_FLAGS_ARM64_MT6785 = -DARM64_BOARD_CONFIG_MT6785 -DARM64_BOARD_CONFIG_MT6781 -march=armv8.2-a+crypto\n"),
    ("# sweet's Cortex-A76/A55 have no pointer authentication: stay plain arm64\n"
     "ifneq ($(CURRENT_MACHINE_CONFIG),MT6781)\n",
     "# sweet's and rosemary's Cortex-A76/A55 have no pointer authentication: stay plain arm64\n"
     "ifeq ($(filter MT6781 MT6785,$(CURRENT_MACHINE_CONFIG)),)\n"),
])

edit("config/MASTER.arm64.mt6781", [
    # The sweet config that MT6781 was copied from omitted jetsam/freeze and
    # the minimal UBSAN runtime. DEVELOPMENT builds instrument with
    # -fsanitize-minimal-runtime and vm_compressor.c reads memorystatus_swap_all_apps,
    # so without these the kernel does not compile or link.
    ("#  VM_BASE =        [ vm_pressure_events memorystatus config_code_decryption encrypted_swap config_deferred_reclaim ]",
     "#  VM_BASE =        [ vm_pressure_events jetsam freeze memorystatus config_code_decryption encrypted_swap config_deferred_reclaim ]"),
    ("#  VM_DEV =         [ VM_BASE dynamic_codesigning pgzalloc ]",
     "#  VM_DEV =         [ VM_BASE dynamic_codesigning ubsan_minimal pgzalloc ]"),
    ("#  VM_DEBUG =       [ VM_BASE dynamic_codesigning pgzalloc ]",
     "#  VM_DEBUG =       [ VM_BASE dynamic_codesigning ubsan_minimal pgzalloc ]"),
    ("#  KERNEL_BASE =    [ arm64 config_pmap_ppl medium msgb_large config_requires_u32_munging config_delay_idle_sleep config_proc_udata_storage config_uexc config_darkboot nos_arm_asm nos_arm_pmap ]",
     "#  KERNEL_BASE =    [ arm64 config_pmap_ppl medium msgb_large config_requires_u32_munging config_delay_idle_sleep config_proc_udata_storage config_uexc config_darkboot nos_arm_asm nos_arm_pmap config_mt6781 ]"),
    ("options   CONFIG_KERNEL_TBI\t\t# <kernel_tbi>\n",
     "options   CONFIG_KERNEL_TBI\t\t# <kernel_tbi>\n"
     "# DEVELOPMENT carries the minimal UBSAN runtime; this builds its handlers.\n"
     "options   CONFIG_UBSAN_MINIMAL\t\t# <ubsan_minimal>\n"
     "# osfmk/conf/files.arm64 builds this machine's five MT6781 drivers only\n"
     "# when this option is set; MT6785 uses its own stubs instead.\n"
     "options   CONFIG_MT6781\t\t# <config_mt6781>\n"),
])

# MT6785's config is a copy of the MT6781 one; mark its own driver set.
edit("config/MASTER.arm64.mt6785", [
    ("#  KERNEL_BASE =    [ arm64 config_pmap_ppl medium msgb_large config_requires_u32_munging config_delay_idle_sleep config_proc_udata_storage config_uexc config_darkboot nos_arm_asm nos_arm_pmap ]",
     "#  KERNEL_BASE =    [ arm64 config_pmap_ppl medium msgb_large config_requires_u32_munging config_delay_idle_sleep config_proc_udata_storage config_uexc config_darkboot nos_arm_asm nos_arm_pmap config_mt6785 ]"),
])

edit("osfmk/conf/files.arm64", [
    ("osfmk/arm64/mt6781_cpufreq.c\tstandard\n", "osfmk/arm64/mt6781_cpufreq.c\toptional config_mt6781\n"),
    ("osfmk/arm64/mtk_gpu_probe.c\tstandard\n", "osfmk/arm64/mtk_gpu_probe.c\toptional config_mt6781\n"),
    ("osfmk/arm64/mt6781_afe.c\tstandard\n", "osfmk/arm64/mt6781_afe.c\toptional config_mt6781\n"),
    ("osfmk/arm64/mt6781_scp.c\tstandard\n", "osfmk/arm64/mt6781_scp.c\toptional config_mt6781\n"),
    ("osfmk/arm64/mt6781_cam.c\tstandard\n",
     "osfmk/arm64/mt6781_cam.c\toptional config_mt6781\n"
     "osfmk/arm64/mt6785_stubs.c\toptional config_mt6785\n"),
    ("osfmk/arm64/mt6785_stubs.c\toptional config_mt6785\n",
     "osfmk/arm64/mt6785_stubs.c\toptional config_mt6785\n"
     "osfmk/arm64/mt6785_ramoops.c\toptional config_mt6785\n"),
])

# The panic text goes into the phone's ramoops area so Android can read it
# back after a reboot (/sys/fs/pstore): one mapping at boot, one write in the
# panic path. See kernel/mediatek/mt6785/osfmk/arm64/mt6785_ramoops.c.
edit("osfmk/kern/debug.c", [
    ("#if defined(MT6781) && defined(VIVA_EARLY_CONSOLE)\n"
     "\t/* No CPU/thread/debugger state is required for this first panic copy. */\n"
     "\tearly_console_panic(panic_format_str, panic_args);\n"
     "#endif\n",
     "#if defined(MT6781) && defined(VIVA_EARLY_CONSOLE)\n"
     "\t/* No CPU/thread/debugger state is required for this first panic copy. */\n"
     "\tearly_console_panic(panic_format_str, panic_args);\n"
     "#endif\n"
     "\n"
     "#if CONFIG_MT6785\n"
     "\t/* MT6785: the same first copy, into the phone's ramoops area (readable\n"
     "\t * from Android after a reboot: /sys/fs/pstore). */\n"
     "\t{\n"
     "\t\textern void mt6785_ramoops_panic(const char *, va_list *);\n"
     "\t\tmt6785_ramoops_panic(panic_format_str, panic_args);\n"
     "\t}\n"
     "#endif\n"),
])

# The staged pthread provider and the built-in Apple HFS are enabled for the
# MediaTek machine config by name. Both are wanted on rosemary too.
edit("bsd/conf/Makefile.template", [
    ("ifeq ($(CURRENT_MACHINE_CONFIG),MT6781)",
     "ifneq ($(filter MT6781 MT6785,$(CURRENT_MACHINE_CONFIG)),)"),
])
# The same condition guards the BearSSL include path and object list.
edit("libkern/conf/Makefile.template", [
    ("ifeq ($(CURRENT_MACHINE_CONFIG),MT6781)",
     "ifneq ($(filter MT6781 MT6785,$(CURRENT_MACHINE_CONFIG)),)"),
])

edit("iokit/conf/files.arm64", [
    ("iokit/Kernel/arm/MTKScaler.cpp                                  optional iokitcpp\n",
     "iokit/Kernel/arm/MTKScaler.cpp                                  optional iokitcpp config_mt6781\n"),
    ("iokit/Kernel/arm/MTKMDP.cpp                                     optional iokitcpp\n",
     "iokit/Kernel/arm/MTKMDP.cpp                                     optional iokitcpp config_mt6781\n"),
    ("iokit/Kernel/arm/MTKJPEGHW.cpp                                  optional iokitcpp\n",
     "iokit/Kernel/arm/MTKJPEGHW.cpp                                  optional iokitcpp config_mt6781\n"),
    ("iokit/Kernel/arm/MTKJPEG.cpp                                    optional iokitcpp\n",
     "iokit/Kernel/arm/MTKJPEG.cpp                                    optional iokitcpp config_mt6781\n"),
])

# The panel's real pitch is only in LK's OVL0 register: the loader reads it and
# passes it as fbpitch=, and fbcon uses it instead of the ADT's fixed stride.
# The buffer accessor lets the MT6785 overlay draw its diagnostic bands there.
edit("pexpert/arm/pe_serial.c", [
    ("\tif (SecureDTGetProperty(entry, \"stride\", (void const **)&val, &size) == kSuccess) {\n"
     "\t\tfbcon_stride = *val;\n"
     "\t}\n",
     "\tif (SecureDTGetProperty(entry, \"stride\", (void const **)&val, &size) == kSuccess) {\n"
     "\t\tfbcon_stride = *val;\n"
     "\t}\n"
     "\t/* The display's real pitch from LK's OVL0 register (the loader passes it; the\n"
     "\t * ADT's stride is a constant and was never measured). */\n"
     "\t{\n"
     "\t\tuint32_t pitch = 0;\n"
     "\t\tif (PE_parse_boot_argn(\"fbpitch\", &pitch, sizeof(pitch)) &&\n"
     "\t\t    pitch >= 1080 * 4 && pitch <= 8192) {\n"
     "\t\t\tfbcon_stride = pitch;\n"
     "\t\t}\n"
     "\t}\n"),
    ("static unsigned int\n"
     "fbcon_receive_ready(void)\n"
     "{\n"
     "\treturn 0;\n"
     "}\n",
     "/*\n"
     " * The framebuffer console's buffer, for out-of-band diagnostics (the MT6785\n"
     " * ramoops band readout in mt6785_ramoops.c). NULL until fbcon_probe has run.\n"
     " */\n"
     "volatile uint32_t *\n"
     "mapple_fbcon_buffer(uint32_t *stride)\n"
     "{\n"
     "\tif (fbcon_base == NULL || fbcon_stride == 0) {\n"
     "\t\treturn NULL;\n"
     "\t}\n"
     "\t*stride = fbcon_stride;\n"
     "\treturn fbcon_base;\n"
     "}\n"
     "\n"
     "static unsigned int\n"
     "fbcon_receive_ready(void)\n"
     "{\n"
     "\treturn 0;\n"
     "}\n"),
])

# The last XNU run died in MappleCPU::startAll's "CPU registration timeout" panic, and
# only the panic text reaches the host (IOLog lines do not). Carry the counts and a
# per-core reason into the panic itself. Anchors on the MT6781 MappleCPU, which the
# MT6785 build compiles too (board_config.h defines MT6781 through ARM64_BOARD_CONFIG_MT6781).
edit("iokit/Kernel/arm/MappleCPU.cpp", [
    ("class MappleCPU;\n"
     "static MappleCPU *mapple_cpus[MAX_CPUS];\n"
     "static uint32_t mapple_cpus_registered;\n",
     "/* Why each core did or did not register, by MPIDR Aff1 (reg >> 8), for the timeout\n"
     " * panic: K registered, L no logical-cpu-id, R no or bad reg, N logical id past the\n"
     " * topology, M reg disagrees with the topology, I IOCPU::start failed, S no CPU name,\n"
     " * ? the nub never reached this driver. */\n"
     "static char mapple_cpu_note[17];\n"
     "class MappleCPU;\n"
     "static MappleCPU *mapple_cpus[MAX_CPUS];\n"
     "static uint32_t mapple_cpus_registered;\n"),
    ("\tif (logical == NULL || reg == NULL || reg->getLength() != sizeof(uint32_t) ||\n"
     "\t    logical->unsigned32BitValue() >= topology->num_cpus) {\n"
     "\t\treturn false;\n"
     "\t}\n"
     "\tconst ml_topology_cpu_t *cpu = &topology->cpus[logical->unsigned32BitValue()];\n"
     "\tif (*(const uint32_t *)reg->getBytesNoCopy() != cpu->phys_id) {\n"
     "\t\treturn false;\n"
     "\t}\n",
     "\tif (logical == NULL || reg == NULL || reg->getLength() != sizeof(uint32_t) ||\n"
     "\t    logical->unsigned32BitValue() >= topology->num_cpus) {\n"
     "\t\tuint32_t phys = (reg != NULL && reg->getLength() == sizeof(uint32_t)) ?\n"
     "\t\t    *(const uint32_t *)reg->getBytesNoCopy() : 0xffffffffu;\n"
     "\t\tmapple_cpu_note[(phys >> 8) < 16 ? (phys >> 8) : 16] = logical == NULL ? 'L' :\n"
     "\t\t    (reg == NULL || reg->getLength() != sizeof(uint32_t)) ? 'R' : 'N';\n"
     "\t\treturn false;\n"
     "\t}\n"
     "\tconst ml_topology_cpu_t *cpu = &topology->cpus[logical->unsigned32BitValue()];\n"
     "\tif (*(const uint32_t *)reg->getBytesNoCopy() != cpu->phys_id) {\n"
     "\t\tmapple_cpu_note[(cpu->phys_id >> 8) < 16 ? (cpu->phys_id >> 8) : 16] = 'M';\n"
     "\t\treturn false;\n"
     "\t}\n"),
    ("\tif (!IOCPU::start(provider)) {\n"
     "\t\treturn false;\n"
     "\t}\n"
     "\tcpuName = OSSymbol::withCStringNoCopy(\"Kryo 470\");\n"
     "\tif (cpuName == NULL) {\n"
     "\t\treturn false;\n"
     "\t}\n",
     "\tif (!IOCPU::start(provider)) {\n"
     "\t\tmapple_cpu_note[(cpu->phys_id >> 8) < 16 ? (cpu->phys_id >> 8) : 16] = 'I';\n"
     "\t\treturn false;\n"
     "\t}\n"
     "\tcpuName = OSSymbol::withCStringNoCopy(\"Kryo 470\");\n"
     "\tif (cpuName == NULL) {\n"
     "\t\tmapple_cpu_note[(cpu->phys_id >> 8) < 16 ? (cpu->phys_id >> 8) : 16] = 'S';\n"
     "\t\treturn false;\n"
     "\t}\n"),
    ("\tregisterService();\n"
     "\t__atomic_store_n(&mapple_cpus[cpu->cpu_id], this, __ATOMIC_RELEASE);\n"
     "\t__atomic_add_fetch(&mapple_cpus_registered, 1, __ATOMIC_ACQ_REL);\n",
     "\tregisterService();\n"
     "\t__atomic_store_n(&mapple_cpus[cpu->cpu_id], this, __ATOMIC_RELEASE);\n"
     "\t__atomic_add_fetch(&mapple_cpus_registered, 1, __ATOMIC_ACQ_REL);\n"
     "\tmapple_cpu_note[(cpu->phys_id >> 8) < 16 ? (cpu->phys_id >> 8) : 16] = 'K';\n"),
    ("\t\t\tfor (unsigned int i = 0; i < topology->num_cpus; i++) {\n"
     "\t\t\t\tif (__atomic_load_n(&mapple_cpus[i], __ATOMIC_ACQUIRE) == NULL) {\n"
     "\t\t\t\t\tIOLog(\"CPU: cpu=%u NOT registered (IOKit matching timeout)\\n\", i);\n"
     "\t\t\t\t}\n"
     "\t\t\t}\n"
     "\t\t\tpanic(\"CPU: CPU registration timeout\");\n",
     "\t\t\tchar notes[sizeof(mapple_cpu_note) + 1];\n"
     "\t\t\tfor (unsigned int i = 0; i < sizeof(mapple_cpu_note); i++) {\n"
     "\t\t\t\tnotes[i] = mapple_cpu_note[i] ? mapple_cpu_note[i] : '?';\n"
     "\t\t\t}\n"
     "\t\t\tnotes[sizeof(mapple_cpu_note)] = 0;\n"
     "\t\t\tpanic(\"CPU: registration timeout: requested=%u selected=%u registered=%u notes=%s\",\n"
     "\t\t\t    requested, topology->num_cpus, mapple_cpus_registered, notes);\n"),
])
# Milestones into the pmsg zone (readable from Android after any boot, even a
# hang): 1 arm_init done, 2 bsd_init, 3 root mounted, 4 before the init exec.
edit("osfmk/kern/startup.c", [
    ("\tprintf(\"%s\\n\", version); /* log kernel version */\n",
     "#if CONFIG_MT6785\n"
     "\t{\n"
     "\t\textern void mt6785_ramoops_milestone(uint32_t);\n"
     "\t\tmt6785_ramoops_milestone(1);\n"
     "\t}\n"
     "#endif\n"
     "\tprintf(\"%s\\n\", version); /* log kernel version */\n"),
])

edit("bsd/kern/bsd_init.c", [
    ("bsd_init(void)\n"
     "{\n"
     "\tstruct uthread *ut;\n",
     "bsd_init(void)\n"
     "{\n"
     "\tstruct uthread *ut;\n"
     "#if CONFIG_MT6785\n"
     "\t{\n"
     "\t\textern void mt6785_ramoops_milestone(uint32_t);\n"
     "\t\tmt6785_ramoops_milestone(2);\n"
     "\t}\n"
     "#endif\n"),
    ("\tvm_init_before_launchd();\n",
     "#if CONFIG_MT6785\n"
     "\t{\n"
     "\t\textern void mt6785_ramoops_milestone(uint32_t);\n"
     "\t\tmt6785_ramoops_milestone(3);\n"
     "\t}\n"
     "#endif\n"
     "\tvm_init_before_launchd();\n"),
    ("\tload_init_program(p);\n",
     "#if CONFIG_MT6785\n"
     "\t{\n"
     "\t\textern void mt6785_ramoops_milestone(uint32_t);\n"
     "\t\tmt6785_ramoops_milestone(4);\n"
     "\t}\n"
     "#endif\n"
     "\tload_init_program(p);\n"),
])

# The audio and torch bring-up is started from the PMIC wrapper, not from
# bsd_init: gate it there too (mp_audio_init=1 runs it).
edit("iokit/Kernel/arm/MTKPwrap.cpp", [
    ("\tmtk_audio_start();\n",
     "\t{ /* bring-up gate: the audio/torch probes run only with mp_audio_init=1 */\n"
     "\t\textern int PE_parse_boot_argn(const char *, void *, int);\n"
     "\t\tunsigned int on = 0;\n"
     "\t\tif (PE_parse_boot_argn(\"mp_audio_init\", &on, sizeof(on)) && on) {\n"
     "\t\t\tmtk_audio_start();\n"
     "\t\t}\n"
     "\t}\n"),
])

# Milestones wipe the console first: each photo then shows only the latest one.
edit("pexpert/arm/pe_serial.c", [
    ("/*\n"
     " * The framebuffer console's buffer, for out-of-band diagnostics (the MT6785\n"
     " * ramoops band readout in mt6785_ramoops.c). NULL until fbcon_probe has run.\n"
     " */\n",
     "/* Wipe the console: the milestones use it so the screen shows only the latest. */\n"
     "void\n"
     "mapple_fbcon_clear(void)\n"
     "{\n"
     "\tif (fbcon_base == NULL || fbcon_rows == 0) {\n"
     "\t\treturn;\n"
     "\t}\n"
     "\t/* Only what a milestone needs: the whole screen is 75 rows of slow pixel\n"
     "\t * writes, the first ten are enough for two lines. */\n"
     "\tuint32_t rows = fbcon_rows < 10 ? fbcon_rows : 10;\n"
     "\tfor (uint32_t r = 0; r < rows; r++) {\n"
     "\t\tfbcon_clear_row(r);\n"
     "\t}\n"
     "\tfbcon_col = 0;\n"
     "\tfbcon_row = 0;\n"
     "}\n"
     "\n"
     "/*\n"
     " * The framebuffer console's buffer, for out-of-band diagnostics (the MT6785\n"
     " * ramoops band readout in mt6785_ramoops.c). NULL until fbcon_probe has run.\n"
     " */\n"),
])

# Finer milestones through bsd_init (the boot stalled between M2 and M3): the
# last one printed on the readable console names the stage that never finished.
def _ms(n):
    return ("#if CONFIG_MT6785\n"
            "\t{ extern void mt6785_ramoops_milestone(uint32_t); mt6785_ramoops_milestone(%d); }\n"
            "#endif\n" % n)

def _append(anchor_old, n):
    edit("bsd/kern/bsd_init.c", [(anchor_old, anchor_old + _ms(n))])

edit("bsd/kern/bsd_init.c", [
    ("\textern void mapple_audio_init(void);\n"
     "\tmapple_audio_init();\n",
     "\textern void mapple_audio_init(void);\n"
     "\t{ /* bring-up gate: the audio/torch probes run only with mp_audio_init=1 */\n"
     "\t\tunsigned int on = 0;\n"
     "\t\tif (PE_parse_boot_argn(\"mp_audio_init\", &on, sizeof(on)) && on) {\n"
     "\t\t\tmapple_audio_init();\n"
     "\t\t}\n"
     "\t}\n" + _ms(5)),
])
_append("\thfs_staged_register();\n", 6)
_append("\tmbinit();\n", 7)
_append("\t\tbsd_init_kprintf(\"vfs_mountroot\\n\");\n", 8)
_append("\tIOSecureBSDRoot(rootdevice);\n", 9)
# Dense milestones through early bsd_init: the highest M on screen is the stall.
for _anchor, _n in [("\tthrottle_init();\n", 10), ("\tdev_kmem_init();\n", 11), ("\tkauth_init();\n", 12),
                    ("\tprocess_name(\"kernel_task\", kernproc);\n", 13), ("\tfdt_init(kernproc);\n", 14),
                    ("\tbsd_bufferinit();\n", 15), ("\tvfsinit();\n", 16), ("\tamfi_stub_policy_register();\n", 17),
                    ("\tset_bsdtask_info(kernel_task, (void *)kernproc);\n", 18),
                    ("\tkauth_cred_set(&kernproc_ro_data.p_ucred, vfs_context0.vc_ucred);\n", 19),
                    ("\tlck_spin_init(&kernproc->p_slock, &proc_slock_grp, &proc_lck_attr);\n", 20),
                    ("\tmac_policy_initbsd();\n", 21), ("\tcheck_policy_init(policy_check_flags);\n", 22),
                    ("\tproc_set_task(kernproc, kernel_task);\n", 23), ("\tproc_update_creds_onproc(kernproc);\n", 24),
                    ("\tIOKitInitializeTime();\n", 28)]:
    _append(_anchor, _n)

print("patch-kernel: MT6785 machine config")
