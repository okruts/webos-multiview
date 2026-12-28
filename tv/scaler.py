"""The scaler chip's own memory: its console, and what lets the TV's second window keep every line, 120 frames a second and full colour.

LG's chip firmware limits the second window to 1920x1080, 60 Hz and 4:2:0. The changes go through the console of LG's own driver and are gone
after a power-off. They are addresses of one firmware version, so they are only used when the chip reports a version listed here; with
any other version the split works, but the second window looks as LG made it."""
import os, random, re, time

CONSOLE, CHIP = '/proc/lg/de/command', '/tmp/webos-multiview/chip'            # /tmp: gone with the power, like everything in the chip
FIRMWARE = {
    '7362-0xf5701f4e': dict(                    # O22N, 2026-06-25, TV firmware 43.21.71
        # (address, LG's value, ours)
        words=(*((0x5039e590 + 0x3c * i, 0, 1) for i in range(8)),      # convert RGB to YCbCr also with full colour, else all is green (LG has eight
                                                                        # records, and takes another one now and then)
               (0x50298778, 0x00001806, 0x00002f76)),   # and above 61.5 -> 121.5 Hz drop every other frame
        second=((0x3ffe2e48, 0x00624000, 0x01400000),    # the second window's frame buffer, brightness then colour: LG's holds four frames of
                (0x3ffe2e50, 0x00312000, 0x02100000),    # 1080 lines; the new place is scaler memory a split does not use
                (0x3ffe2e4c, 0x73931000, 0x74000000),
                (0x3ffe2e44, 0x9194f000, 0x94000000),
                (0x3ffe0504, 0x00001400, 0x00000001),    # the final size limit no longer recognises "second path shown as PIP"
                (0x5020013c, 0x40003387, 0x40003380)),   # PIP height: "at most 1080" -> "keep as it is"
        # Full colour: the format is set by fixed instructions, so the pointer to the next function leads through a detour in unused memory
        # that sets 4:4:4 and switches off the frame buffer's compression (too slow for 4:4:4 at 120 Hz). Source: scaler-colour.S
        pointer=(0x5025530c, 0x4000312c), detour=0x4001ff00, entry=0x10,
        code=(0x4000312c, 0x00000000, 0x00000000, 0x00000000, 0xc8c01bc8, 0x184c6634, 0x7c174bc8,
              0xd23bc813, 0xccd0a8a2, 0xc83bc920, 0x07aed2ab, 0xc910ccd0, 0xfff3c1ab, 0x00000ca0),
        prints=(0x50236c90, 0x4001ee9c, 0x4001ee5c),    # "rd" and "wr" answer in the kernel log (LG: on a serial port). That takes 20 ms a line,
        silent=0x400173c8,                              # so for writes it is a function that only returns 0
        spare=0x4001fffc,                               # a word nobody uses, for read()
        hush=0x503a2a70,                                # 4: most of its own messages are not made
        quiet=(0x50215674, 0x20640000))}                # blanks a debug line printed for every frame at 120 Hz


def version(known=[]):
    """The build of the chip's firmware, or None. Asked for once per power-on, over the console. Not read from /proc/lg/de/status, where it is too: that file
    switches the picture hardware on and off again, and the TV restarts when that happens while LG's software opens or closes a window."""
    if not known:
        try: known.append(open(CHIP).read())
        except OSError: known.append(ask() if os.path.exists(CONSOLE) else None)
        if known[0]:
            os.makedirs(os.path.dirname(CHIP), exist_ok=True)
            with open(CHIP, 'w') as f: f.write(known[0])
    return known[0]


def ask():
    with Log() as log:
        for _ in range(3):
            send('ipc log 1', 'ver'); end = time.time() + 5
            while time.time() < end:
                time.sleep(0.05); m = re.search(r'Revision +: (\w+-0x\w+) not modified', log.more())
                if m: send('ipc log 0'); return m[1]
        send('ipc log 0')


def firmware(): return FIRMWARE.get(version())


def send(*cmds):
    """Commands for the chip's console. They queue: no pause is needed between them (26 writes in 7 ms, all of them arrive)."""
    for c in cmds:
        with open(CONSOLE, 'w') as f: f.write(c + ' end\n')


