#!/usr/bin/env python3
"""Sharp text sizes on a Mac for every pane of webos-multiview. Run it on the Mac, once:  python3 text-sizes.py   (with sudo, if the file is not yours)

macOS draws text sharply at another size than 1:1 only in "HiDPI" modes, and offers those only for sizes listed in the screen's override file. Without a
list a pane has one or two of them; everything else in System Settings > Displays is a smaller picture that is stretched: blurred text.
The original file is kept next to the home folder's other files, and is always what this starts from. macOS reads the file when it meets a screen for
the first time and then remembers the list. So let it meet new ones: "identity": {"hdmi1": 2} in config.json on the TV, for the Mac's input; 3 the
next time. Then pick a size in System Settings > Displays, once per pane size; macOS remembers it."""
import math, os, plistlib, re, shutil, struct, subprocess, sys

VENDOR = '1e6d'                                                                                # LG; the product number is different for other models
if len(sys.argv) > 1: PRODUCT = sys.argv[1].lower()
else:
    screens = re.findall(r'"ProductAttributes"=\{[^}]*"ManufacturerID"="GSM"[^}]*\}', subprocess.run(['ioreg', '-lw0'], capture_output=True, text=True, errors='replace').stdout)
    found = {'%04x' % int(m[1]) for m in (re.search(r'"ProductID"=(\d+)', x) for x in screens) if m}
    if len(found) != 1: sys.exit('Connect the TV first, and no other LG screen. Or name its product number (four hex digits): text-sizes.py 81cd')
    PRODUCT = found.pop()
if not re.fullmatch('[0-9a-f]{1,4}', PRODUCT): sys.exit('a product number is up to four hex digits, like 81cd')
FILE = '/Library/Displays/Contents/Resources/Overrides/DisplayVendorID-%s/DisplayProductID-%s' % (VENDOR, PRODUCT)
KEEP = os.path.expanduser('~/DisplayProductID-%s.original' % PRODUCT)
PANES = [(240 * n, 2160) for n in range(3, 14)] + [(1920, 1080), (1440, 1080), (1200, 720)]     # tv/layouts.py; a picture in picture is 1920 x 1080 too
SCALES = (1, 1.1, 1.2, 1.29, 1.4, 1.5, 1.58, 1.75, 2, 2.4)                                     # how much larger than 1:1

if not os.path.exists(FILE) and not os.path.exists(KEEP): os.makedirs(os.path.dirname(FILE), exist_ok=True); old = {'DisplayVendorID': int(VENDOR, 16), 'DisplayProductID': int(PRODUCT, 16)}
else:
    if not os.path.exists(KEEP): shutil.copy2(FILE, KEEP)
    old = plistlib.load(open(KEEP, 'rb'))
have = [bytes(x) for x in old.get('scale-resolutions', [])]; seen = set(have)
for w, h in PANES:
    g = math.gcd(w, h); a, b = w // g, h // g                                                   # exactly the pane's shape: a size that is a point off would be stretched
    for s in SCALES:
        k = round(w / s / a); lw, lh = a * k, b * k
        # macOS wants every size as it is and as a flagged one with twice the pixels
        for e in (struct.pack('>II', lw, lh), struct.pack('>II', lw * 2, lh * 2), struct.pack('>IIII', lw * 2, lh * 2, 9, 0x00200000)):
            if e not in seen: seen.add(e); have.append(e)
old['scale-resolutions'] = have; data = plistlib.dumps(old)
with open(FILE, 'r+b' if os.path.exists(FILE) else 'wb') as f: f.write(data); f.truncate()
print('%d entries for %d panes in %s; the original is %s' % (len(have), len(PANES), FILE, KEEP))
