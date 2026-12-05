"""Bitmap glyph data for main.py, loaded from font_data.bin at import time.

The glyph table lives in the binary asset next to this file (faces: sans,
sans_bold, serif_bold; master size 96px). Each glyph is a dict with
advance, w, h, x, y offsets and a base64 1-bit bitmap, exactly as main.py
expects. Keeping the table binary keeps this module small and readable;
the format is documented in the loader below.

Binary layout (all integers big-endian):
  magic      4 bytes  b"FNT1"
  master     u16      master pixel size
  nfaces     u16      number of faces
  per face:
    name_len u8
    name     name_len bytes (utf-8)
    nglyphs  u16
    per glyph (sorted by codepoint):
      codepoint u32
      adv       u16
      w         u16
      h         u16
      x         i16
      y         i16
      nbytes    u32
      bitmap    nbytes raw 1-bit bitmap bytes
"""
import base64 as _b64
import os as _os
import struct as _struct

_BIN_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                          "font_data.bin")


def _load(path):
    with open(path, "rb") as f:
        data = f.read()
    magic = data[0:4]
    if magic != b"FNT1":
        raise ValueError("font_data.bin: bad magic %r" % (magic,))
    master, nfaces = _struct.unpack_from(">HH", data, 4)
    off = 8
    font = {}
    for _ in range(nfaces):
        (name_len,) = _struct.unpack_from(">B", data, off)
        off += 1
        face = data[off:off + name_len].decode("utf-8")
        off += name_len
        (nglyphs,) = _struct.unpack_from(">H", data, off)
        off += 2
        glyphs = {}
        for _ in range(nglyphs):
            codepoint, adv, w, h, x, y, nbytes = _struct.unpack_from(
                ">IHHHhhI", data, off)
            off += 18  # 4 + 2 + 2 + 2 + 2 + 2 + 4 header bytes
            raw = data[off:off + nbytes]
            off += nbytes
            glyphs[chr(codepoint)] = {
                "adv": adv, "w": w, "h": h, "x": x, "y": y,
                "bits": _b64.b64encode(raw).decode("ascii"),
            }
        font[face] = glyphs
    if off != len(data):
        raise ValueError(
            "font_data.bin: trailing bytes: parsed %d of %d"
            % (off, len(data)))
    return master, font


MASTER, FONT = _load(_BIN_PATH)
