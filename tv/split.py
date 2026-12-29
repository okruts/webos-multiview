#!/usr/bin/env python3
"""webos-multiview: several sources side by side on an LG TV, each computer in the exact resolution of its pane.

  split.py start <layout> [source ...] [pip=<source>[,place[,size]]]     e.g. start 56 hdmi1 hdmi2 | start 1 hdmi2 pip=YouTube,br,m
  split.py sound <pane>                  hear this pane (1 = the first source; "pip" = the picture in picture)
  split.py pip <place> [size]            move the picture in picture: tl tr bl br c, s m l
  split.py swap                          the same layout, sources moved one pane further
  split.py full <pane>                   end the split and show this pane's source alone
  split.py resume                        back to the split, when Home or an app is in front of it
  split.py stop                          end the split, back to what was shown before
  split.py status | layouts              as JSON

A source is hdmi1..hdmi4, a web address, the id of an app, or the name of one of these from config.json. Any pane can show an HDMI input. One more
source can play video: an app, or an input as picture in picture. Web addresses: two at most. Without sources: the ones used last.
Nothing of LG's is changed on disk; switching the TV off undoes everything."""
import json, os, re, select, shlex, socket, stat, subprocess, sys, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio, changes, compose, edid, hdmi, layouts, pages, scaler
from layouts import LAYOUTS, PLACES, SIZES, SMALL_SIGNAL, H, W, floating, main_of, mirror_of, ways
from luna import apps, blank, call, close, foreground, inputs, launch, multiview, power, subscribe, toast, video

HERE = os.path.dirname(os.path.abspath(__file__))
RUN, UNIT = '/tmp/webos-multiview', 'webos-multiview'                 # /tmp: gone with the power, as is everything it describes
STATE, SOCKET, CONFIG = RUN + '/state.json', RUN + '/socket', os.environ.get('WEBOS_MULTIVIEW_CONFIG', os.path.join(HERE, '..', 'config.json'))
LAST = os.path.join(os.path.dirname(os.path.abspath(CONFIG)), 'last.json')      # the only thing written to disk, and only when it changes
DEFAULTS = {'text_size': 150, 'max_rate': 120, 'layout': '50', 'sources': ['hdmi1', 'hdmi2'], 'pages': {}, 'apps': {}, 'identity': {}}
COMMANDS = ('start', 'resume', 'stop', 'swap', 'full', 'sound', 'pip')


class Failed(Exception): """Refused: nothing was changed."""
class Broken(Exception): """It went wrong on the way."""
class Interrupted(Exception): """A newer command came while this one was still waiting for something."""


def read(path, default):
    try: return json.load(open(path))
    except (OSError, ValueError): return default


def write(path, data):
    with open(path + '.new', 'w') as f: json.dump(data, f, indent=1)
    os.replace(path + '.new', path)


def config(): return {**DEFAULTS, **read(CONFIG, {})}
def state(): return read(STATE, None) or {**read(LAST, {}), 'state': 'full'}          # after the power was off only the last split is known


def note(**k):
    s = state(); s.update(k, at=int(time.time())); write(STATE, s); return s


def log(*what): print(time.strftime('%H:%M:%S'), *what, flush=True)
def is_input(s): return s.startswith('hdmi') and s[4:].isdigit()
def input_app(a): return bool(re.fullmatch(r'com\.webos\.app\.hdmi\d', a or ''))
def on_screen(): return multiview().get('mode') == 'sxs'


def apps_of(sources):
    """The app behind every source; web addresses use our two page apps (pages.py) in turn."""
    page = iter(pages.IDS + (None,) * 9)
    return ['com.webos.app.' + s if is_input(s) else next(page) if '://' in s else s for s in sources]


# ---- the inputs' mode lists -------------------------------------------------------------------------------------------------------------

def ours(e): return b'\xfc\0Split ' in e          # the name our lists carry


def announce(wanted, conf):
    """wanted: {hdmi number: (width, height, highest rate)}. Each input's own list is kept for later, and is put back for an input that is no longer
    in the split; a list that is already there is left alone. Returns {hdmi number: its modes}."""
    ports = hdmi.ports(); keep = read(RUN + '/edids.json', {}); modes = {}; new = []
    for n, (w, h, top) in wanted.items():
        if n not in ports: raise Broken('HDMI %d was not found' % n)
        now = hdmi.read(ports[n])
        if not ours(now): keep[str(n)] = now.hex()
        rates = [r for r in (120, 60) if r <= min(top, conf['max_rate'])]
        e, m = edid.build(bytes.fromhex(keep[str(n)]), w, h, rates, 'Split %dx%d' % (w, h), conf['text_size'], version=conf['identity'].get('hdmi%d' % n, edid.VERSION), pace=len(wanted) == 2); modes[n] = [[t['w'], t['h'], round(t['hz'])] for t in m]
        if now[:256] != e: new.append((ports[n], e))
    write(RUN + '/edids.json', keep)
    new += [(ports[int(n)], bytes.fromhex(e)) for n, e in keep.items() if int(n) in ports and int(n) not in wanted and ours(hdmi.read(ports[int(n)]))]
    for port, e in new:
        if not hdmi.write(port, e): raise Broken('the TV did not take the new list of modes')
    for port, _ in new: hdmi.replug(port)
    return modes


