"""The TV's HDMI receiver: read and write an input's EDID and tell the computer to read it again. Uses only LG's drivers:
/proc/lg/hdmi20/portN/edid_file_rw (text, 512 bytes) and the V4L2 control for hot plug detect."""
import ctypes, fcntl, glob, os, re, struct, time
from edid import port_of

PROC = '/proc/lg/hdmi20/port%d/edid_file_rw'
CID_HPD, CLASS = 0x985909, 0x980000          # V4L2_CID_EXT_HDMI_HPD {u32 port (1 = first), u32 state: 0 off, 1 on, 2 off and on again}


def read(index):
    return bytes(int(x, 16) for x in open(PROC % index).read().split())


def ports():
    """{HDMI number: index of the receiver}: LG's boards number them differently, the CEC address in the EDID tells."""
    out = {}
    for f in glob.glob('/proc/lg/hdmi20/port[0-9]'):
        i = int(f[-1])
        try: n = port_of(read(i))
        except (OSError, ValueError, IndexError): n = None
        if n: out[n] = i
    return out


def write(index, edid):
    data = edid.ljust(512, b'\0')
    with open(PROC % index, 'w') as f:       # the driver wants everything in one write
        f.write('\n'.join(' '.join('0x%02x' % b for b in data[i:i + 16]) for i in range(0, 512, 16)) + '\n')
    return read(index)[:len(edid)] == edid


def signal(index):
    """What the receiver gets right now, also when the input is not on screen: (width, height, Hz, clock in kHz), or None."""
    t = open('/proc/lg/hdmi20/port%d/status' % index).read()
    m, lock, clock = re.search(r'\[15\] Sig:\[(\d+)\]\(\d+\)x\[(\d+)\]\(\d+\)@\[(\d+)\]', t), re.search(r'PHY Lock\[(\d)', t), re.search(r'Pixel Clk\[(\d+)\]', t)
    if not (m and lock and clock) or lock[1] == '0' or m[1] == '0': return None
    return int(m[1]), int(m[2]) & ~1, int(m[3]), int(clock[1])                  # the driver often counts one line too many


def device():
    for d in glob.glob('/sys/class/video4linux/video*'):
        if 'hdmi20_v4l2' in os.path.realpath(d): return '/dev/' + os.path.basename(d)
    raise OSError('no HDMI control device')


def replug(index):
    """For the computer this is the cable being pulled and plugged in again: it reads the EDID anew."""
    val = ctypes.create_string_buffer(struct.pack('II', index + 1, 2), 8)
    ptr = ctypes.addressof(val)
    if ctypes.sizeof(ctypes.c_void_p) == 4:
        ctl = struct.pack('=IIIII', CID_HPD, 8, 0, ptr, 0); size = 24
    else:
        ctl = struct.pack('=IIIQ', CID_HPD, 8, 0, ptr); size = 32
    cbuf = ctypes.create_string_buffer(ctl, len(ctl)); cp = ctypes.addressof(cbuf)
    arg = bytearray(struct.pack('=IIIiII', CLASS, 1, 0, 0, 0, cp) if size == 24 else struct.pack('=IIIiIIQ', CLASS, 1, 0, 0, 0, 0, cp))
    fd = os.open(device(), os.O_RDWR | os.O_NONBLOCK)
    try: fcntl.ioctl(fd, 0xC0000000 | size << 16 | ord('V') << 8 | 72, arg)     # VIDIOC_S_EXT_CTRLS
    finally: os.close(fd)

