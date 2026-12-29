"""Small changes to LG's running services, in memory only: a restart of the service or of the TV undoes them.
Every place is found by the name of the function it is in, never by a fixed address, and is checked before it is written."""
import functools, os, struct

RETURN_0, RETURN_1, RETURN = b'\x00\x20\x70\x47', b'\x01\x20\x70\x47', b'\x70\x47'        # Thumb: movs r0, #n; bx lr


def pid_of(name):
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                if os.path.basename(os.readlink('/proc/%s/exe' % p).split(' (')[0]) == name: return int(p)
            except OSError: pass
    raise OSError(name + ' is not running')


@functools.lru_cache(8)
def symbols(path):
    """{function name: (address, size)} from a 32-bit ELF file's dynamic symbol table."""
    d = open(path, 'rb').read(); out = {}
    if d[:5] != b'\x7fELF\x01': raise ValueError('not a 32-bit program: ' + path)
    off, size, num = struct.unpack_from('<I', d, 32)[0], *struct.unpack_from('<HH', d, 46)
    sec = [struct.unpack_from('<10I', d, off + i * size) for i in range(num)]
    for s in sec:
        if s[1] != 11: continue                                                              # SHT_DYNSYM
        text = sec[s[6]][4]
        for i in range(s[4], s[4] + s[5], 16):
            name, value, length, info = struct.unpack_from('<IIIB', d, i)
            if info & 15 == 2 and value: out[d[text + name:d.index(b'\0', text + name)].decode()] = (value & ~1, length)
    return out


class Program:
    """A running program, or a library loaded in it."""
    def __init__(self, name, lib=None, pid=None):
        self.pid = pid or pid_of(name); self.base = None
        for line in open('/proc/%d/maps' % self.pid):
            f = line.split()
            if len(f) > 5 and os.path.basename(f[5]).startswith(lib or name) and f[2] == '00000000':
                self.base, self.path = int(f[0].split('-')[0], 16), f[5]; break
        if self.base is None: raise OSError('%s is not loaded in %s' % (lib, name))
        self.names = symbols(self.path)

    def function(self, name):
        """(address, size) of the function whose exported name contains `name`; exactly one may match."""
        hit = [v for k, v in self.names.items() if k == name] or [v for k, v in self.names.items() if name in k]
        if len(set(hit)) != 1: raise LookupError('%s: %d functions called %s' % (os.path.basename(self.path), len(set(hit)), name))
        return self.base + hit[0][0], hit[0][1]

    def file_bytes(self, name, n):
        """The function's first bytes as they are in LG's file, to undo a change."""
        at = self.function(name)[0] - self.base; d = open(self.path, 'rb').read()
        off, size, num = struct.unpack_from('<I', d, 28)[0], *struct.unpack_from('<HH', d, 42)
        for i in range(num):
            typ, o, va, _, fs = struct.unpack_from('<5I', d, off + i * size)
            if typ == 1 and va <= at < va + fs: return d[at - va + o:at - va + o + n]

    def write(self, at, data):
        with open('/proc/%d/mem' % self.pid, 'r+b', buffering=0) as m:
            m.seek(at); old = m.read(len(data))
            if old == data: return 'already'
            m.seek(at); m.write(data); m.seek(at)
            return 'done' if m.read(len(data)) == data else 'failed'

    def answer(self, name, code):
        """Make a function answer at once with RETURN_0 / RETURN_1 / RETURN; code=None brings LG's own back."""
        return self.write(self.function(name)[0], code or self.file_bytes(name, 4))

    def swap(self, name, old, new):
        """Inside one function: replace `old` (found exactly once) by `new`."""
        at, size = self.function(name)
        with open('/proc/%d/mem' % self.pid, 'rb', buffering=0) as m: m.seek(at); mem = m.read(size)
        if mem.count(new) == 1 and not mem.count(old): return 'already'
        if mem.count(old) != 1: raise LookupError('%s: the expected code is there %d times' % (name, mem.count(old)))
        return self.write(at + mem.index(old), new)