# ---- what is asked for -------------------------------------------------------------------------------------------------------------------

def inputs_in(panes): return len(panes) if compose.firmware() else min(2, len(panes))


def parse(args, conf):
    """(sources, picture in picture or None) of a start command; names from config.json become what they stand for."""
    known = {**conf['pages'], **conf['apps'], 'YouTube': conf['apps'].get('YouTube', 'youtube.leanback.v4')}; real = lambda s: known.get(s, s); pip = None
    for a in [a for a in args if a.startswith('pip=')]:
        s, place, size = (re.fullmatch(r'pip=(.*?)(?:,(\w+))?(?:,(\w+))?', a).groups()); size = size or 'm'; place = place or 'br'
        if place not in PLACES or size not in SIZES: raise Failed('a picture in picture is at %s, and %s big' % (' '.join(PLACES), ' '.join(SIZES)))
        pip = {'source': real(s), 'place': place, 'size': size} if s else None
    return [real(a) for a in args if not a.startswith('pip=')], pip


def fill(sources, count, conf, limit=2, live=(), pip=None):
    """As many sources as panes: the given ones, then the ones used last, then inputs with a picture, then YouTube."""
    more = [s for s in state().get('sources', []) + conf['sources'] + list(live) + ['youtube.leanback.v4', 'com.webos.app.browser'] if s not in sources and s != pip]
    out = list(sources)[:count]
    for s in more:
        if len(out) == count: break
        if s not in out and not (is_input(s) and sum(map(is_input, out)) >= limit): out.append(s)
    return out


def plan(layout, sources, pip=None):
    """Everything that can be refused before anything is changed."""
    conf = config()
    if layout not in LAYOUTS: raise Failed('no layout "%s"' % layout)
    if layout == '1' and not pip: raise Failed('one pane is only a layout together with a picture in picture')
    name, panes = LAYOUTS[layout]; names = inputs(); limit = inputs_in(panes)
    sources = fill(sources, len(panes), conf, limit, [k for k, v in names.items() if v['signal']], pip and pip['source']); every = sources + ([pip['source']] if pip else [])
    apps_ = apps_of(every); ins = [i for i, s in enumerate(sources) if is_input(s)]
    if None in apps_: raise Failed('two web pages at most')
    if any('://' in s and not re.match(r'https?://', s) for s in every): raise Failed('a web page starts with http:// or https://')
    if len(sources) < len(panes) or len(set(apps_)) < len(every): raise Failed('every pane needs a source of its own')
    if len(ins) > limit: raise Failed('this TV can show %d HDMI inputs in this layout (more are only known for some versions of its scaler chip)' % limit)
    films = sum(not is_input(s) and '://' not in s for s in every) + bool(pip and is_input(pip['source'])) + (bool(ins) if compose.firmware() else len(ins))
    if films > 2: raise Failed('next to the inputs there can be one more source with a picture that moves: an app, or an input as picture in picture')
    if len(every) - max(0, len(ins) - 1) > 4: raise Failed('that is more than the TV can show at once')
    if power() == 'Screen Off': call('com.webos.service.tvpower/power/turnOnScreen', {}); time.sleep(1)
    if power() != 'Active': raise Failed('the TV is not on')
    titles = {**{v: k for d in (conf['apps'], conf['pages']) for k, v in d.items()}, **{k: v['name'] for k, v in names.items()}}
    if any(not is_input(s) and '://' not in s and s not in titles for s in every): titles = {**apps(), **titles}
    for s in filter(is_input, every):
        if not names.get(s, {}).get('plugged'): raise Failed('nothing is plugged into HDMI %s' % s[4:])
    for _ in range(12):                                                      # right after a split has ended the computers are still changing their mode
        if not ins or any(names[sources[i]]['signal'] for i in ins): break
        time.sleep(0.5); names = inputs()
    else: raise Failed(' and '.join(titles[sources[i]] for i in ins) + (' sends no picture' if len(ins) == 1 else ' send no picture'))
    if any('://' in s for s in every) and pages.install() != 'installed': raise Failed('the page app could not be installed')
    rects = list(panes) + ([floating(pip['place'], pip['size'])] if pip else [])
    return dict(layout=layout, name=name, panes=rects, sources=every, apps=apps_, ins=ins, pip=pip, conf=conf, names={s: titles.get(s, s.partition('://')[2] or s) for s in every}, composed=len(ins) > 1 and bool(compose.firmware()))


# ---- the split -----------------------------------------------------------------------------------------------------------------------------

