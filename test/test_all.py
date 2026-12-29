"""Everything that can be tested without a TV: python3 test/test_all.py"""
import json, os, struct, subprocess, sys, zlib
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [H + '/tv', H + '/homeassistant/webos_multiview']; sys.dont_write_bytecode = True
import changes, compose, edid, layouts, scaler, service, split

# A made-up TV: LG's structure, HDMI 2 (CEC address 2.0.0.0), one audio format
base = bytearray(edid.HDR + bytes.fromhex('1e6dcd810101010101210103 80a05a780aee91a3544c99260f5054'.replace(' ', ''))).ljust(127, b'\0'); base[126] = 1
data = bytes((0x23, 0x09, 0x57, 0x07, 0x67, 3, 0x0c, 0, 0x20, 0, 0xb8, 0x44, 0xe3, 5, 0xc0, 0))
stock = edid.check(bytes(base)) + edid.check(bytes((2, 3, 4 + len(data), 0xf1)) + data)
bad = 0


def ok(name, good, seen=''):
    global bad
    if not good: bad += 1; print('FAIL', name, seen)


def parse(d):
    clk = struct.unpack_from('<H', d)[0] / 100; w, hb = d[2] | (d[4] >> 4) << 8, d[3] | (d[4] & 15) << 8; h, vb = d[5] | (d[7] >> 4) << 8, d[6] | (d[7] & 15) << 8
    return w, h, clk * 1e6 / (w + hb) / (h + vb), clk, vb


for k, (name, panes) in layouts.LAYOUTS.items():
    cells = sum(w * h for _, _, w, h in panes); ok(k + ' fills the screen', cells == 3840 * 2160, cells)
    ok(k + ' overlaps nowhere', all(a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1] for i, a in enumerate(panes) for b in panes[:i]))
    ok(k + ' whole points at every text size', all(w * 100 % (s * 1) == 0 for _, _, w, _ in panes for s in (100, 125, 150, 200, 300)))
    m = layouts.mirror_of(k); ok(k + ' mirror goes both ways', m is None or layouts.mirror_of(m) == k, m)
    for _, _, w, h in panes:
        e, modes = edid.build(stock, w, h, name='Split %dx%d' % (w, h)); pw, ph, hz, clk, vb = parse(e[54:72])
        ok('%dx%d: size' % (w, h), (pw, ph) == (w, h), (pw, ph)); ok('%dx%d: rate' % (w, h), abs(hz - modes[0]['hz']) < 0.01 and round(hz) in (60, 120), hz)
        ok('%dx%d: fits HDMI 2.0 and leaves time between pictures' % (w, h), clk <= 600 and vb >= edid.MIN_VBLANK, (clk, vb))
        ok('%dx%d: 120 Hz up to 2160 wide' % (w, h), (round(hz) == 120) == (w <= 2160), hz); ok('checksums', all(sum(e[i:i + 128]) % 256 == 0 for i in (0, 128)) and len(e) == 256)
        ok('port, sound and name kept', edid.port_of(e) == 2 and b'\x23\x09\x57\x07' in e and split.ours(e) and not split.ours(stock))
