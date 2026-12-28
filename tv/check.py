"""What this TV can do. Reads only."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio, changes, compose, hdmi, scaler
from luna import call, inputs, multiview
from memory import Program

info = call('com.webos.service.config/getConfigs', {'configNames': ['tv.model.modelname', 'tv.hw.SoCChipType']}).get('configs', {})
fw = call('com.webos.service.update/getCurrentSWInformation'); need = []
print('TV: %s, chip %s, firmware %s.%s' % (info.get('tv.model.modelname'), info.get('tv.hw.SoCChipType'), fw.get('major_ver'), fw.get('minor_ver')))


def line(name, f, must=False):
    try: r = f()
    except Exception as e: r, ok = str(e), False
    else: ok = bool(r)
    if must and not ok: need.append(name)
    print(' %s %s%s' % ('+' if ok else '-', name, '' if r is True else ': %s' % (r or 'no')))


def known(program, lib=None, *names):
    p = Program(program, lib); [p.function(n) for n in names]; return True


def second():
    if scaler.firmware(): return True
    raise LookupError('chip firmware not known yet: it stays at 1080 lines and 60 Hz')


line('Multi View', lambda: 'mode' in multiview(), True)
line('inputs in use', lambda: ', '.join(k for k, v in inputs().items() if v['plugged']))          # not their names: this gets posted
line('own mode lists for the computers', lambda: 'receivers %s' % hdmi.ports() if hdmi.device() else False, True)
line('more than 60 Hz, three and four panes', lambda: known('multiviewcontroller', None, 'luna_info_getIs4KHFRSignal', 'luna_info_getSupportMultiScreen'))
line('a wide pane at 120 Hz', lambda: known('extinput-integration', 'libelement-video-hdmi.so', 'ruleHfrModeDetect11lg_rule_hfr'))
line('every line and frame in the main window', lambda: known('videooutputd', None, 'VideoScalerService13setWindowMode'))
line('and in the second window', second)
line('our mode lists stay while a split is on', lambda: known('eim', None, 'interface_eim_updateEdidESt3set'))
line('up to four HDMI inputs, and a video in front of them', lambda: bool(compose.firmware()))
line('sound from any input', lambda: os.path.exists(audio.STATUS % 0) and os.access('/usr/bin/amixer', os.X_OK))
if need: print('Not possible on this TV: ' + ', '.join(need)); sys.exit(1)
