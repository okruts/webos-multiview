"""Up to four HDMI inputs in one picture, each at its own place, full detail and rate.

The TV's software shows one input as main window and thinks that it fills the screen. In the scaler chip that window's frame buffer has room for
3840 x 2160, whatever the input sends. So: the main picture is written to the place of its pane, up to three other inputs are written next to it by
ways through the chip that LG uses for other things or not at all, and the display is told to show the whole frame. The second window stays free:
for a picture in picture, or an app with a video.

  way 1  the second way of LG's "PBP" split. Takes any input up to 1920 x 2160.
  way 2  LG makes a tiny copy of the main picture with it. We let it start its next picture by itself as soon as one is complete.
  way 3  LG records the screen with it (screenshots). At most 1080 lines; while it is in use the TV cannot take a screenshot. The only one that can
         write a piece of an input's picture (the others wait for all of it), so it also paints the black.

Every change is a word in the chip's memory, for known firmware only, is checked before it is made, and close() writes LG's back. How it was found,
and the source of `code`: docs/RESEARCH.md, docs/scaler-compose.S. Nothing is shown before every pane holds a picture or black: see black().

The frame's memory belongs to LG's main window. When that closes, LG gives it to other programs at once: see guard()."""
import fcntl, os, re, struct, time, zlib
import scaler

