#!/usr/bin/env python3
"""Rebuild the patched XW-Drone v5.5.4 app0 image from the original 8 MB flash dump.

Requires: esptool (pip install esptool), tested with esptool 5.7.0.

Patch:
  sensorsBusDef (DROM vaddr 0x3c0db218, app offset 0x1b218):
    +4  i2cClockSpeed       400000 -> 200000
    +16 enableInternalPullup     0 -> 1

Usage:
  python make_patch.py [backup/xw_drone_full_8MB.bin]
"""
import hashlib
import os
import struct
import sys

from esptool.bin_image import ESP32S3FirmwareImage

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SRC = os.path.join(HERE, "backup", "xw_drone_full_8MB.bin")
OUT_DIR = os.path.join(HERE, "backup")
APP_OFFSET = 0x10000
APP_MAX = 0x140000
SENSORS_DEF_VADDR = 0x3C0DB218
DROM_VADDR = 0x3C0C0020


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SRC
    with open(src, "rb") as f:
        full = bytearray(f.read())
    if len(full) != 8 * 1024 * 1024:
        raise SystemExit(f"expected 8 MB dump, got {len(full)} bytes")

    app = bytes(full[APP_OFFSET:APP_OFFSET + APP_MAX])
    # Strip trailing erased 0xFF padding? The original app0 ends before that;
    # FirmwareImage loader accepts the full 0x140000 slice.
    from io import BytesIO
    img = ESP32S3FirmwareImage(BytesIO(app))
    for i, seg in enumerate(img.segments):
        seg.name = f"seg{i}"
        seg.data = bytearray(seg.data)

    drom = img.segments[0]
    if drom.addr != DROM_VADDR:
        raise SystemExit(f"unexpected DROM address: {drom.addr:#x}")
    off = SENSORS_DEF_VADDR - drom.addr
    old = bytes(drom.data[off:off + 24])
    if struct.unpack_from("<I", drom.data, off + 4)[0] != 400000:
        raise SystemExit(f"unexpected sensor bus def: {old.hex()}")
    struct.pack_into("<I", drom.data, off + 4, 200000)
    drom.data[off + 16] = 1
    print("sensorsBusDef:", old.hex(), "->", bytes(drom.data[off:off + 24]).hex())

    app_path = os.path.join(OUT_DIR, "xw_patch1_i2c200k_pullup.bin")
    img.save(app_path)
    patched_app = open(app_path, "rb").read()
    full[APP_OFFSET:APP_OFFSET + len(patched_app)] = patched_app
    full_path = os.path.join(OUT_DIR, "xw_patch1_full8MB.bin")
    with open(full_path, "wb") as f:
        f.write(full)
    print("app :", app_path, len(patched_app), sha256(app_path))
    print("full:", full_path, len(full), sha256(full_path))


if __name__ == "__main__":
    main()
