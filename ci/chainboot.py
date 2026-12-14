#!/usr/bin/env python3
"""Put a small program in front of a stock Android boot image's kernel.

    chainboot.py STOCK_BOOT PREFIX OUT [OFFSET]

The prefix (for example fbdiag.bin) is placed at the start of the kernel
section and the stock kernel follows at OFFSET (default 0x40000), which is
where fbdiag's CHAIN_OFFSET expects it. The ramdisk, second stage, recovery
dtbo and DTB are copied unchanged, as is everything after the stock sections
(the embedded vbmeta and the AVB footer), so the result can be flashed to the
same partition.

unpack_bootv2.py reads the same header v2 layout.
"""
import struct
import sys

src, prefix_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
offset = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x40000
VB_META = 0x2271000  # the embedded vbmeta in this phone's boot partition

b = open(src, 'rb').read()
assert b[:8] == b'ANDROID!', 'not an Android boot image'
(ks, ka, rs, ra, ss, sa, ta, ps, ver, osv) = struct.unpack_from('<10I', b, 8)
assert ver == 2, f'header v{ver}; this phone is v2'
rnd = lambda n: (n + ps - 1) // ps * ps

parts = [('kernel', ks), ('ramdisk', rs), ('second', ss)]
off = ps
sec = {}
for name, sz in parts:
    sec[name] = b[off:off + sz]
    off += rnd(sz)
rds, rdo, hs = struct.unpack_from('<IQI', b, 1632)
sec['recovery_dtbo'] = b[off:off + rds]
off += rnd(rds)
ds, da = struct.unpack_from('<IQ', b, 1648)
sec['dtb'] = b[off:off + ds]
off += rnd(ds)
old_end = off

prefix = open(prefix_path, 'rb').read()
assert len(prefix) <= offset, f'prefix {len(prefix)} > offset {offset}'
kernel = prefix + b'\0' * (offset - len(prefix)) + sec['kernel']

def sect(data):
    return data + b'\0' * (rnd(len(data)) - len(data))

header = bytearray(b[:ps])
struct.pack_into('<I', header, 8, len(kernel))

body = bytes(header) + sect(kernel) + sect(sec['ramdisk']) + sect(sec['second']) + \
    sect(sec['recovery_dtbo']) + sect(sec['dtb'])
split = max(old_end, VB_META)
assert len(body) <= split, f'sections end {len(body):#x} past the stock tail start {split:#x}'
image = body + b'\0' * (split - len(body)) + b[split:]
open(out_path, 'wb').write(image)
print(f'{out_path}: kernel {ks} -> {len(kernel)} (prefix {len(prefix)} at 0), '
      f'sections end {len(body):#x}, stock tail {len(b) - split} bytes kept')