W, H = 3840, 2160
DEVICE, SET_SOURCE = '/dev/lg/de0', 0x40146114                       # LG's own driver call: {window, type (6 = HDMI), channel, port, port}
FIRMWARE = {
    '7362-0xf5701f4e': dict(                                         # O22N, 2026-06-25, TV firmware 43.21.71
        main=0x3fff0370, buffers={1: 0x3fff1340, 2: 0x3fff14b0, 3: 0x3fff1790}, cache={0: 0x3ffef0c8, 1: 0x3ffef14c},      # frame buffer descriptions
        record=0x3fff9810, active2=0x3fff8b18,                       # what a window or way has to do; 0x298 bytes each
        timing=0x3ffe2b24, selector=0xcc850010,                      # per capture unit: its signal (100 bytes), its receiver (4 bits, receiver + 2)
        mute={1: 0xcc8c0630, 2: 0xcc8c0830, 3: 0xcc8c0a30},          # a way writes black instead of its input
        # Our code, right behind that of scaler.py. Words 20 and 21: the size of the whole frame and of the main picture (written by load)
        code=(0x4001ff3c, (0x06cd0d0c, 0x4602d5b2, 0x000095fa, 0, 0, 0, 0, 0, 0x1d0c1bc8, 0xd001dde0, 0x1bc920cc, 0xa2d23bc8, 0x20ccd0a8, 0xabc83bc9, 0xd007aed2, 0xabc910cc, 0xafd2cbc8, 0x10ccd0c0,
                           0xdec1cbc9, 0x000ca0ff, 0x08700f00, None, 0xc8c01ac8, 0x00dc5634, 0xc4c00ac8, 0x05bc6675, 0xc2fffac1, 0x4136686a,
                           0x8dda8600, 0xc8c01ac8, 0x00dc5634, 0xc4c00ac8, 0x05bc6675, 0xc2fff4c1, 0x4136686a, 0xd8778600, 0xc8c01bc8, 0x022c6634,
                           0xc1ffe106, 0x0ca0ffca, 0x00000000, 0xa1004136, 0xcab10890, 0x027f8100, 0x0c0008e0, 0x00f01d02, 0x4602dbb2, 0x0000b9a6)),
        eight={8: 0x0d0c1bc8}, second={38: 0x46ffe106, 39: 0x0000ffcd},      # words that differ: 8 bit frames; the second window in full colour too
        # (address, LG's value, ours)
        show=((0x400161a8, 0x81004136, 0x81278106), (0x40003718, 0x3d004136, 0x3d721e06)),     # the display takes the whole frame
        # The main picture is stored where the description at main + 0x200 says. It has two pairs of writers that are given their addresses one after the
        # other. Both are needed: at 60 Hz one alone leaves out half of the colour
        store=((0x400056e8, 0x08faa56a, 0x1a90a56a), (0x40005728, 0x6000a0d2, 0x606a0406)),
        # LG's own test switches (address, bits, on): brightness and colour not compressed; frames with 8 bit instead of 10
        plain=((0x3fffaa68, 0x70000000, 0x10000000), (0x3fffaa6c, 0x7, 0x1)), depth=(0x3fffaa84, 0x300, 0x200),
        # In LG's function that is told about the frame's memory, where it only prints debug texts: `jump` leads past them to `code`. Word 1: see guard()
        guard=dict(jump=(0x5028dd28, 0x48287e21, 0x48000506), at=0x5028dd38, lg=0x9715c927, code=(0xcc8c2b00, None, 0x84ec4748, 0x41fffd51, 0x6542fffd, 0x3365420b, 0x42c36542, 0xd552eb65, 0x1b654206,
                   0x422b6542, 0x65423365, 0xe36542d3, 0xc0eb6542, 0x032d0020, 0x0000f01d)),
        lent=(0x69800000, 0x72c00000),                               # that memory (/proc/hma/vpb8k on the TV)
        keep=(0x5028f670, 0xfe732522, 0x0020f022),                   # opening or closing a window closes the free ways: do not
        way1=((0x50202a1c, 0x00000012, 0x00000011),                  # HDMI "channel 3" -> capture unit 1 (LG: 2 for all but the main window)
              (0x4000831c, 0xe0e504bd, 0xc3e504bd), (0x40008320, 0x560a2dfa, 0x560a2d17),     # our code in front of the size function
              (0x40003568, 0x0cf26610, 0x0ce26610),                  # not limited to 1920 x 1080
              (0x40008600, 0xe060fe81, 0xe0fffac6)),                 # LG's code does not lay out its frame buffer
        way2=((0x502604f4, 0x2504ad00, 0xd3858100), (0x502604f8, 0xfa563385, 0xe014c882),     # its task: no layout of the frame buffer, and a debug
              (0x502604fc, 0x71f6880a, 0x06c60008), (0x50260500, 0x7870d363, 0x7870d300),     # message makes room for a call of `code`: "take the next picture"
              (0x40019430, 0x560577c0, 0x560470c0),                  # the main window's task does not switch its input off
              (0x5025530c, 0x4000312c, 0x4001ffcc),                  # our code in front of the size function
              (0x3ffe09f0, 0x5026079c, 0x4001ffe0)),                 # LG's tiny copy for every main picture becomes the same call, to get it going
        # The main window's task and those of ways 1 and 2 (task record + 0x30: priority, twice): see turns()
        turns={0: (0x3ffee590, 15), 1: (0x3ffee0d8, 13), 2: (0x3ffedc20, 12)},
        nothing=0x400173c8,                                          # a function that only returns 0
        off=1 << 24, writer2=(0xcc8c3160, 0xcc8c3440),               # LG has its two writers switched off with this bit
        way3=((0x3ffe0bbc, 0x50292ba0, 0x400173c8),                  # does not lay out its frame buffer either
              (0x40008a64, 0x20cfaf22, 0x20ffaf22),                  # keeps 4:4:4 (LG: always 4:2:0)
              (0x40008b80, 0x0b0b6700, 0x0020f000)),                 # no "is the last picture finished?", which costs every other picture
        # "2" at the end: LG's code neither holds the picture (1) nor compares its settings with a master copy and puts them back for every picture (0)
        start='VTG 3 2 2', stop='VTG 0 0', out3=(0x3ffe2a24, 0x04380780),      # and the size it makes of any picture, by those settings
        unit3=((0xcc840508, 0x08700f00, None), (0xcc8405ac, 0x82030020, 0x02030020)))}     # capture unit 3 halves the picture for LG; None: the real size
FULL_COLOUR = 0x2a                                                    # 4:4:4 from the capture to the frame, two bits each
AWAY = (0, H)                                                          # a place in the frame's memory that is never shown: below the picture
LOADED = {}                                                           # our code as the chip has read it back to this process: it stays until the power goes
TURNS = set()                                                         # the ways whose tasks go before the main window's
FRAME = {}                                                            # the main window's frame as open() found it


def firmware(): return FIRMWARE.get(scaler.version())


def need():
    f = firmware()
    if not f: raise OSError('this scaler firmware is not known')
    return f


def register(addr, value=None):
    """A register of the TV's main chip through LG's own debug files; the reader answers in the kernel log. Only addresses that LG's code uses:
    others can restart the TV."""
    if value is not None:
        with open('/proc/lg/base/reg_wr', 'w') as f: f.write('0x%x 0x%x' % (addr, value))
        return
    with scaler.Log() as log:
        with open('/proc/lg/base/reg_rd', 'w') as f: f.write('0x%x' % addr)
        for _ in range(100):
            m = re.search(r'Addr 0x%08x = 0x(\w+)' % addr, log.more())
            if m: return int(m[1], 16)
            time.sleep(0.005)
    raise OSError('register 0x%x cannot be read' % addr)


