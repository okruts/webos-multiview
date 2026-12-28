"""Home Assistant app for webos-multiview: a device "TV Split Screen" over MQTT discovery. It only passes commands to the TV and shows its answer.

Entities: select Layout ("Off" ends the split), button Swap, sensor Status (attributes: message, layout, sources, panes).
Topic webos-multiview/cmd also takes a whole command, e.g. "start 56 hdmi2 hdmi1", "start 2x2 pip=YouTube,br,s", "sound 2", "pip tl l", "full 1", "swap", "resume", "stop"."""
import json, logging, os, queue, re, shlex, signal, subprocess, sys, time, urllib.request
from pathlib import Path

DATA = Path(os.environ.get('WEBOS_MULTIVIEW_DATA', '/data')); KEY = DATA / 'id_ed25519'; BASE = 'webos-multiview'
STATES = {'full': 'Full screen', 'switching': 'Switching', 'split': 'Split', 'behind': 'Behind an app', 'failed': 'Failed', 'off': 'TV off'}
log = logging.getLogger('webos-multiview')


def tv(address, *command, timeout=90):
    """Run split.py on the TV. {'state': 'off'} when it does not answer. The key only allows split.py, see "install.sh allow"."""
    r = subprocess.run(['ssh', '-F', 'none', '-i', str(KEY), '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '-o', 'LogLevel=ERROR',
                        '-o', 'StrictHostKeyChecking=accept-new', '-o', f'UserKnownHostsFile={DATA}/known_hosts', 'root@' + address, shlex.join(command)],
                       capture_output=True, text=True, errors='replace', timeout=timeout, stdin=subprocess.DEVNULL)
    try: return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        if 'Permission denied' in r.stderr: return {'state': 'failed', 'message': "the TV does not know this app's key yet, see the log"}
        return {'state': 'off', 'message': ''}


def command_for(payload, layouts):
    """What a payload asks for, or None: a layout's name, Off, or a command."""
    if payload == 'Off': return ['stop']
    for k, v in layouts.items():
        if payload == v['name']: return ['start', k]
    if re.fullmatch(r'stop|resume|swap|(sound|full) (\d|pip)|pip( (tl|tr|bl|br|c|s|m|l)){1,2}|start( [\w+]{1,5}( [\w.:/%?=&~,+-]{1,200}){0,5})?', payload): return payload.split()


def discovery(layouts):
    names = ['Off'] + [v['name'] for v in layouts.values()]; at = lambda k, **x: {'unique_id': f'webos_multiview_{k}', 'default_entity_id': x.pop('id'), **x}
    return {'device': {'identifiers': ['webos_multiview'], 'name': 'TV Split Screen', 'manufacturer': 'webos-multiview'}, 'origin': {'name': 'webos-multiview'},
            'availability_topic': f'{BASE}/availability', 'components': {
                'layout': at('layout', id='select.tv_split_layout', p='select', name='Layout', icon='mdi:view-split-vertical', options=names, command_topic=f'{BASE}/cmd', state_topic=f'{BASE}/layout'),
                'swap': at('swap', id='button.tv_split_swap', p='button', name='Swap', icon='mdi:swap-horizontal', command_topic=f'{BASE}/cmd', payload_press='swap'),
                'status': at('status', id='sensor.tv_split_state', p='sensor', name='Status', icon='mdi:monitor-multiple', device_class='enum', options=list(STATES.values()),
                             state_topic=f'{BASE}/state', json_attributes_topic=f'{BASE}/attributes')}}


class Service:
    def __init__(self, client, address):
        self.c, self.address, self.jobs, self.layouts, self.last, self.busy = client, address, queue.Queue(), {}, None, False

    def publish(self, s):
        name = STATES.get(s.get('state'), 'Failed'); on = s.get('state') in ('split', 'switching')
        if s.get('state') == 'split' and s.get('on_screen') is False: name, on = STATES['full'], False      # left with the remote just now
        attributes = {k: s.get(k) for k in ('message', 'layout', 'sources', 'pip', 'panes')}
        layout = self.layouts.get(s.get('layout'), {}).get('name', 'Off') if on else 'Off'
        if (name, layout, attributes) != self.last: log.info('%s %s %s', name, layout, s.get('message') or '')
        self.last = (name, layout, attributes)
        for topic, v in (('state', name), ('layout', layout), ('attributes', json.dumps(attributes))): self.c.publish(f'{BASE}/{topic}', v, retain=True)

    def announce(self):
        self.c.publish('homeassistant/device/webos_multiview/config', json.dumps(discovery(self.layouts)), retain=True)
        self.c.publish(f'{BASE}/availability', 'online', retain=True)

    def on_message(self, _c, _u, m):
        p = m.payload.decode(errors='replace')
        if m.topic == 'homeassistant/status': return self.announce() if p == 'online' else None
        cmd = command_for(p, self.layouts)
        if cmd and not m.retain and not self.busy: self.jobs.put(cmd)

    def step(self, wait):
        """One command, or, when none comes in time, a look at the TV."""
        try: cmd = self.jobs.get(timeout=wait)
        except queue.Empty: cmd = None
        self.busy = bool(cmd)
        try:
            if cmd: self.publish({'state': 'switching', 'layout': cmd[1] if cmd[1:] else None}); r = tv(self.address, *cmd); r.get('ok') is False and self.publish({'state': 'failed', **r}); time.sleep(2 if r.get('ok') is False else 0)
            if not self.layouts:
                found = tv(self.address, 'layouts')
                if 'state' not in found: self.layouts = found; self.announce()
            self.publish(tv(self.address, 'status'))
        except subprocess.TimeoutExpired: self.publish({'state': 'failed', 'message': 'the TV took too long'})
        finally: self.busy = False


def main():
    import paho.mqtt.client as mqtt
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', datefmt='%d.%m %H:%M:%S'); signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    address = json.loads((DATA / 'options.json').read_text())['tv']
    if not KEY.exists(): subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'home-assistant-tv-split', '-f', str(KEY)], check=True)
    log.info('key of this app, to be allowed on the TV once: %s', Path(f'{KEY}.pub').read_text().strip())
    q = urllib.request.Request('http://supervisor/services/mqtt', headers={'Authorization': 'Bearer ' + os.environ['SUPERVISOR_TOKEN']})
    with urllib.request.urlopen(q, timeout=15) as r: b = json.load(r)['data']
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='webos-multiview'); s = Service(c, address)
    c.username_pw_set(b['username'], b['password']); c.will_set(f'{BASE}/availability', 'offline', retain=True); c.on_message = s.on_message
    c.on_connect = lambda c, *_: (c.subscribe([(f'{BASE}/cmd', 1), ('homeassistant/status', 0)]), s.announce())
    c.connect_async(b['host'], int(b['port']), 60); c.loop_start(); s.step(1)
    while True: s.step(20 if s.last and s.last[0] in ('Split', 'Switching') else 60)


if __name__ == '__main__': main()