t = edid.timing(1680, 2160, 120, pace=True); ok("two computers: lines at the TV's pace, not quite its rate", abs((1680 + 160) * 2160 / t['clk'] / 1000 - 8) < 0.01 and 119.9 < t['hz'] < 119.99, t)
ok('too wide for that: as little blanking as works', edid.timing(2160, 2160, 120, pace=True) == edid.timing(2160, 2160, 120)); ok('hub quirk avoided', edid.timing(1920, 2160, 60)['clk'] == 277.24); ok('too fast for the cable', edid.timing(2400, 2160, 120) is None)
ids = [edid.build(stock, w, h)[0][12:16] for w, h in {p[2:] for _, ps in layouts.LAYOUTS.values() for p in ps}]; ok('every size has its own identity', len(set(ids)) == len(ids))
ok('another identity on request', edid.build(stock, 1200, 720, version=2)[0][12:16] not in ids and edid.build(stock, 1200, 720, version=2)[0][54:126] == edid.build(stock, 1200, 720)[0][54:126])
ok('the wide pane is the main window', layouts.main_of(layouts.LAYOUTS['25'][1], [0, 1]) == 1 and layouts.main_of(layouts.LAYOUTS['50'][1], [0, 1]) == 0)
# Players of any app: with a pretend /proc. 7 has the library, 8 loads it later, 9 never does, 10 starts while the split is on
p = changes.Players(); done, has, procs, clock = [], {'7'}, ['self', '7', '8', '9'], [100.0]; real = changes.os, changes.time
changes.os = type('os', (), {'listdir': staticmethod(lambda _: list(procs))}); changes.time = type('time', (), {'time': staticmethod(lambda: clock[0])})
p.one = lambda pid, on: done.append((pid, on)) or 'done' if pid in has else None
p.look(); ok('no split: players are left alone', done == [], done)
ok('players that are there', p.all(True) == 'done' and done == [('7', True)], done)
has.add('8'); clock[0] += 1; p.look(); p.look(); ok('one that loads the library later, once', done[1:] == [('8', True)], done)
procs.append('10'); has.add('10'); clock[0] += 1; p.look(); ok('and a new one', done[2:] == [('10', True)], done)
clock[0] += 60; has.add('9'); p.look(); ok('nothing old is looked at for ever', len(done) == 3, done)
done.clear(); p.all(False); p.look(); ok('and all of them back at the end', {d for d in done} == {(x, False) for x in has}, done); changes.os, changes.time = real
ok('the instruction keeps its length', len(p.LG) == len(p.OURS) == 6)
ok('branch, checked with a disassembler', changes.beq(0x65430, 0x65544).hex() == '00f08880', changes.beq(0x65430, 0x65544).hex())

split.STATE = split.LAST = "/nonexistent"; conf = {**split.DEFAULTS}
split.write('/tmp/ws-test-last.json', {'layout': '2x2', 'sources': ['hdmi2'], 'pip': None}); split.LAST = '/tmp/ws-test-last.json'; ok('after a power-off the last split is known', split.state() == {'state': 'full', 'layout': '2x2', 'sources': ['hdmi2'], 'pip': None}, split.state()); split.LAST = '/nonexistent'; os.remove('/tmp/ws-test-last.json')
ok('panes are filled', split.fill(['hdmi2'], 4, conf) == ['hdmi2', 'hdmi1', 'youtube.leanback.v4', 'com.webos.app.browser'], split.fill(['hdmi2'], 4, conf))
ok('no third input where it cannot be shown', split.fill(['hdmi3', 'hdmi4'], 3, conf)[2] == 'youtube.leanback.v4')
ok('an input with a picture comes before an app', split.fill(['hdmi2', 'hdmi1'], 3, conf, 3, ['hdmi1', 'hdmi2', 'hdmi3']) == ['hdmi2', 'hdmi1', 'hdmi3'])
P = {k: p for k, (_, p) in layouts.LAYOUTS.items()}
for k, panes in P.items():
    n = list(range(len(panes))); main = layouts.main_of(panes, n); w = layouts.ways(panes, [i for i in n if i != main])
    ok(k + ': every pane can show an input', len(w) == len(n) - 1 and len(set(w.values())) == len(w), w); ok(k + ': what the ways can', all(panes[i][2] <= 1920 and (way != 3 or panes[i][3] <= 1080) for i, way in w.items()), w)
    ok(k + ': the TV can take screenshots with up to three inputs', len(n) > 3 or 3 not in w.values())