class Log:
    """What the kernel logs from now on."""
    def __enter__(self): self.fd = os.open('/dev/kmsg', os.O_RDONLY | os.O_NONBLOCK); os.lseek(self.fd, 0, os.SEEK_END); self.text = ''; return self
    def __exit__(self, *_): os.close(self.fd)
    def more(self):
        while True:
            try: self.text += os.read(self.fd, 8192).decode(errors='replace')
            except BlockingIOError: return self.text
            except BrokenPipeError: pass                                                    # older lines were overwritten before we read them


def read(*ranges):
    """{address: word} of the chip's memory; ranges: (address, number of words). Some 40 ms a word.
    Answers come late: while nobody listens the chip keeps its own messages, and it hands over all of those first, 20 ms each. So we wait for as long
    as something comes. And a random number is written and asked for first: only what follows it is an answer to this question."""
    f = firmware(); want = {a + 4 * i for a, n in ranges for i in range(n)}; got = {}
    if not f: raise OSError('the scaler chip is not known')
    with Log() as log:
        for _ in range(4):                                                                    # somebody else may just have switched the log off
            mark = random.randrange(1, 1 << 31)
            send('ipc log 1', 'aeo 0', wr(*f['quiet']), wr(f['spare'], mark), wr(*f['prints'][::2]), 'rd 0x%08x 1' % f['spare'],
                 *('rd 0x%08x %d' % (a + 4 * i, min(16, n - i)) for a, n in ranges for i in range(0, n, 16)), wr(f['prints'][0], f['silent']))
            began = time.time(); end = began + 1.5; lines = 0
            try:
                while time.time() < min(end, began + 15 + len(want) * 0.06):
                    time.sleep(0.02); text = log.more(); n = text.count('DE_IPC_RcvMsg'); t = text.partition('Address[ 0x%08x ], Value[ 0x%08x' % (f['spare'], mark))[2]
                    got = {int(a, 16): int(v, 16) for a, v in re.findall(r'Address\[ 0x(\w{8}) \], Value\[ 0x(\w{8})', t)}
                    if want <= got.keys(): return {a: got[a] for a in want}
                    if n > lines: lines = n; end = time.time() + 1.5
            finally: send('ipc log 0')
    raise OSError('the scaler chip does not answer')


def wr(address, value): return 'wr 0x%08x 0x%08x' % (address, value)
def write(words): f = firmware(); send('aeo 0', wr(f['prints'][0], f['silent']), *(wr(*w) for w in words))


def hush(on): f = firmware(); f and write([(f['hush'], 4 if on else 0)])


def holds(addr, words):
    """True only when the chip reads back exactly these words."""
    try: got = read((addr, len(words)))
    except OSError: return False
    return all(got[addr + 4 * i] == w for i, w in enumerate(words))


def code(loaded=[]):
    """Our code for full colour. It lies in unused memory and stays there until the TV is switched off; nothing uses it without its pointer."""
    f = firmware()
    if not loaded:
        write((f['detour'] + 4 * i, w) for i, w in enumerate(f['code']))
        if not holds(f['detour'], f['code']): return False                                  # a pointer to anything else would crash the chip
        loaded.append(True)
    return True


def full_quality(on=True, second=True):
    """For everything next to the main window; second: also for LG's own second window, when that shows an input and not a video.
    Call it while the split is on screen (on) and after it has ended (off)."""
    f = firmware()
    if not f: return 'chip firmware not known: the second window has 1080 lines and 60 Hz'
    words = lambda name, on: [(a, new if on else lg) for a, lg, new in f[name]]
    # LG's pointer first: the detour is never used with a frame buffer of LG's size
    write([f['quiet']] + ([] if on and second else [f['pointer']] + words('second', False)[::-1]) + words('words', on))
    if not on: send(wr(*f['prints'][:2])); return ''
    if not code(): return 'full detail, reduced colour'
    if second: write(words('second', True) + [(f['pointer'][0], f['detour'] + f['entry'])])
    return 'full detail and colour'
