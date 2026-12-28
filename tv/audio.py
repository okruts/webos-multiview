"""Which HDMI input is heard. The TV has one decoder for its inputs, and it can listen to any of them, on screen or not: an ordinary mixer control."""
import glob, re, subprocess

STATUS = '/proc/lgtv-driver/audio/adec.p%s'


def decoder():
    """(number of the decoder that listens to an HDMI input, index of that input's receiver), or None."""
    for path in glob.glob(STATUS % '*'):
        m = re.search(r'Connect=HDMI_PORT(\d)', open(path).read())
        if m: return int(path[-1]), int(m[1])
    return None


def listen(receiver):
    """True when the sound comes from this receiver now."""
    now = decoder()
    if not now: return False
    n = now[0]
    if now[1] != receiver:
        for name, value in (('Stop', 0), ('Disconnect', 0), ('Connect', 5 + receiver), ('Codec', 1), ('Start', 1)):                  # 5: HDMI_PORT0
            subprocess.run(['amixer', '-q', '-c', '0', 'cset', "iface=MIXER,name='Adec %s'" % name, '%d,%d' % (n, value)], capture_output=True, stdin=subprocess.DEVNULL)
    return decoder() == (n, receiver)