ok('the other input is the main one while the large pane\'s computer sleeps', layouts.main_of(P['1+2'], [1, 2]) == 1 and layouts.main_of(P['1+2'], []) is None)
tall, low = (0, 0, 1200, 2160), (0, 0, 640, 720); ok('a tall pane never gets way 3', layouts.ways([tall, low, low, tall], [1, 2, 3]).get(3) in (1, 2) and len(layouts.ways([tall] * 4, [1, 2, 3])) == 2)
for place in layouts.PLACES:
    for size in layouts.SIZES:
        x, y, w, h = layouts.floating(place, size); ok('picture in picture %s %s' % (place, size), x >= 60 and y >= 60 and x + w <= 3780 and y + h <= 2100 and w * 9 == h * 16 and not (x | y) & 1, (x, y, w, h))
ok('pages use the two page apps', split.apps_of(['http://a', 'hdmi1', 'http://b', 'http://c']) == ['org.webosmultiview.page1', 'com.webos.app.hdmi1', 'org.webosmultiview.page2', None])

for a, want in ((['hdmi2', 'YouTube', 'pip=hdmi3'], (['hdmi2', 'youtube.leanback.v4'], ('hdmi3', 'br', 'm'))), (['pip=YouTube,tl,s'], ([], ('youtube.leanback.v4', 'tl', 's'))),
                (['pip=http://a.b/c?d=e,f,c'], None), (['hdmi1'], (['hdmi1'], None)), (['hdmi1', 'pip=hdmi2,middle'], None)):
    try: r, p = split.parse(a, conf); got = r, p and (p['source'], p['place'], p['size'])
    except split.Failed: got = None
    ok('parse %s' % a, got == want, got)

L = json.loads(subprocess.run([sys.executable, '-B', H + '/tv/split.py', 'layouts'], capture_output=True, text=True).stdout)
for p, want in (('Off', ['stop']), ('62 | 38', ['start', '62']), ('start 56 hdmi2 hdmi1', ['start', '56', 'hdmi2', 'hdmi1']), ('swap', ['swap']), ('resume', ['resume']), ('start 50; reboot', None), ('start 2x2 hdmi1 hdmi2 hdmi3 hdmi4 pip=YouTube,br,s', ['start', '2x2', 'hdmi1', 'hdmi2', 'hdmi3', 'hdmi4', 'pip=YouTube,br,s']), ('sound pip', ['sound', 'pip']), ('pip tl l', ['pip', 'tl', 'l']), ('full 9 1', None), ('pip /tmp', None), ('reboot', None), ('start 50 $(id)', None)):
    ok('command %r' % p, service.command_for(p, L) == want, service.command_for(p, L))
d = service.discovery(L)['components']; ok('entities', len(d['layout']['options']) == len(L) + 1 and all(x['unique_id'] for x in d.values()))

# Home or an app in front of a split: it waits, and an input chosen meanwhile ends it
# What is refused before anything on the TV is touched: a "web page" that is something else, and a folder in /tmp that another program made
keep_ = split.inputs, split.power; split.inputs, split.power = lambda: {'hdmi1': dict(name='PC', plugged=True, signal=True)}, lambda: 'Active'
for bad_ in ('file:///etc/passwd', 'javascript://x', 'ftp://x/y'):
    try: split.plan('50', ['hdmi1', bad_]); ok('refused: %s' % bad_, False)
    except split.Failed as e: ok('refused: %s' % bad_, 'http' in str(e), str(e))
split.inputs, split.power = keep_
import tempfile
with tempfile.TemporaryDirectory() as t:
    was_ = split.RUN; os.mkdir(t + '/real'); os.symlink(t + '/real', t + '/link'); out_ = sys.stdout; sys.stdout = open(os.devnull, 'w')
    split.RUN = t + '/link'; link = split.main(['layouts']); split.RUN = t + '/new'; new_ = split.main(['layouts']); sys.stdout = out_; split.RUN = was_
    ok('a folder in /tmp that is not ours is not used', link == 1 and new_ is None and not os.listdir(t + '/real'), (link, new_))


