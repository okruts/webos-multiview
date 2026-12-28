"""Calls to the TV's own services."""
import json, re, subprocess, threading


def call(uri, payload=None, wait=8):
    """One request, one answer (a dict; returnValue False when there was none). luna-send says nothing when its input is closed, so it gets a pipe."""
    p = subprocess.Popen(['luna-send', '-n', '1', '-w', str(wait * 1000), 'luna://' + uri, json.dumps(payload or {})],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    t = threading.Timer(wait + 2, p.kill); t.start()
    out = p.stdout.read().decode(errors='replace'); t.cancel(); p.wait(); i = out.find('{')
    try: return json.JSONDecoder().raw_decode(out[i:])[0] if i >= 0 else {'returnValue': False, 'errorText': out[:200]}
    except ValueError: return {'returnValue': False, 'errorText': out[:200]}


def subscribe(uri, payload):
    """A process whose output lines are the answers, for as long as it runs."""
    return subprocess.Popen(['luna-send', '-i', 'luna://' + uri, json.dumps({**payload, 'subscribe': True})],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def multiview(): return call('com.webos.service.multiviewcontroller/getStatus').get('status', {})
def power(): return call('com.webos.service.tvpower/power/getPowerState').get('state')
def launch(app, params=None): return call('com.webos.applicationManager/launch', {'id': app, 'params': params or {}})
def close(app): return call('com.webos.applicationManager/closeByAppId', {'id': app})


def apps():
    """{app id: title} of what the owner can start and that makes sense in a pane."""
    never = ('com.webos.app.discovery', 'com.webos.app.multiviewsettings', 'com.webos.app.homeconnect', 'com.webos.app.storagemanager', 'org.webosbrew.hbchannel', 'com.webos.app.lglink-full')
    return {a['id']: a.get('title') or a['id'] for a in call('com.webos.applicationManager/listLaunchPoints').get('launchPoints', [])
            if a.get('id') and a['id'] not in never and not re.match(r'com\.webos\.app\.(hdmi|externalinput|livetv)|org\.webosmultiview\.', a['id'])}


def foreground(): return call('com.webos.applicationManager/getForegroundAppInfo').get('appId')


def toast(text):
    call('com.webos.notification/createToast', {'sourceId': 'com.webos.service.settings', 'message': text})


def inputs():
    """{'hdmi1': {'name': the owner's name for it, 'plugged': bool, 'signal': bool}}"""
    out = {}
    for d in call('com.webos.service.eim/getAllInputStatus').get('devices', []):
        if d.get('id', '').startswith('HDMI_'):
            out['hdmi' + d['id'][5:]] = {'name': d.get('label') or d['id'], 'plugged': d.get('hdmiPlugIn'), 'signal': d.get('hdmiSignalExist')}
    return out


def video():
    """{app id: what its video window shows now}, the two scaler windows."""
    out = {}
    for v in call('com.webos.service.videooutput/getStatus').get('video', []):
        if v.get('connected'):
            o = v.get('displayOutput') or {}
            out[v['appId']] = {'window': v['sink'], 'context': v.get('context'), 'blank': bool(v.get('muted')), 'signal': [v['width'], v['height'], v['frameRate']],
                               'at': [o.get(k) for k in ('x', 'y', 'width', 'height')], 'colour': (v.get('videoInfo') or {}).get('pixelEncoding')}
    return out


def blank(app, on):
    """Black instead of an app's video, or its video again."""
    v = video().get(app)
    if v and v['blank'] != on: call('com.webos.service.videooutput/blankVideo', {'context': v['context'], 'sink': v['window'], 'blank': on})
