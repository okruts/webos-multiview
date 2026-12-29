"""Builds the list of display modes (EDID) that one HDMI input announces, so that a computer sends exactly the pixels of its pane.

Pure Python, no LG code: the TV's own EDID is only read to keep its colours, audio formats and CEC address.
A pane gets an identity of its own (serial number, size in cm). Computers remember their settings per identity, so every
layout keeps its own text size, and the normal full-screen settings come back by themselves.
"""
import math

HDR = bytes((0, 255, 255, 255, 255, 255, 255, 0))
MIN_VBLANK = 50              # lines. With 20 the scaler is not ready for the next picture at 120 Hz (measured on O22N)
PACE = 90                    # lines. At 120 Hz the TV shows 2160 of 2250. A pane that arrives at another pace is overtaken line by line: torn for 0.35 s every 20 s.
                             # Leaves the scaler a third less time between two pictures: only measured with two computers
VERSION = 1                  # part of the identity (1..15). Computers remember a screen's sizes per identity: "identity" in config.json gives an input another one


def timing(w, h, hz, limit=600, pace=False):
    """Reduced-blanking timing for w x h, or None above `limit` MHz: the TV's own pace first (`pace`), then the usual blanking (CVT RB1), then as little as works."""
    for hf, hs, hb, us in ((48, 32, 80, None), (48, 32, 80, 460), (8, 32, 40, 460), (8, 32, 40, 0)):
        if us is None:                                                                     # as fast as the TV shows it. Not quite 120 Hz: the two must not drift too slowly,
            if not pace or (h, hz) != (2160, 120): continue                                            # or the moment when one overtakes the other lasts
            htotal = w + hf + hs + hb; clk = math.floor(htotal * (h + PACE) * hz * 0.9996 / 1e4) / 100
            if clk <= limit: return dict(w=w, h=h, clk=clk, hf=hf, hs=hs, hb=hb, vf=3, vs=10, vb=PACE - 13, hz=clk * 1e6 / htotal / (h + PACE))
            continue
        blank = max(MIN_VBLANK, math.ceil(us * 1e-6 * hz * h / (1 - us * 1e-6 * hz)) + 1); htotal = w + hf + hs + hb
        if not us: blank = max(MIN_VBLANK, int(limit * 1e6 / hz / htotal) - h)              # all lines the clock leaves room for
        v = h + blank; clk = math.floor(htotal * v * hz / 1e4) / 100                         # EDID counts in 10 kHz; rounded down
        if (w, h, hz, hf) == (1920, 2160, 60, 48): clk = 277.24                              # some USB-C hubs turn exactly 277.25 into 4K 30 Hz
        if clk <= min(limit, 655.35):
            return dict(w=w, h=h, clk=clk, hf=hf, hs=hs, hb=hb, vf=3, vs=10, vb=blank - 13, hz=clk * 1e6 / htotal / v)
    return None

def dtd(t, cm):
    hbl, vbl, mm, nn = t['hf'] + t['hs'] + t['hb'], t['vf'] + t['vs'] + t['vb'], cm[0] * 10, cm[1] * 10
    c = round(t['clk'] * 100)
    return bytes((c & 255, c >> 8, t['w'] & 255, hbl & 255, t['w'] >> 8 << 4 | hbl >> 8, t['h'] & 255, vbl & 255, t['h'] >> 8 << 4 | vbl >> 8,
                  t['hf'] & 255, t['hs'] & 255, (t['vf'] & 15) << 4 | t['vs'] & 15,
                  t['hf'] >> 8 << 6 | t['hs'] >> 8 << 4 | t['vf'] >> 4 << 2 | t['vs'] >> 4,
                  mm & 255, nn & 255, mm >> 8 << 4 | nn >> 8, 0, 0, 0x1a))


def text(tag, s):
    return bytes((0, 0, 0, tag, 0)) + (s[:13] + '\n' * (len(s) < 13)).ljust(13).encode()


def check(block):
    b = bytearray(block.ljust(128, b'\0')); assert len(b) == 128, len(b); b[127] = -sum(b[:127]) & 255
    return bytes(b)


def blocks(ext):
    """The CTA data blocks of an EDID extension: (tag, extended tag or None, bytes)."""
    p, out = 4, []
    while p < ext[2]:
        n = ext[p] & 31; b = ext[p:p + 1 + n]; out.append((b[0] >> 5, b[1] if b[0] >> 5 == 7 else None, b)); p += 1 + n
    return out


def port_of(edid):
    """HDMI number (1..4) from the CEC address in the EDID, or None."""
    for tag, _, b in blocks(edid[128:256]):
        if tag == 3 and b[1:4] == b'\x03\x0c\x00': return b[4] >> 4
    return None


def size_cm(w, h, scale):
    """The size at which a desktop picks `scale` percent by itself: 96 dots per inch are 100 %."""
    return tuple(max(1, round(x / (0.96 * scale) * 2.54)) for x in (w, h))


def build(stock, w, h, rates=(120, 60), name='Split', scale=150, tmds=600, version=VERSION, pace=False):
    """(EDID, modes) for a w x h pane, from the TV's own EDID `stock`. rates: wished refresh rates, the preferred one first."""
    modes = [t for t in (timing(w, h, hz, tmds, pace) for hz in rates) if t]
    if not modes: raise ValueError('no refresh rate fits %dx%d' % (w, h))
    cm = size_cm(w, h, scale); serial = version << 28 | w << 14 | h
    out = bytearray(HDR) + stock[8:12] + serial.to_bytes(4, 'little') + stock[16:18] + b'\x01\x03\x80'
    out += bytes((cm[0], cm[1], stock[23], stock[24] | 4)) + stock[25:35] + b'\0\0\0' + b'\x01\x01' * 8
    top = max(150, *(m['clk'] for m in modes))
    limits = bytes((0, 0, 0, 0xfd, 0, 48, 120, 30, 255, math.ceil(top / 10), 0, 10)) + b' ' * 6
    out += dtd(modes[0], cm) + (dtd(modes[1], cm) if len(modes) > 1 else text(0xfe, 'webos-multiview')) + limits + text(0xfc, name) + b'\x01'
    keep = [b for tag, xt, b in blocks(stock[128:256]) if tag in (1, 4) or (tag, xt) == (7, 5)]     # audio, speakers, colorimetry
    data = b'\x42\x10\x01' + b''.join(keep) + bytes((0x67, 3, 0x0c, 0, (port_of(stock) or 1) << 4, 0, 0x80, min(tmds, 340) // 5))
    if tmds > 340: data += bytes((0x67, 0xd8, 0x5d, 0xc4, 1, tmds // 5, 0x80, 0))             # HDMI Forum: up to 600 MHz
    data += b'\xe2\x00\x4a'                                                                  # RGB range selectable, no overscan
    return check(bytes(out)) + check(bytes((2, 3, 4 + len(data), 0xc0)) + data + b''.join(dtd(m, cm) for m in modes[2:])), modes


if __name__ == '__main__':
    import sys
    for w in map(int, sys.argv[1:]):
        for hz in (120, 60): print(w, hz, timing(w, 2160, hz))