class Quiet(split.Split):
    def __init__(self, multi=False):
        self.p = dict(sources=['hdmi1', 'hdmi2', 'youtube'], apps=['com.webos.app.hdmi1', 'com.webos.app.hdmi2', 'youtube'], ins=[0, 1], composed=True, pip=None); self.main = 1; self.heard = 0; self.multi = multi
        self.behind = self.mixed = False; self.ear = 0; self.frame = not multi; self.stale = set(); self.said = []; self.reset()
    def loosen(self): self.frame = False; self.said.append('loosen')
    def say(self, s, **k): self.said.append(s)
    def start(self, p, without=()): self.behind = False; self.said.append('start')
    def until(self, ready, seconds, step=0): return next((r for r in (ready() for _ in range(3)) if r), None)
    def pause(self, seconds): pass
    def receiver(self, i): return i


split.multiview = lambda: {}


def looks(q, *front, sxs=False):
    """What look() says while LG names these apps, the last one for good."""
    left = list(front); split.foreground = lambda: left.pop(0) if left[1:] else left[0]; split.on_screen = lambda: sxs; q.nudged = True; q.said.clear(); return q.look()


split.audio.listen = lambda r: None; real_time, split.time = split.time, type('T', (), dict(time=staticmethod(split.time.time), sleep=staticmethod(lambda s: None), strftime=split.time.strftime)); split.log = lambda *a: None
q = Quiet(); home, one, two = 'com.webos.app.home', 'com.webos.app.hdmi1', 'com.webos.app.hdmi2'
ok('Home in front: it waits', looks(q, home) is False and q.behind and q.said == ['loosen', 'behind'], q.said)
ok('and goes on waiting, behind an app too', looks(q, home) is False and looks(q, 'youtube') is False and looks(q, '') is False and q.behind and not q.said, q.said)
ok('only on the way from Home to an app', looks(q, two, 'youtube') is False and q.behind and q.nudged and not q.said, q.said)
ok('the main input again: back', looks(q, two) is False and q.said == ['start'], q.said)
q = Quiet(True); looks(q, '', home); ok('LG closes its windows, nothing is in front for a moment, then Home: it waits', q.behind, q.said)
q = Quiet(); looks(q, home); ok('another input chosen: over', looks(q, one) is True, q.said)
q = Quiet(); looks(q, home); ok('one that was not in it: over', looks(q, 'com.webos.app.hdmi4') is True, q.said)
ok('another input over the split itself: over', looks(Quiet(), 'com.webos.app.hdmi4') is True); ok('one of its apps alone: over', looks(Quiet(True), 'youtube') is True); ok('its windows are still there', looks(Quiet(True), home, sxs=True) is False)
q = Quiet(); looks(q, home); q.do(['resume']); ok('asked to come back', q.said[-1] == 'start', q.said)
q = Quiet(); looks(q, home)
try: q.do(['sound', '1']); ok('no sound from a pane that is not there', False)
except split.Failed: ok('no sound from a pane that is not there', q.behind)
split.time = real_time

