"""What has to be different in LG's services for a split, and how to put it back. Memory only (see memory.py)."""
import os, signal, struct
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
    'full quality': full_quality}


def apply(on=True):
    """{change: 'done' | 'already' | why not}. A change that does not fit this firmware is left out; the split then works with less."""
    out = {}
    for name, f in CHANGES.items():
        try: out[name] = f(on)
        except (OSError, LookupError, ValueError) as e: out[name] = 'not possible: %s' % e
    return out
