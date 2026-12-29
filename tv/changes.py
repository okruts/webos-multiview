"""What has to be different in LG's services for a split, and how to put it back. Memory only (see memory.py)."""
import os, signal, struct, time
from memory import pid_of, Program, RETURN_0, RETURN_1

h = bytes.fromhex


def answers(name, code):
    return lambda on: Program('multiviewcontroller').answer(name, code if on else None)


def one_path(on):
    """The HDMI element reserves the second scaler for signals above 4K at 64 Hz, which rules out a second window: raise that limit."""
    lg, ours = h('c0f2e973'), h('c7f6ff73')                                  # movt r3, #0x7e9 / #0x7fff
    return Program('extinput-integration', 'libelement-video-hdmi.so').swap('ruleHfrModeDetect11lg_rule_hfr', lg if on else ours, ours if on else lg)


def beq(at, to):
    o = (to - (at + 4)) >> 1; bit = lambda n: o >> n & 1
    return struct.pack('<HH', 0xf000 | (o < 0) << 10 | (o >> 11 & 63), 0x8000 | bit(17) << 13 | bit(18) << 11 | (o & 0x7ff))


def full_quality(on):
    """LG's split asks the scaler for mode 2 or 3 ("pbp"): half the lines, half the frames. Mode 1 ("pip") keeps everything."""
    name = 'VideoScalerService13setWindowMode'; p = Program('videooutputd'); at, size = p.function(name); lg = p.file_bytes(name, size)
    tail, pbp = h('0222cde90e32'), h('04bf0223cde90e33')
    if lg.count(h('0323') + tail) != 1 or lg.count(pbp) != 1: raise LookupError('setWindowMode: unknown code')
    pc = lg.index(h('0323') + tail); x = lg.index(pbp)
    a = p.write(at + pc, h('0123') if on else h('0323'))                      # "pc_pbp": mode 1 instead of 3 ...
    b = p.write(at + x, beq(at + x, at + pc) + h('aff30080') if on else pbp)  # ... and "pbp" goes the same way
    return a if a != 'already' else b


def own_lists(on):
    """A split with live inputs switches their "game optimisation" and FreeSync off, and for every such setting LG's input service writes the
    input's own list of modes over ours: keep it from writing until the split is over."""
    return Program('eim').answer('interface_eim_updateEdidESt3set', RETURN_0 if on else None)


class Players:
    """LG's player library knows 17 apps by name (HDMI, YouTube, the browser, Twitch, ...) and gives only those a window in a split. For any other app the
    place is -1: its video plays on without a window, and one sees through its page. With this it gets the next place after the ones LG knows. Every video
    has a process of its own, so while a split is on the new ones are looked after too.
    The second window is always in front of the main one, and an input always gets the main one. So for an input in front of an app (`under`) the inputs'
    service says "second", and every other player "first"."""
    LIB, WHERE = 'libav-connector.so', 'MultiviewConnector14getAppPriorityERKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEERKSt3map'
    LG, OURS = h('4ff0ff363046'), h('06f101063046')                          # mov.w r6, #-1 / add.w r6, r6, #1; and: mov r0, r6
    AGE = 15                                                                 # seconds in which a new process may still load the library

    INPUTS = 'extinput-integration'

    def __init__(self): self.known = {}; self.on = self.under = False

    def one(self, pid, on):
        """What was done, or None when it does not have the library (yet)."""
        with open('/proc/%s/maps' % pid) as f:
            if self.LIB not in f.read(): return None
        p = Program(self.LIB, self.LIB, int(pid)); under = on and self.under
        if under: return p.answer(self.WHERE, RETURN_1 if os.path.basename(os.readlink('/proc/%s/exe' % pid)) == self.INPUTS else RETURN_0)
        a = p.answer(self.WHERE, None); b = p.swap(self.WHERE, self.LG if on else self.OURS, self.OURS if on else self.LG)
        return a if b == 'already' else b

    def all(self, on):
        self.known = {}; self.on = on; out = set()
        for pid in filter(str.isdigit, os.listdir('/proc')):
            try: did = self.one(pid, on)
            except OSError: did = 'gone'
            out.add(did)
            if on: self.known[pid] = 0 if did else time.time()
        return 'done' if 'done' in out else 'already' if 'already' in out else 'not possible: no player found'

    def look(self):
        """For the new processes only: takes 2 ms."""
        if not self.on: return
        now = time.time(); there = set(filter(str.isdigit, os.listdir('/proc')))
        for pid in set(self.known) - there: del self.known[pid]
        for pid in there:
            since = self.known.setdefault(pid, now)
            if not since or now - since > self.AGE: continue
            try: did = self.one(pid, True)
            except (OSError, LookupError, ValueError): did = 'gone'
            if did: self.known[pid] = 0


players = Players()


def screenshots(on):
    """LG's window manager takes a small picture of the running app every now and then, and every two seconds while that fails. It needs the same way
    through the chip as a fourth input (compose.py, way 3). So the service that takes them sleeps meanwhile; what it was asked for waits."""
    try: os.kill(pid_of('captureservice'), signal.SIGCONT if on else signal.SIGSTOP); return True
    except OSError: return False


CHANGES = {
    'own mode lists': own_lists,
    'more than 60 Hz': answers('luna_info_getIs4KHFRSignal', RETURN_0),
    'no messages of its own': answers('luna_call_notification_createToast', RETURN_0),       # "Multi View has ended", "Activating Multi View while..."
    'three and four panes': answers('luna_info_getSupportMultiScreen', RETURN_1),
    'one scaler path': one_path,
    'full quality': full_quality,
    'video of any app': players.all}


def apply(on=True):
    """{change: 'done' | 'already' | why not}. A change that does not fit this firmware is left out; the split then works with less."""
    out = {}
    for name, f in CHANGES.items():
        try: out[name] = f(on)
        except (OSError, LookupError, ValueError) as e: out[name] = 'not possible: %s' % e
    return out