# LG's own toolbar: the sound is where it says, and X at the picture in picture leaves the panes behind it
def lg(order, *heard): split.multiview = lambda: {'appList': {str(n): {'appId': a} for n, a in enumerate(order)}, 'audioOutList': [{'index': n} for n in heard]}
q = Quiet(True); q.p['pip'] = {'source': 'youtube'}; both = ['youtube', 'com.webos.app.hdmi2']
lg(both, 1); ok('sound of an input: LG has it in its main window, which is not the first in its list', q.heed() is False and q.heard == 0)
lg(both, 0); ok('moved to the picture in picture', q.heed() is True and q.heard == 2 and q.heed() is False, q.heard)
lg(both, 1); ok('and back: the input that was heard before', q.heed() is True and q.heard == 0, q.heard)
lg(both, 1, 0); ok('mixed', q.heed() is True and q.mixed and q.heard == 0 and q.heed() is False); lg(both, 1); ok('and not any more', q.heed() is True and not q.mixed)
asked = []; split.call = lambda uri, payload=None, wait=8: asked.append((uri.split('/')[-1], payload)) or (lg(both, 0) if 'switchAudio' in uri else lg(both, 0) if 'setMix' in uri else None) or {}
q.listen(2); ok('our menu moves it the same way', [a for a, _ in asked] == ['switchAudio'] and q.heard == 2, asked); asked.clear(); lg(both, 1, 0); q.listen(2); ok('and ends the mixing', asked == [('setMixAudio', {'index': 0, 'audioProperty': 'normal'})], asked)
running = ['com.webos.app.hdmi1', 'com.webos.app.hdmi2']; split.call = lambda uri, payload=None, wait=8: {'running': [{'id': a} for a in running]}; split.plan = lambda *a: a; q.p.update(layout='50', sources=['hdmi1', 'hdmi2', 'youtube']); begun = []; q.start = lambda p, without=(): begun.append(p)
ok('X at the picture in picture: the two panes again', q.shut() is True and begun == [('50', ['hdmi1', 'hdmi2'])], begun); running.append('youtube'); ok('an input chosen instead: over', q.shut() is False); running.pop(); q.p['layout'] = '1'; ok('nothing was behind it but one', q.shut() is False); split.multiview = lambda: {}

# The scaler chip, made up: LG's words are only replaced where they are the known ones, and close() writes every one of them back
f = next(iter(compose.FIRMWARE.values())); colour = next(iter(scaler.FIRMWARE.values())); ok('one list of firmware versions', list(compose.FIRMWARE) == list(scaler.FIRMWARE))
lgs = [*f['show'], *f['store'], f['keep'], *f['way1'], *f['way2'], *((a, lg * 0x01010000, None) for a, lg in f['turns'].values()), *f['way3']]; second_ = [*colour['words'], *colour['second'], (colour['pointer'][0], colour['pointer'][1], 0)]
ok('no word twice, but for the pointer both use', len({a for a, _, _ in lgs + second_}) == len(lgs + second_) - 1)
spans = sorted((a, a + 4 * len(w)) for a, w in ((colour['detour'], colour['code']), f['code'])); ok('our code does not overlap and leaves the spare word alone', spans[0][1] <= spans[1][0] and spans[1][1] <= colour['spare'], spans)
m, own, signal = f['main'], (1920, 2160), (1920, 1080, 120, 285790); mem, reg, sent, asked = {}, {}, [], []
SELECT = 0x44444; registers = {f['selector']: SELECT, **{a: lg for a, lg, _ in f['unit3']}, **{a: 0x8080 for a in (f['mute'][1], f['mute'][3])}, f['mute'][2]: 0, **{a: f['off'] | 5 for a in f['writer2']}}

debug = list(range(100, 100 + len(f['guard']['code']))); f['guard']['lg'] = zlib.crc32(struct.pack('<%dI' % len(debug), *debug)); early = []      # LG's code there, made up


def wake():
    mem.clear(); mem.update({a: lg for a, lg, _ in lgs + second_}); mem.update({a: 0x33 & ~bits for a, bits, _ in (*f['plain'], f['depth'])}); reg.clear(); reg.update(registers); sent.clear(); asked.clear()
    mem.update({f['guard']['jump'][0]: f['guard']['jump'][1], **{f['guard']['at'] + 4 * i: x for i, x in enumerate(debug)}}); compose.guard.__defaults__[0].clear(); early.clear(); compose.TURNS.clear()
    mem.update({f['out3'][0]: f['out3'][1], m + 0x2c: 3 << 2 | 2, m + 0x30: 9600 << 16 | 4800, m + 0x34: 1 << 18, m + 0x38: 0x91f73000, m + 0x3c: 0x69800000}); compose.LOADED.clear(); compose.FRAME.clear(); compose.known.__defaults__[0].clear(); scaler.code.__defaults__[0].clear()