def source(window, kind, channel, port):
    fd = os.open(DEVICE, os.O_RDWR)
    try: fcntl.ioctl(fd, SET_SOURCE, struct.pack('<5I', window, kind, channel, port, port))
    finally: os.close(fd)


def ours(words): return [(a, new) for a, _, new in words]
def lgs(words): return [(a, lg) for a, lg, _ in words]
def record(f, n): return f['record'] + n * 0x298
def refresh(f): return [(record(f, 0) + 0x288, 0x0fffffff)]                                       # LG's "everything has changed"


def known(f, seen=[]):
    """LG's code is where we expect it, or already changed by us: anything else means that this is not the firmware we know."""
    if seen: return
    words = [*f['show'], *f['store'], f['keep'], *f['way1'], *f['way2'], *f['way3']]; tasks = f['turns'].values(); now = scaler.read(*((a, 1) for a, *_ in (*words, *tasks)))
    if any(now[a] not in (lg, new) for a, lg, new in words) or any(now[a] not in [n * 0x01010000 for n in (lg, 13, 14, 15)] for a, lg in tasks): raise OSError('the scaler chip holds something unexpected')
    seen.append(True)


def turns(f, way, on):
    """The task of a way has less than half a millisecond between two pictures to say where the next one goes. In LG's order the main window's task is
    the first, and whenever both had to run at the same moment (every 8 to 20 seconds, as the computers' clocks drift) the way's picture was written to
    the wrong place: it jumped sideways, or was torn to pieces. So the tasks of the ways in use go first, 2 before 1. Never one that is not in use:
    LG's own work with it is not worth a late main picture."""
    (TURNS.add if on else TURNS.discard)(way); first = sorted(TURNS, reverse=True); new = {0: 15 - len(first), **{w: 15 - n for n, w in enumerate(first)}}
    scaler.write((a, (new[w] if TURNS and w in new else lg) * 0x01010000) for w, (a, lg) in f['turns'].items())


def words_of(f, own, ten, second):
    c = list(f['code'][1]); c[21] = own[1] << 16 | own[0]
    for different, yes in ((f['eight'], not ten), (f['second'], second)):
        for i, w in different.items():
            if yes: c[i] = w
    return c


def grid(x, ten):
    """Places in the frame that the ways can write to: the colour's lines are packed in units of 32 bytes."""
    n = 128 if ten else 16; return x // n * n


def fits_ten(xs): return all(grid(x, True) == x for x in xs)


def guard(frame, held=[]):
    """Home or an app without a picture of its own comes to the front: LG closes the main window, tells the chip that the memory for the frame's colour
    goes away, waits 40 ms and gives it to whatever program wants some. LG's own writers have stopped by then. Those of our ways have not: until this
    program noticed they went on writing pictures into other programs, which crashed. So the chip itself, when it is told, sends all writers to the other
    half of the frame (`frame`: both addresses), in memory that is never given away. It stays until the power goes, like the rest of our code."""
    f = need(); y = next((a for a in frame if not f['lent'][0] <= a < f['lent'][1]), None)
    if y is None: raise OSError('the frame is in memory that LG can take away')
    g = f['guard']; jump, lg, ours_ = g['jump']; code = [y if w is None else w for w in g['code']]; at = g['at']
    if held == [y]: return
    now = scaler.read((jump, 1), (at, len(code))); have = [now[at + 4 * i] for i in range(len(code))]
    if now[jump] == lg and zlib.crc32(struct.pack('<%dI' % len(have), *have)) != g['lg'] and have[2:] != code[2:]: raise OSError('the scaler chip holds something unexpected')
    if now[jump] not in (lg, ours_): raise OSError('the scaler chip holds something unexpected')
    if have != code:
        scaler.write((at + 4 * i, w) for i, w in enumerate(code) if have[i] != w); now = scaler.read((at, len(code)))
        if [now[at + 4 * i] for i in range(len(code))] != code: raise OSError('the scaler chip did not take the code')
    scaler.write([(jump, ours_)]); held[:] = [y]
    if not scaler.holds(jump, [ours_]): held.clear(); raise OSError('the scaler chip did not take the code')


# ---- the frame ---------------------------------------------------------------------------------------------------------------------------