class Split:
    """Runs as a service of its own for as long as a split does: makes it, takes commands at a socket, follows the computers as they come and go, and
    cleans up when the split is left with the remote. It has to outlive every hiccup of LG's services: without it nobody would clean up."""
    def __init__(self):
        self.p = None; self.main = None; self.ways = {}; self.stale = set(); self.multi = False; self.frame = False; self.queue = []; self.events = {}; self.heard = self.ear = None; self.mixed = self.under = False; self.again = []; self.hidden = self.asleep = self.behind = False
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        if os.path.exists(SOCKET): os.remove(SOCKET)
        self.server.bind(SOCKET); self.server.listen(8); self.reset()

    def reset(self): self.seen = {}; self.problem = {}; self.lost = 0; self.nudged = True; self.began = self.checked = self.alive = self.listened = self.watched = time.time()

    # -- small things
    def receiver(self, i): return self.ports[int(self.p['sources'][i][4:])]
    def signal(self, i): return hdmi.signal(self.receiver(i))
    def too_fast(self, i):
        """4K at more than 60 Hz takes both of the TV's main capture units, and LG then refuses a second window: such a computer gets 4K at 60 Hz."""
        g = self.signal(i); return g and g[0] * g[1] * g[2] > W * H * 64 or (b'Split %dx%d' % (W, H))[:13] in hdmi.read(self.receiver(i))

    def second(self):
        """Whether LG's second window shows an input."""
        n = sum(map(is_input, self.p['sources'])); return n > len(self.p['ins']) or (n > 1 and not self.p['composed'])

    def fits(self, i, g):
        """An input's signal when it is one of those we asked for. After a while anything that is not larger than the pane will do."""
        x, y, w, h = self.p['panes'][i]; asked = self.modes.get(int(self.p['sources'][i][4:]))
        return g if g and (list(g[:3]) in asked if asked and time.time() - self.began < 8 else g[0] <= w and g[1] <= h) else None

    def at(self, i, g):
        """Where its picture goes: in the middle of the pane, if it is smaller."""
        x, y, w, h = self.p['panes'][i]; return x + compose.grid((w - g[0]) // 2, self.ten), y + (h - g[1]) // 2

    def pause(self, seconds):
        """Wait, but not when somebody wants something else."""
        end = time.time() + seconds
        while True:
            for c in select.select([self.server], [], [], max(0, min(0.1, end - time.time())))[0]: self.accept()
            if any(a[0] in ('start', 'stop', 'swap', 'full') for _, a in self.queue): raise Interrupted()
            changes.players.look()
            if time.time() >= end: return

    def until(self, ready, seconds, step=0.15):
        end = time.time() + seconds
        while True:
            r = ready()
            if r or time.time() > end: return r
            self.pause(step)

    def accept(self):
        c, _ = self.server.accept(); c.settimeout(2)
        try: self.queue.append((c, json.loads(c.makefile().readline())))
        except (OSError, ValueError): c.close()

    def say(self, state_, **k):
        """state.json: what the menu and Home Assistant show."""
        p = self.p; g = {i: self.signal(i) if is_input(s) else None for i, s in enumerate(p['sources'])} if p and state_ == 'split' else {}
        info = [{'source': s, 'name': p['names'][s], 'at': list(p['panes'][i]), 'sound': i == self.heard or self.mixed and self.window(i) != self.window(self.heard) and i in (self.ear, len(p['sources']) - 1), 'pip': bool(p['pip']) and i == len(p['sources']) - 1,
                 **({'signal': list(g[i][:3]) if g.get(i) else None, 'up': self.up(i)} if is_input(s) else {'up': True})} for i, s in enumerate(p['sources'])] if p else []
        message = '; '.join('%s %s' % (p['names'][p['sources'][i]], why) for i, why in sorted(self.problem.items())) if p else ''
        note(**{**dict(state=state_, panes=info, message=message), **(dict(layout=p['layout'], name=p['name'], pip=p['pip'], sources=p['sources'][:len(p['sources']) - bool(p['pip'])]) if p else {}), **k})

    def up(self, i):
        if i in self.p['ins'] and self.p['composed'] and not self.behind: return i == self.main or i in self.ways
        return bool(self.signal(i))

    # -- making it
    def start(self, p, without=()):
        """without: inputs that say they send a picture, but none that can be used."""
        t = time.time(); was = self.p; back = state().get('back') if was else foreground() or 'com.webos.app.hdmi1'; order = p['sources']
        base = len(LAYOUTS[p['layout']][1]); left = min(range(base), key=lambda i: p['panes'][i][:2])
        sound = next((i for i, s in enumerate(order) if was and self.heard is not None and s == was['sources'][self.heard]), left)       # what was heard before, or the pane on the left
        self.loosen(); scaler.hush(True); self.ports = hdmi.ports(); self.modes = {}; self.p = p; self.main = None; self.heard = self.ear = None; self.mixed = self.behind = False; self.reset(); self.say('switching', back=back)
        changes.players.under = bool(p['pip']) and is_input(p['pip']['source']) and not p['ins'] and '://' not in order[0]; did = changes.apply(True)
        names = inputs(); awake = [i for i in p['ins'] if names[order[i]]['signal'] and i not in without]; self.ten = compose.fits_ten(x for x, *_ in p['panes'][:base])
        self.main = main_of(p['panes'], awake)
        if p['ins'] and self.main is None: raise Broken('no computer sends a picture any more')
        rate = lambda i: 60 if i == self.main and p['panes'][i][2] * p['panes'][i][3] < 1280 * 720 else 120      # LG calls a smaller one at 120 Hz "no signal"
        want = {int(order[i][4:]): (*p['panes'][i][2:], rate(i)) for i in p['ins'] if p['layout'] != '1' or self.too_fast(i)}
        if p['pip'] and is_input(p['pip']['source']): want[int(p['pip']['source'][4:])] = (*SMALL_SIGNAL, 120)
        self.modes = announce(want, p['conf']); self.began = time.time(); log('lists %.1f s' % (time.time() - t))
        if p['composed']: compose.load(p['panes'][self.main][2:], self.ten, self.second())
        self.windows()
        if p['ins']:
            if p['composed']: self.hide(True)                                                          # until all of it is there: nobody wants to see it come and go
            hidden = lambda: p['composed'] and self.hide(True)
            shown = lambda: hidden() or (lambda g, v: g and self.fits(self.main, g) and v and v['window'] == 'MAIN' and v['signal'] == list(g[:3]))(self.signal(self.main), video().get(p['apps'][self.main]))
            others = [i for i in awake if i != self.main] if p['composed'] else []                    # a computer that wakes up slowly: the others first, see look()
            if not (self.until(shown, 8 if others else 20) and self.until(shown, 1, 0.3)):
                if not others: raise Broken('%s sends no picture that fits' % p['names'][order[self.main]])
                log('%s is slow, the others first' % p['names'][order[self.main]]); return self.start(p, (*without, self.main))
        log('main window %.1f s' % (time.time() - t))
        if p['composed']: self.compose(awake)
        elif self.second() and not self.under: self.detail = scaler.full_quality()                        # made for an input in the main window: with an app there it turns green
        log('chip %.1f s' % (time.time() - t)); self.listen(sound); self.follow(); self.say('split', changes=did, seconds=round(time.time() - t, 1))
        if self.problem: toast('Split screen: ' + state()['message'])
        last = {'layout': p['layout'], 'sources': order[:base], 'pip': p['pip']}
        if read(LAST, None) != last: write(LAST, last)

    def windows(self):
        """LG's side. Inputs only: one of them full screen, for LG that is all there is. Everything else is in windows of LG's Multi View in front of it."""
        p = self.p; first = self.main if self.main is not None else 0; main = p['apps'][first]
        rest = [i for i in range(len(p['apps'])) if i != first and not (p['composed'] and i in p['ins'])]
        if not rest:
            self.unite(self.until)
            if foreground() != main: launch(main)
            self.multi = False; return
        want = [main] + [p['apps'][i] for i in rest]; now = multiview()
        same = now.get('mode') == 'sxs' and sorted(a.get('appId') for a in now.get('apps', [])) == sorted(want) and now['apps'] and min(now['apps'], key=lambda a: a.get('order', 9)).get('appId') == main
        if not same or self.under != changes.players.under or any(a in pages.IDS for a in want):
            if self.unite(self.until): self.pause(0.5)
            if foreground() != main: launch(main)
            if is_input(p['sources'][first]): self.until(lambda: (lambda v: v and v['window'] == 'MAIN' and v['signal'][0])(video().get(main)), 15)
            for a in set(want) & set(pages.IDS): close(a)                                              # it may still show another page
            wanted = [{'appId': a, 'order': n, **({'params': {'target': p['sources'][i]}} if '://' in p['sources'][i] else {})} for n, (a, i) in enumerate(zip(want, [first] + rest))]
            for attempt in range(3):
                r = call('com.webos.service.multiviewcontroller/launchApps', {'apps': wanted, 'mode': 'sxs'}, 15)
                if r.get('returnValue') and self.until(lambda: multiview().get('processing') == 'launch_done', 12): break
                log('  Multi View, try %d: %s' % (attempt + 1, r.get('errorText') or multiview().get('processing')))
                launch(main); self.pause(1.5)
            else: raise Broken('the TV refused the split: %s' % (r.get('errorText') or 'no reason given'))
        self.under = changes.players.under
        self.multi = True; self.place()

    def unite(self, wait):
        """End LG's Multi View. That has to be asked for in the name of its main window: for any other LG does nothing."""
        now = multiview()
        if now.get('mode') != 'sxs': return False
        front = min(now.get('apps') or [{}], key=lambda a: a.get('order', 9)).get('appId') or foreground()
        call('com.webos.service.multiviewcontroller/closeMultiview', {'appId': front}); wait(lambda: not on_screen(), 8); return True

    def place(self):
        """The window manager gets rectangles in its 1920x1080 units, the one in front first. Not so for an input as picture in picture: LG makes the
        first input its main window, and the picture of its second window is in front in any case."""
        p = self.p; first = self.main if self.main is not None else 0; whole = p['composed'] or p['layout'] == '1'
        rest = [i for i in reversed(range(len(p['apps']))) if i != first and not (p['composed'] and i in p['ins'])]
        rects = [(p['apps'][i], p['panes'][i]) for i in rest]; self.asleep = bool(p['pip']) and is_input(p['pip']['source']) and not self.signal(len(p['sources']) - 1)
        if self.asleep: rects[0] = (rects[0][0], (W - 2, H - 2, 2, 2))                                 # no black box while its computer sleeps
        behind = [rects.pop(0)] if p['pip'] and is_input(p['pip']['source']) else []
        rects += [(p['apps'][first], (0, 0, W, H) if whole else p['panes'][first])] + behind
        r = call('com.webos.surfacemanager/setMultiViewLayout', {'mode': 'sxs', 'deviceOrientation': 'landscape', 'apps': [
            {'appId': a, 'order': n, 'x': x // 2, 'y': y // 2, 'width': w // 2, 'height': h // 2, 'controlMode': False} for n, (a, (x, y, w, h)) in enumerate(rects)]})
        if not r.get('returnValue'): raise Broken('the panes could not be placed: %s' % r.get('errorText'))
        self.shape()

    def compose(self, awake):
        """All inputs in one picture: every pane is black or has its picture before any of it is shown."""
        p = self.p; i = self.main; g = self.signal(i); self.own = g[:3]; self.frame = True; t = time.time(); took = lambda what: log('  %s %.1f s' % (what, time.time() - t))
        compose.open_frame(g[:2], self.at(i, g), self.ten, self.second()); took('frame')
        self.until(lambda: all(self.fits(k, self.signal(k)) for k in awake), 4); took('all awake')    # those that are awake should come with it, not later
        full = lambda k: k in p['ins'] and (self.fits(k, self.signal(k)) or ())[:2] == p['panes'][k][2:]
        empty = [p['panes'][k] for k in range(len(LAYOUTS[p['layout']][1])) if not full(k)]
        if empty: self.black(empty); took('black')
        for k in awake:
            if k != i: self.join(k); took(p['names'][p['sources'][k]])
        time.sleep(0.1); compose.show(); time.sleep(0.1); self.hide(False); self.shape(); self.detail = 'full detail and colour'

    def shape(self):
        """Whenever LG touches its main window it gives it the shape from the input's own aspect setting again (4:3, say), and all panes with it."""
        for _ in range(8 if self.frame else 0): compose.window(self.own); time.sleep(0.1)

    def hide(self, on):
        if on or self.hidden: blank(self.p['apps'][self.main], on)
        self.hidden = on

    def join(self, i):
        g = self.fits(i, self.signal(i)); self.problem.pop(i, None)
        if not g: self.problem[i] = 'sends no picture yet' if not self.signal(i) else 'sends %dx%d, which does not fit' % self.signal(i)[:2]; return
        way = ways(self.p['panes'], [k for k in self.p['ins'] if k != self.main]).get(i)
        if way is None: self.problem[i] = 'cannot be shown in this pane'; return
        if way == 3: changes.screenshots(False); time.sleep(0.1)
        try: compose.join(way, self.receiver(i), g, self.at(i, g), self.second()); self.ways[i] = way; self.seen[i] = g[:3]; self.stale.discard(i)
        except OSError as why: compose.leave(way, self.second()); self.problem[i] = 'cannot be shown: %s' % why; log(self.problem[i])

    def part(self, i):
        way = self.ways.pop(i); compose.leave(way, self.second()); way == 3 and changes.screenshots(True); self.stale.add(i); self.clean()

    def clean(self):
        """Black for the panes that still show the last picture of a computer that is gone."""
        if self.black([self.p['panes'][i] for i in self.stale]): self.stale.clear()

    def black(self, places):
        """True when it is done. With a piece of the main input's picture; when way 3 or its capture unit is in use, with the picture of the input that has it."""
        way = 3 if 3 in self.ways.values() else 2 if self.second() and 2 in self.ways.values() else None
        if way is None:
            g = self.signal(self.main); changes.screenshots(False); time.sleep(0.1)
            try: g and compose.black(places, self.receiver(self.main), g)
            finally: changes.screenshots(True)
            return bool(g)
        else:
            k = next(i for i, w in self.ways.items() if w == way); g = self.signal(k)
            if not g or self.seen.get(k) != g[:3] or any(g[0] > w or g[1] > h for _, _, w, h in places): return False
            compose.black(places, self.receiver(k), g, way, self.at(k, g)); return True

    def loosen(self):
        """The chip shows LG's windows as LG made them again."""
        if self.frame: compose.close(set(self.ways.values()))
        if self.p: scaler.full_quality(False)
        if 3 in self.ways.values(): changes.screenshots(True)
        if self.p and self.main is not None: self.hide(False)
        self.ways = {}; self.stale = set(); self.frame = False; self.detail = ''

    # -- sound
    def window(self, i):
        """The app in whose window LG has the sound of pane i. All inputs side by side are one window for it."""
        return self.p['apps'][(self.main or 0) if is_input(self.p['sources'][i]) and self.p['ins'] else i]

    def sounding(self):
        """{app: its number in LG's split}, and the numbers that are heard: several while LG mixes them. LG numbers them as they are drawn, the one in front first."""
        m = multiview(); return {a.get('appId'): int(n) for n, a in m.get('appList', {}).items()}, sorted(o.get('index') for o in m.get('audioOutList', []))

    def listen(self, i):
        """Hear this pane, and no other. Which input the sound of LG's main window comes from is up to us (audio.py)."""
        if self.multi:
            for _ in range(5):
                number, heard = self.sounding(); mine = number.get(self.window(i))
                if mine is None or heard == [mine]: break
                if len(heard) > 1: call('com.webos.service.multiviewcontroller/setMixAudio', {'index': mine, 'audioProperty': 'normal'})
                else: call('com.webos.service.multiviewcontroller/switchAudio')
                self.pause(1)
        self.heard = i; self.mixed = False
        if is_input(self.p['sources'][i]): self.ear = i; audio.listen(self.receiver(i))

    def heed(self):
        """LG's own toolbar (at a window of its split) can move the sound too, or mix: true when it did."""
        if not self.multi or self.heard is None: return False
        number, heard = self.sounding(); mixed = len(heard) > 1; mine = number.get(self.window(self.heard))
        if not heard or mine is None or (self.mixed if mixed else heard == [mine] and not self.mixed): return False
        self.mixed = mixed
        if not mixed:
            there = [i for i in range(len(self.p['sources'])) if number.get(self.window(i)) == heard[0]]
            if not there: return False
            self.heard = self.ear if self.ear in there else there[0]
        return True

    # -- keeping it
    def follow(self):
        """LG tells when it shows something else; for the computers we have to look."""
        for name, uri in (('front', 'com.webos.applicationManager/getForegroundAppInfo'), ('split', 'com.webos.service.multiviewcontroller/getStatus')):
            if name not in self.events or self.events[name].poll() is not None: self.events[name] = subscribe(uri, {})

    def gone(self):
        """The split is not on screen any more."""
        there = lambda: on_screen() if self.multi else foreground() in (self.p['apps'][self.main if self.main is not None else 0], '', None)
        if there(): return False
        time.sleep(1 if self.multi else 0.2); return not there()

    def shut(self):
        """The picture in picture was closed with LG's toolbar, which ends LG's split: the panes behind it stay."""
        p = self.p; pip = p['pip']
        if not pip or p['layout'] == '1' or is_input(pip['source']): return False
        left = [a.get('id') for a in call('com.webos.applicationManager/running').get('running', [])]
        if not left or p['apps'][-1] in left: return False
        log('picture in picture closed'); self.start(plan(p['layout'], p['sources'][:-1])); return True

    def aside(self):
        """The remote has brought something else to the front. False when that is one of the inputs: then the split is over. Behind Home or an app it waits:
        the chip shows LG's windows as LG wants them, but the computers keep their modes, so that none of their screens changes, and it is back in seconds."""
        front = self.until(foreground, 2)                                                             # between two apps there is none for a moment
        if not front or input_app(front) or front in self.p['apps']: return False
        log('behind', front)
        if self.main is not None and self.heard is not None: audio.listen(self.receiver(self.main))
        self.loosen(); self.behind = True; self.problem = {}; self.say('behind', detail='', message=''); return True

    def wait(self):
        """One round behind something else: true when the split is over, because one of the inputs was chosen. The main one alone does not say that: LG
        also shows it when an app was closed. So that brings the split back, and who offers a choice of inputs says "full" (menu, Home)."""
        if not self.nudged and time.time() - self.watched < 5: return False
        self.nudged = False; self.watched = time.time(); front = foreground()
        if not input_app(front): return False
        self.pause(0.3)
        if foreground() != front: self.nudged = True; return False                                    # only on the way to something else
        if self.main is None or front != self.p['apps'][self.main]: return True
        log('in front again'); self.start(self.p); return False

    def look(self):
        """One round: true when the split is over."""
        p = self.p; now = time.time(); changes.players.look()
        if self.behind: return self.wait()
        if self.nudged or now - self.watched > 5:
            self.nudged = False; self.watched = now
            if self.gone(): return not (self.shut() or self.aside())
            if self.heed(): self.say('split')
        if now - self.alive > 50:                                                                     # in a split nothing else keeps LG's screen saver away
            self.alive = now
            if power() == 'Active': call('com.webos.service.nop/resetAllNopTimer')
        if now - self.listened > 3 and self.heard is not None and is_input(p['sources'][self.heard]): self.listened = now; audio.listen(self.receiver(self.heard))
        if p['pip'] and is_input(p['pip']['source']):
            sleeps = not self.signal(len(p['sources']) - 1); steady = sleeps == self.seen.get('pip'); self.seen['pip'] = sleeps
            if steady and sleeps != self.asleep: self.place(); self.say('split')
        if not self.frame and not self.lost: return False
        g = {i: self.fits(i, self.signal(i)) for i in p['ins']}; news = False
        if not g[self.main] or g[self.main][:3] != self.own:                                          # nothing to put the others into
            self.lost += 1
            if self.lost == 4: log('main input lost'); self.loosen()
            if self.lost >= 4 and any(g.values()) and self.lost % 4 == 0: self.restart()
            return False
        self.lost = 0
        for i in p['ins']:
            if i == self.main: continue
            shape = g[i] and g[i][:3]; steady = self.seen.get(('last', i)) == shape; self.seen['last', i] = shape
            if not steady: continue                                                                   # twice the same: not just switching
            if i in self.ways and shape != self.seen.get(i): self.part(i); news = True
            if i not in self.ways and shape and not self.problem.get(i, '').startswith('cannot'):
                if p['panes'][i][2] > 1920: self.restart(); return False                                # only the main window is that wide
                self.join(i); news = True
        if self.stale: self.clean()
        if now - self.checked > 12:
            self.checked = now
            try: bad = compose.intact({w: self.receiver(i) for i, w in self.ways.items()}, self.second())
            except OSError as e: log('not checked: %s' % e); bad = []                                 # it is busy (many screenshots); next time then
            if bad: log('put right:', bad)
            if bad == ['main']: self.restart(); return False
            for i in [i for i, w in self.ways.items() if w in bad]: self.part(i); self.join(i); news = True
        if news: self.say('split')
        return False

    def restart(self):
        """Make it again with what is there now; not in circles, whatever is wrong."""
        self.again = [t for t in self.again if time.time() - t < 120] + [time.time()]
        if len(self.again) > 4: raise Broken('it does not hold: %s' % (state().get('message') or 'the picture of %s keeps changing' % self.p['names'][self.p['sources'][self.main]]))
        log('once more'); self.start(self.p)

    def stop(self, back=None, left=False):
        """left: the remote has already gone somewhere else, only the traces are removed."""
        p, s = self.p, state()
        if p and self.main is not None and self.heard is not None and not self.behind: audio.listen(self.receiver(self.main))
        self.loosen(); self.behind = False; back = back or s.get('back') or 'com.webos.app.hdmi1'
        if self.unite(self.till): time.sleep(0.5); launch(back)
        elif not left and foreground() != back: launch(back)
        for e in self.events.values(): e.kill()
        self.events = {}; self.p = None; announce({}, config()); changes.apply(False); scaler.hush(False); self.say('full', detail='', message='')

    def till(self, ready, seconds):
        end = time.time() + seconds
        while not ready() and time.time() < end: time.sleep(0.2)

    # -- commands
    def do(self, a):
        s = state(); cmd, a = a[0], a[1:]; conf = config()
        if cmd == 'start':
            sources, pip = parse(a[1:], conf); layout = a[0] if a else s.get('layout') or conf['layout']
            return self.start(plan(layout, sources, pip or (s.get('pip') if not a or a == ['1'] else None)))
        if cmd == 'swap':
            old = s.get('sources') or conf['sources']; layout = s.get('layout') or conf['layout']; pip = s.get('pip')
            if layout == '1' and pip: return self.start(plan(layout, [pip['source']], {**pip, 'source': old[0]}))          # the big and the small one
            return self.start(plan(layout, old[1:] + old[:1], pip))
        if cmd == 'stop': return self.stop()
        if not self.p: raise Failed('there is no split')
        if cmd == 'resume': return self.start(self.p) if self.behind or self.gone() else None
        if self.behind and cmd != 'full': raise Failed('the split is behind something else')
        if cmd in ('sound', 'full'):
            n = len(self.p['sources']); i = n - 1 if a[:1] == ['pip'] and self.p['pip'] else int(a[0]) - 1 if a and a[0].isdigit() else -1
            if not 0 <= i < n: raise Failed('which pane?')
            if cmd == 'full': return self.stop(self.p['apps'][i])
            self.listen(i); return self.say('split')
        pip = self.p['pip']
        if not pip: raise Failed('there is no picture in picture')
        for x in a: pip['place' if x in PLACES else 'size' if x in SIZES else 'nothing'] = x
        self.p['panes'][-1] = floating(pip['place'], pip['size']); self.place(); self.say('split')

    def command(self, client, a):
        try:
            try: self.do(a); out = {'ok': True, **state()}
            except Interrupted: out = {'ok': False, 'message': 'something else was asked for'}
            except Failed as e: toast('Split screen: %s' % e); out = {'ok': False, 'message': str(e)}            # what is on screen stays
            except Broken as e: self.give_up(e); out = {'ok': False, 'message': str(e)}
            except Exception as e:
                log(traceback.format_exc()); why = str(e) if isinstance(e, OSError) else 'something unexpected went wrong, see %s/log' % RUN; self.give_up(why); out = {'ok': False, 'message': why}
            client.sendall(json.dumps(out).encode())
        except OSError: pass                                                                         # nobody waits for the answer any more
        finally: client.close()

    def give_up(self, why):
        log('given up:', why); toast('Split screen: %s' % why)
        try: self.stop()
        except Interrupted: pass
        note(state='failed', message=str(why))

    def run(self):
        idle = time.time()
        while True:
            try:
                if not self.queue:
                    wait = [self.server] + [e.stdout for e in self.events.values()] if self.p else [self.server]
                    for r in select.select(wait, [], [], (0.3 if self.frame or self.lost else 0.8) if self.p else 1)[0]:
                        if r is self.server: self.accept()
                        elif not os.read(r.fileno(), 65536): self.follow(); time.sleep(0.5)          # LG's service has ended it
                        else: self.nudged = True
                if self.queue: self.command(*self.queue.pop(0)); idle = time.time()
                elif self.p:
                    if self.look(): log('left with the remote'); self.stop(left=True); idle = time.time()
                elif time.time() - idle > 20: return
            except Interrupted: pass
            except (Failed, Broken) as e: self.give_up(e)
            except Exception: log(traceback.format_exc()); time.sleep(2)


def serve():
    """The service. If the last one died in the middle of a split, its traces are removed first."""
    sys.stdout = sys.stderr = open(RUN + '/log', 'a', 1); log('---- started'); s = Split()
    if state().get('state') in ('split', 'switching', 'behind'): compose.close(lost=True); changes.screenshots(True); [blank(a, False) for a in video()]; scaler.full_quality(False); scaler.hush(False); announce({}, config()); changes.apply(False); note(state='full', panes=[], message='')
    try: s.run()
    finally: os.path.exists(SOCKET) and os.remove(SOCKET); log('---- ended')


def ask(a, wait=90):
    """Hand a command to the service, which is started when there is none."""
    for attempt in range(60):
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.settimeout(wait)
        try: c.connect(SOCKET); break
        except OSError:
            c.close()
            if attempt == 0: subprocess.run(['systemctl', 'reset-failed', UNIT + '.service'], capture_output=True, stdin=subprocess.DEVNULL)
            if attempt % 20 == 0: subprocess.run(['systemd-run', '--unit=' + UNIT, '--collect', sys.executable, '-B', os.path.abspath(__file__), 'serve'], capture_output=True, stdin=subprocess.DEVNULL)
            time.sleep(0.1)
    else: return {'ok': False, 'message': 'the split service does not start, see %s/log' % RUN}
    try: c.sendall((json.dumps(a) + '\n').encode()); return json.loads(c.makefile().read() or '{}')
    except (OSError, ValueError) as e: return {'ok': False, 'message': 'no answer: %s' % e}


def layouts_():
    rate = lambda w, h: 120 if config()['max_rate'] >= 120 and edid.timing(w, h, 120) else 60
    return {k: {'name': n, 'mirror': mirror_of(k), 'inputs': inputs_in(panes), 'panes': [[*p, rate(*p[2:])] for p in panes]} for k, (n, panes) in LAYOUTS.items()}


def main(a):
    cmd = a[0] if a else 'status'; os.makedirs(RUN, 0o755, exist_ok=True); s = os.lstat(RUN)
    if s.st_uid != os.getuid() or not stat.S_ISDIR(s.st_mode): print('%s belongs to another program' % RUN); return 1
    if cmd == 'serve': return serve()
    if cmd == 'ssh':                                                         # the only thing a key added with "install.sh allow" can run
        a = shlex.split(os.environ.get('SSH_ORIGINAL_COMMAND', '')) or ['status']
        return main(a) if a[0] in COMMANDS + ('status', 'layouts') else print('not allowed') or 1
    if cmd == 'layouts': return print(json.dumps(layouts_()))
    if cmd == 'menu':                                                        # what the page in the quick menu needs, see quick-menu/split.js
        c = config(); return print('window.MENU_SPLIT = %s;' % json.dumps({'run': os.path.abspath(__file__), 'state': STATE, 'last': LAST, 'layouts': layouts_(), 'order': list(LAYOUTS), 'sources': c['sources'],
            'many': bool(compose.firmware()), 'pip': {'places': list(PLACES), 'sizes': {k: [w, h] for k, (w, h) in SIZES.items()}}, 'pages': c['pages'], 'apps': {**c['apps'], **{v: k for k, v in apps().items() if k not in c['apps'].values()}}}, ensure_ascii=False))
    if cmd == 'status': return print(json.dumps({**state(), 'on_screen': state().get('state') in ('split', 'switching'), 'inputs': inputs()}))
    if cmd not in COMMANDS: return print(__doc__)
    r = ask(a); print(json.dumps(r)); return 0 if r.get('ok') else 1


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