def send(*c):
    sent.extend(c)
    for x in c:
        w = x.split()
        if w[0] == 'wr': mem[int(w[1], 16)] = int(w[2], 16)
        if x == f['start']: early.append(at(f['buffers'][3])[0] if f['buffers'][3] + 0x38 in mem else None); mem[compose.record(f, 3)] = 0x01363000
        if x == f['stop']: mem[compose.record(f, 3)] = 0x0fe90000


def answer(*r): return {a + 4 * i: mem.get(a + 4 * i, 0) for a, n in r for i in range(n)}
def differs(): return [hex(a) for a, lg, _ in lgs + second_ if mem[a] != lg] + [hex(a) for a, x in registers.items() if reg[a] != x] + [hex(a) for a, bits, _ in (*f['plain'], f['depth']) if mem[a] != 0x33 & ~bits]
def cells():
    """What was painted black, in pieces of 120 x 120."""
    return {(cx, cy) for x, y, w, h in painted for cx in range(x // 120, (x + w) // 120) for cy in range(y // 120, (y + h) // 120) if y < 2160}


def slept(s):
    """While the program waits the ways write: note where a muted one does."""
    for way, b in f['buffers'].items():
        if way == 3 and mem.get(compose.record(f, 3)) == 0x01363000 and reg[f['mute'][3]] != 0x31008080: bare.append(mem.get(b + 0x38, 0) - 0x91f73000)
        if reg.get(f['mute'][way]) == 0x31008080 and b + 0x38 in mem and compose.FRAME.get('ten'): y, c = at(b); painted.append(((y % 4800) * 4 // 5, y // 4800, mem[b + 0x44] & 0x3fff, mem[b + 0x44] >> 14 & 0x3fff))


painted, bare = [], []
def at(buffer): return mem[buffer + 0x38] - 0x91f73000, mem[buffer + 0x3c] - 0x69800000


version, scaler.version = scaler.version, lambda: next(iter(scaler.FIRMWARE)); real_read, scaler.read, scaler.send = scaler.read, answer, send; compose.time.sleep = slept
compose.source = lambda *a: asked.append(a); compose.register = lambda a, v=None: reg[a] if v is None else reg.update({a: v})
for name, joined, second in (('nothing', {}, False), ('one', {1: 3}, False), ('two', {1: 3, 2: 0}, False), ('three', {1: 3, 2: 0, 3: 1}, False), ('two and an input in the second window', {1: 3, 2: 0}, True)):
    wake(); compose.open_frame(own, (0, 0), True, second); places = {1: (1920, 0), 2: (1920, 1080), 3: (0, 1080)}
    ok(name + ': nothing is shown before show()', all(mem[a] == lg for a, lg, _ in f['show'])); painted.clear(); bare.clear(); compose.black([(0, 0, 3840, 2160)], 2, (1920, 2160, 120, 571000))
    ok(name + ': nothing but black is written meanwhile', bare and all(y >= 2160 * 4800 for y in bare), bare); ok(name + ': way 3 is told where to write before it starts', early and all(y == 2160 * 4800 for y in early), early)
    ok(name + ': all is black, and way 3 is free again', cells() == {(x, y) for x in range(32) for y in range(18)} and reg[f['mute'][3]] == 0x8080 and reg[f['selector']] == SELECT and mem[f['out3'][0]] == f['out3'][1], (len(cells()), hex(reg[f['selector']])))
    for way, receiver in joined.items(): compose.join(way, receiver, signal, places[way], second)
    compose.show(); ok(name + ': each unit has its receiver', all(reg[f['selector']] >> 4 * compose.unit_of(w, second) & 15 == r + 2 for w, r in joined.items()), hex(reg[f['selector']]))
    ok(name + ': each picture at its place', all(at(f['buffers'][w]) == (places[w][1] * 4800 + places[w][0] * 5 // 4, places[w][1] * 9600 + places[w][0] * 5 // 2) for w in joined)); ok(name + ': as it was left', compose.intact(joined, second) == [], compose.intact(joined, second))
    turn = {w: mem[a] // 0x01010000 for w, (a, _) in f['turns'].items()}; used = [w for w in (2, 1) if w in joined]
    ok(name + ': the ways in use go before the main window', [turn[w] for w in used + [0]] == list(range(15, 14 - len(used), -1)) and all(turn[w] == f['turns'][w][1] for w in (1, 2) if w not in joined), turn)
    if 3 in joined: ok(name + ': way 3 makes no picture of another size', mem[f['out3'][0]] == 1080 << 16 | 1920)
    busy = 2 if second else 3
    if busy in joined and (second or len(joined) > 2):
        before = dict(mem), dict(reg); painted.clear(); compose.black([(1920, 0, 1920, 1080)], joined[busy], signal, busy, places[busy])
        ok(name + ': a way in use paints another pane black and is as before', cells() == {(x, y) for x in range(16, 32) for y in range(9)} and (dict(mem), dict(reg)) == before, sorted(cells())[:3])
    if 1 in joined: now = reg[f['selector']]; reg[f['selector']] = SELECT; ok(name + ': LG took the units back', 1 in compose.intact(joined, second)); reg[f['selector']] = now
    if 3 in joined: mem[compose.record(f, 3)] = 0; ok(name + ': a screenshot took way 3', 3 in compose.intact(joined, second)); compose.join(3, 1, signal, places[3])
    asks = []; scaler.read = lambda *r: asks.append(r) or answer(*r); compose.close(set(joined)); scaler.full_quality(False); scaler.read = answer
    ok(name + ": LG's values are back", not differs(), differs()); ok(name + ': without a question to the chip', not asks)
wake(); compose.open_frame(own, (0, 0)); [compose.join(w, r, signal, (1920, 0)) for w, r in ((1, 3), (2, 0), (3, 1))]; compose.show(); compose.FRAME.clear(); compose.TURNS.clear(); compose.close(lost=True); scaler.full_quality(False)
ok("the service died: LG's values are back", not differs(), differs())
wake(); mem.update({m + 0x30: 7680 << 16 | 3840, m + 0x34: 0}); compose.open_frame((2160, 2160), (0, 0), False); compose.join(1, 3, (1680, 2160, 120, 1), (2160, 0))
ok('8 bit frames', mem[f['depth'][0]] & 0x300 == 0x200 and compose.LOADED[8] == f['eight'][8] and at(f['buffers'][1]) == (2160, 4320), at(f['buffers'][1]))
wake(); mem.update({m + 0x30: 7680 << 16 | 3840, m + 0x34: 0}); compose.open_frame((2640, 2160), (0, 0), False); compose.join(3, 1, (1200, 720, 120, 125660), (2640, 1440))
ok('way 3 makes its picture as large as the pane, not 1920 x 1080', mem[f['out3'][0]] == 720 << 16 | 1200 and at(f['buffers'][3]) == (1440 * 3840 + 2640, 1440 * 7680 + 5280)); compose.close({3}); ok('and the size is LG\'s again', mem[f['out3'][0]] == f['out3'][1])
# LG takes the frame's memory away: the chip itself sends all writers to the other half of the frame, which is never given away
g = f['guard']; held = lambda: [mem[g['at'] + 4 * i] for i in range(len(debug))]; wake(); compose.open_frame(own, (0, 0)); compose.close(set())
ok('the chip looks after the memory, also after the end', mem[g['jump'][0]] == g['jump'][2] and held() == [0x91f73000 if w is None else w for w in g['code']], [hex(w) for w in held()])
ok('it jumps to the code behind its two words', g['jump'][0] + 4 + ((g['jump'][2] & 0xffffff) >> 6) == g['at'] + 8 and g['jump'][2] >> 24 == g['jump'][1] >> 24)
compose.guard.__defaults__[0].clear(); sent.clear(); compose.open_frame(own, (0, 0)); ok('the next one finds it there', not any(' 0x%08x ' % (g['at'] + 4 * i) in x for x in sent if x[0] == 'w' for i in range(len(debug))))
compose.guard.__defaults__[0].clear(); mem[m + 0x38], mem[m + 0x3c] = 0x6a000000, 0x92000000; compose.guard((0x6a000000, 0x92000000)); ok('the half that stays, whichever it is', held()[1] == 0x92000000)
for what, change in (('other code there', {g['at'] + 8: 5}), ('another way into it', {g['jump'][0]: 5}), ('all of the frame in that memory', {m + 0x38: 0x6f000000})):
    wake(); mem.update(change); before = {a: mem[a] for a in (g['jump'][0], *(g['at'] + 4 * i for i in range(len(debug))), f['store'][0][0], f['keep'][0], m + 0x238) if a in mem}
    try: compose.open_frame(own, (0, 0)); ok(what + ': no split', False)
    except OSError: ok(what + ': no split, and nothing changed', all(mem.get(a) == v for a, v in before.items()) and mem[f['keep'][0]] == f['keep'][1])
wake(); mem[f['store'][0][0]] = 1; before = dict(mem)
try: compose.open_frame(own, (0, 0)); ok('other code is left alone', False)
except OSError: ok('other code is left alone', mem == before)
wake(); compose.open_frame(own, (0, 0))
for way, g in ((1, (2160, 2160, 120, 1)), (3, (1920, 2160, 120, 1))):
    try: compose.join(way, 0, g, (0, 0)); ok('too large for way %d' % way, False)
    except OSError: ok('too large for way %d' % way, True)
ok('the grid: 10 bit only where all panes start on it', compose.fits_ten([0, 1920]) and not compose.fits_ten([0, 2160]) and compose.grid(130, True) == 128 and compose.grid(130, False) == 128)

# Reading: the chip's own messages come first, and an answer to an old question is not taken for one to this
class Log:
    text = ''
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def more(self):
        for _ in range(2): self.text += waiting.pop(0) + '\n' if waiting else ''
        return self.text


def console(*c):
    for x in c:
        w = x.split()
        if w[0] == 'wr' and int(w[1], 16) == colour['spare']: mem[colour['spare']] = int(w[2], 16)
        if w[0] == 'rd': waiting.extend('DE_IPC_RcvMsg 1605: (1-1)Address[ 0x%08x ], Value[ 0x%08x ]' % (int(w[1], 16) + 4 * i, mem[int(w[1], 16) + 4 * i]) for i in range(int(w[2])))
        if x == 'ver': waiting.append('DE_IPC_RcvMsg 1605: (9-9)Revision   : %s not modified' % next(iter(scaler.FIRMWARE)))


scaler.Log, scaler.send, scaler.read = Log, console, real_read; mem[0x100], mem[0x104] = 5, 6; clock = [0.0]; scaler.time.time = lambda: clock[0]; scaler.time.sleep = lambda s: clock.__setitem__(0, clock[0] + 0.04)
waiting = ['DE_IPC_RcvMsg 1605: (1-1)Address[ 0x00000100 ], Value[ 0x00000001 ]'] + ['DE_IPC_RcvMsg 1605: (2-2)[MUTE]'] * 500; ok('read: after 500 other messages', scaler.read((0x100, 2)) == {0x100: 5, 0x104: 6} and clock[0] > 9, clock)
waiting = []; send_, scaler.send = scaler.send, lambda *c: None; clock[0] = 0
try: scaler.read((0x100, 1)); ok('read: a chip that is silent', False)
except OSError: ok('read: a chip that is silent', clock[0] < 8, clock)
scaler.send = send_; waiting = ['x'] * 30; ok('version from the console', scaler.ask() == next(iter(scaler.FIRMWARE)))
ok('the dangerous status file is not used', not any("'/proc/lg/de/status'" in open(H + '/tv/' + n).read() for n in os.listdir(H + '/tv') if n.endswith('.py')))
print('%d PROBLEMS' % bad if bad else 'ALL OK'); sys.exit(bool(bad))