def load(own, ten=True, second=False):
    """Put our code into the chip and read it back, which takes most of the time of a start: best done while the computers change their mode."""
    f = need(); known(f); scaler.code(); addr, _ = f['code']; code = words_of(f, own, ten, second)
    todo = [(addr + 4 * i, w) for i, w in enumerate(code) if LOADED.get(i) != w]; scaler.write(lgs(f['show'][::-1]) + todo)
    now = scaler.read(*((a, 1) for a, _ in todo)) if todo else {}
    if any(now[a] != w for a, w in todo): raise OSError('the scaler chip did not take the code')  # a jump to anything else would crash it
    LOADED.update(enumerate(code))


def open_frame(own, at, ten=True, second=False):
    """Prepare the main window's frame for the others. own: the size of the main input's picture, at: its place, ten: 10 bit frames (only where
    every pane starts on the grid), second: LG's second window shows an input. The display goes on showing what it did until show()."""
    f = need(); load(own, ten, second); scaler.full_quality(True, second)
    bits = [*f['plain'], (*f['depth'][:2], 0 if ten else f['depth'][2])]; now = scaler.read(*((a, 1) for a, _, _ in bits))
    was = [(a, now[a] & ~mask) for a, mask, _ in bits]; scaler.write([(a, now[a] & ~mask | on) for a, mask, on in bits]); window(own)
    m, want = f['main'], (9600 << 16 | 4800, 1) if ten else (7680 << 16 | 3840, 0)
    for _ in range(12):
        n = scaler.read((m + 0x2c, 5))
        if (n[m + 0x30], n[m + 0x34] >> 18 & 1) == want and n[m + 0x2c] >> 11 & 63 == 0 and n[m + 0x2c] & 3 == 2: break
        time.sleep(0.05)
    else: raise OSError('the main window has another format than expected: ' + ' '.join('%x' % n[k] for k in sorted(n)))
    y, c = n[m + 0x38], n[m + 0x3c]; FRAME.clear(); FRAME.update(was=was, format=n[m + 0x2c] & ~0x3c, step=n[m + 0x30], lines=n[m + 0x34], y=y, c=c, ten=ten, own=tuple(own), at=tuple(at))
    guard((y, c))                                                                            # before anybody but LG writes into the frame
    # The display reads the description at `main`, one frame for all; the main picture is stored through a second one that starts at its pane
    scaler.write([p for k in range(4) for p in ((m + 0x38 + 36 * k, y), (m + 0x3c + 36 * k, c))])
    describe(m + 0x200, at, own, 6); scaler.write(ours([*f['store'], f['keep']]) + refresh(f))


def switch(f, writers, on):
    for a in f[writers]: register(a, register(a) & ~f['off'] | (0 if on else f['off']))


def window(own):
    """The main window fills the screen with all of its picture, in full colour. LG keeps a picture's shape, and shows a tall one with black bars. And it
    works in reduced colour (4:2:2) at 1440 x 1080, or when it is slow to notice that a signal is RGB: then the colours are wrong, in streaks."""
    f = need(); r = record(f, 0)
    scaler.write([(r + o, H << 16 | W) for o in (0x10c, 0x144, 0x14c, 0x15c)] + [(r + o, 0) for o in (0x110, 0x148, 0x160)] + [(r + 0x13c, own[1] << 16 | own[0]), (r + 0xc, FULL_COLOUR), *((f['timing'] + 4 * i, 2) for i in (8, 10))] + refresh(f))


