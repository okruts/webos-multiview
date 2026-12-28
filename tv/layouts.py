"""The layouts: where each pane is, in panel pixels (3840 x 2160), and which way through the scaler chip each HDMI input takes.

Why these sizes: the screen is cut in sixteenths (240 pixels). Every width is then a multiple of 240, so it stays a whole number of points at
100, 125, 150, 200 and 300 % text size, and text stays sharp. Up to 9 sixteenths (2160 pixels) a pane also runs at 120 Hz over HDMI 2.0.
"""
W, H, U = 3840, 2160, 240


def two(left): return [(0, 0, left * U, H), (left * U, 0, W - left * U, H)]


def big_and(small, big, right=False):
    """One big pane and `small` equal ones above each other next to it."""
    w, r, h = big * U, W - big * U, H // small
    return [(r if right else 0, 0, w, H)] + [(0 if right else w, i * h, r, h) for i in range(small)]


# id: (name, panes). The first pane is the first source: the left one of two, the big one of three, the top left one of four.
LAYOUTS = {str(round(n * 6.25)): ('%d | %d' % (round(n * 6.25), 100 - round(n * 6.25)), two(n)) for n in (8, 9, 7, 10, 6, 11, 5, 12, 4, 13, 3)}
LAYOUTS.update({
    '1+2': ('Big left, two right', big_and(2, 8)), '2+1': ('Two left, big right', big_and(2, 8, True)),
    '1+2w': ('Bigger left, two right', big_and(2, 10)), '2+1w': ('Two left, bigger right', big_and(2, 10, True)),
    '2x2': ('Four', [(x, y, W // 2, H // 2) for y in (0, H // 2) for x in (0, W // 2)]),
    '1+3': ('Big left, three right', big_and(3, 11)), '3+1': ('Three left, big right', big_and(3, 11, True)),
    '1': ('One', [(0, 0, W, H)])})                                       # only with a picture in picture: without one it is no split

# Picture in picture: in front of any layout. A computer always sends 1920 x 1080 to it, the TV makes it smaller: so it can be moved and resized at once.
SIZES = {'s': (960, 540), 'm': (1280, 720), 'l': (1600, 900)}
PLACES = {'tl': (0, 0), 'tr': (1, 0), 'bl': (0, 1), 'br': (1, 1), 'c': (0.5, 0.5)}
MARGIN, SMALL_SIGNAL = 60, (1920, 1080)


def floating(place='br', size='m'):
    (w, h), (x, y) = SIZES[size], PLACES[place]
    return MARGIN + round(x * (W - w - 2 * MARGIN)) & ~1, MARGIN + round(y * (H - h - 2 * MARGIN)) & ~1, w, h


def mirror_of(layout):
    """The layout with left and right changed, or None when it is its own mirror."""
    want = sorted((W - x - w, y, w, h) for x, y, w, h in LAYOUTS[layout][1])
    return next((k for k, (_, p) in LAYOUTS.items() if k != layout and sorted(p) == want), None)


def main_of(panes, awake):
    """Which pane's computer becomes the TV's main window: the largest pane, as only the main way through the chip is wider than 1920 pixels.
    It has to send a picture: without one there is nothing that the others could be put into."""
    return max(awake, key=lambda i: (panes[i][2] * panes[i][3], -i)) if awake else None


def ways(panes, others):
    """{pane: way through the chip} for the inputs next to the main one (see compose.py). Way 3 has at most 1080 lines, and the TV cannot take
    screenshots while it is used: the last choice."""
    out, free = {}, [1, 2, 3]
    for i in sorted(others, key=lambda i: (-panes[i][3], i)):
        way = next((w for w in free if panes[i][2] <= 1920 and (w != 3 or panes[i][3] <= 1080)), None)
        if way: out[i] = way; free.remove(way)
    return out


if __name__ == '__main__':
    import edid
    for k, (name, panes) in LAYOUTS.items():
        print('%-5s %-24s' % (k, name), '  '.join('%dx%d@%d' % (w, h, 120 if edid.timing(w, h, 120) else 60) for _, _, w, h in panes))