def describe(buffer, at, size, first=None):
    """A frame buffer that is a part of the main window's frame."""
    (x, y), (w, h), g = at, size, FRAME; q = 5 if g['ten'] else 4
    scaler.write(([] if first is None else [(buffer, first)]) + [(buffer + 4, w << 14 | 0x2ee0), (buffer + 8, 0x110000 | h), (buffer + 0x2c, g['format'] | 1 << 2), (buffer + 0x30, g['step']),
                 (buffer + 0x34, g['lines']), (buffer + 0x38, g['y'] + y * (g['step'] & 0xffff) + x * q // 4), (buffer + 0x3c, g['c'] + y * (g['step'] >> 16) + x * q // 2),
                 (buffer + 0x44, 0x10000000 | h << 14 | w)])


def show(on=True):
    f = need(); scaler.write((ours(f['show']) if on else lgs(f['show'][::-1])) + refresh(f))


def close(ways=(1, 2, 3), lost=False):
    """LG's values everywhere, without asking the chip anything: it may be busy. lost: nobody knows any more what was open."""
    f = firmware()
    if not f: return
    if lost:
        bits = [*f['plain'], f['depth']]; copy, start = f['way2'][-1], f['way3'][0]; now = scaler.read(*((a, 1) for a, _, _ in (*bits, copy, start)))
        ways = [1] + [2] * (now[copy[0]] != copy[1]) + [3] * (now[start[0]] != start[1]); FRAME['was'] = [(a, now[a] & ~mask) for a, mask, _ in bits]
    scaler.write(lgs(f['show'][::-1]))
    for way in sorted(ways, reverse=True): leave(way)
    whole_unit3(f, None); select(f, 3)                                                            # way 2 may have used it, see unit_of()
    scaler.write(lgs([*f['store'], f['keep']]) + FRAME.get('was', []) + [(f['cache'][0], 0)] + refresh(f)); FRAME.clear()


# ---- the inputs in it --------------------------------------------------------------------------------------------------------------------

def select(f, unit, receiver=None):
    """Which receiver feeds a capture unit; without one the main window's, as LG has it."""
    at = 4 * unit; now = register(f['selector'])
    register(f['selector'], now & ~(0xf << at) | (now & 0xf if receiver is None else receiver + 2) << at)


def unit_of(way, second): return 3 if way == 2 and second else way                                # LG's second window has unit 2


def join(way, receiver, signal, at, second=False):
    """An input's picture in the frame. signal: (width, height, Hz, clock in kHz), at: (x, y) of its upper left corner."""
    f = need(); w, h, hz, khz = signal; size = h << 16 | w; unit = unit_of(way, second); r = record(f, way); ten = int(FRAME['ten'])
    if w > 1920 or (way == 3 and h > 1080): raise OSError('%dx%d is too large for this pane' % (w, h))
    # as LG describes an RGB signal from a computer
    line = [1, size, 0, 3, 0, 1, 4, 1, 2, 0, 2, 0, 0, 0, 0, 0, 6, 0, 0, 0, 0, 0, hz * 10 << 16, khz, 0]
    todo = {0x0: 0x01060000 | unit << 20 | unit << 12, 0x4: 0x00121010 | ten << 18 | way << 8 | unit, 0xc: 0x2a, 0x10: 0x41, 0x18: 0x2e67, 0x2c: 1,
            0x6c: 0x40000280 | hz * 10 << 14 | receiver * 2, 0x78: 0x30, 0xa4: size, 0x13c: size, 0x144: size, 0x190: size, 0x288: 0x0fffffff}
    if way == 1:
        describe(f['buffers'][1], at, (w, h)); scaler.write(ours(f['way1'])); before = register(f['selector'])
        source(2, 6, 3, receiver); register(f['selector'], before)                                # LG's driver turns the second window's unit to this input: back,
        select(f, 1, receiver)                                                                    # and unit 1 instead
        scaler.write([(f['timing'] + 100 + 4 * i, x) for i, x in enumerate(line)] + [(r + o, x) for o, x in todo.items() if o not in (0, 0x18, 0x6c)] + [(r + 0x140, 0), (r + 0x148, 0)])
        turns(f, 1, True)
    if way == 2:
        select(f, unit, receiver); describe(f['buffers'][2], at, (w, h))
        if unit == 3: whole_unit3(f, size)
        scaler.write([(f['timing'] + 100 * unit + 4 * i, x) for i, x in enumerate(line)]); turns(f, 2, True); scaler.write(ours(f['way2'])); time.sleep(0.03)
        scaler.write([(f['active2'] + 0x28c, 0)] + [(r + o, todo.get(o, 0)) for o in range(0, 0x298, 4)]); time.sleep(0.03)
        switch(f, 'writer2', True)
    if way == 3:
        # Not in LG's memory for it: that has no room for its first pictures in full colour, what follows belongs to other programs
        describe(f['buffers'][3], AWAY, (1920, 1080)); select(f, 3, receiver); scaler.write(ours(f['way3'])); scaler.send(f['start']); time.sleep(0.15); n = scaler.read((r, 4), (r + 0x6c, 1))
        if n[r] >> 20 & 0xff != 0x13: raise OSError('the way for recording did not start')
        describe(f['buffers'][3], at, (w, h))
        scaler.write([(f['out3'][0], size), (r + 4, n[r + 4] & ~0xc0000 | ten << 18), (r + 0x6c, n[r + 0x6c] & ~0xf | receiver * 2), (r + 0xa4, size), (r + 0xc, n[r + 0xc] & ~0x30 | 0x20), (r + 0x288, 0x0fffffff)])
        time.sleep(0.05); whole_unit3(f, size)


def whole_unit3(f, size):
    for a, lg, new in f['unit3']: register(a, lg if size is None else size if new is None else new)


def blacken(f, way, on): register(f['mute'][way], 0x31008080 if on else 0x8080)


def leave(way, second=False):
    """The way is LG's again; the last picture stays in the frame."""
    f = firmware()
    if not f: return
    if way == 1:
        before = register(f['selector']); source(2, 0, 0, 0); time.sleep(0.05); register(f['selector'], before); select(f, 1)
        turns(f, 1, False); scaler.write(lgs(f['way1']) + [(f['cache'][1], 0)])                                       # 0: LG's code works its addresses out again
    if way == 2:
        switch(f, 'writer2', False)
        copy = f['way2'][-1][0]                                                                   # its task has to come to rest before its code is changed
        for _ in range(2): scaler.write([(copy, f['nothing']), (record(f, 2) + 0x10, 0), (f['active2'] + 0x10, 0)]); time.sleep(0.08)
        scaler.write(lgs(f['way2'])); turns(f, 2, False); register(f['mute'][2], 0)
        if second: whole_unit3(f, None)
        select(f, unit_of(2, second))
    if way == 3:
        if 'step' in FRAME: describe(f['buffers'][3], AWAY, (1920, 1080)); time.sleep(0.05)                 # it goes on for a few pictures, in LG's size again
        scaler.send(f['stop']); time.sleep(0.1); scaler.write(lgs(f['way3']) + [f['out3']]); whole_unit3(f, None); select(f, 3)
    if way != 2: register(f['mute'][way], 0x8080)


def black(places, receiver, signal, way=3, home=None):
    """Fill parts of the frame, (x, y, width, height), with black: memory that nobody has written to shows as green and other noise, or as something
    that was there before. A way that is free or has an input, `way`, does it: it "shows" that input, muted, at one place after the other.
    Free: way 3 with a piece of the main input, whose signal is there for sure. In use, with its pane at `home`: it leaves the pane alone for a
    moment, the last picture stays there; all of its picture has to fit into every place. Nothing but black is ever seen."""
    f = need(); b = f['buffers'][way]; (tw, th), two = signal[:2], 2 / signal[2] + 0.01
    if home is None: tw, th = min(1920, tw, *(p[2] for p in places)), min(1080, th, *(p[3] for p in places))
    try:
        if home is None: join(way, receiver, (tw, th, *signal[2:]), AWAY); time.sleep(0.08)         # LG's code sets the mute when a way starts: ours after that
        else: describe(b, AWAY, (tw, th)); time.sleep(two)
        was = register(f['mute'][way]); blacken(f, way, True); time.sleep(two)
        for x, y, w, h in places:
            for ty in range(y, y + h, th):
                for tx in range(x, x + w, tw):
                    describe(b, (grid(min(tx, x + w - tw), FRAME['ten']), min(ty, y + h - th)), (tw, th)); time.sleep(two + 1 / signal[2])
        describe(b, AWAY, (tw, th)); time.sleep(two)
        if home is not None: register(f['mute'][way], was); time.sleep(two); describe(b, home, (tw, th))
    finally:
        if home is None: leave(way)


def intact(joined, second=False):
    """What somebody has changed: 'main', or the ways in `joined` {way: receiver} that lost their input. LG's driver turns all capture units back to
    its own two whenever one of these changes, a screenshot takes way 3 away."""
    f = need(); m, r3 = f['main'], record(f, 3)
    now = scaler.read((m + 0x30, 1), (m + 0x38, 1), (record(f, 0) + 0x144, 1), (record(f, 0) + 0xc, 1), (f['show'][1][0], 1), *([(r3, 1)] if 3 in joined else [])); g = FRAME
    if not g or (now[m + 0x30], now[m + 0x38], now[f['show'][1][0]]) != (g['step'], g['y'], f['show'][1][2]): return ['main']
    if (now[record(f, 0) + 0x144], now[record(f, 0) + 0xc]) != (H << 16 | W, FULL_COLOUR): window(g['own'])
    selector = register(f['selector'])
    return [way for way, receiver in joined.items() if selector >> 4 * unit_of(way, second) & 0xf != receiver + 2 or (way == 3 and now[r3] >> 20 & 0xff != 0x13)]
