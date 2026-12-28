"""Two tiny apps that show a web address filling their pane, without the browser's address bar. Made and installed on the TV itself."""
import io, json, os, tarfile, time
from luna import call

IDS = ('org.webosmultiview.page1', 'org.webosmultiview.page2')
HTML = '''<!DOCTYPE html><meta charset="utf-8"><title>Page</title><body style="margin:0;background:#101014"><script>
function go() { var p = {}; try { p = JSON.parse((window.webOSSystem || window.PalmSystem).launchParams || '{}'); } catch (e) {} if (p.target) location.replace(p.target); }
document.addEventListener('webOSLaunch', go); go();
</script>'''


def package(app):
    """An .ipk: an "ar" archive with three members."""
    def tar(files):
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode='w:gz') as t:
            for name, data in files.items():
                i = tarfile.TarInfo(name); i.size = len(data); i.mode = 0o644; t.addfile(i, io.BytesIO(data))
        return b.getvalue()
    info = {'id': app, 'version': '1.0.0', 'vendor': 'webos-multiview', 'type': 'web', 'main': 'index.html', 'title': 'Page ' + app[-1], 'icon': 'icon.png',
            'visible': False, 'noSplashOnLaunch': True, 'spinnerOnLaunch': False, 'disableBackHistoryAPI': True, 'resolution': '1920x1080'}
    icon = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon.png'), 'rb').read()
    base = 'usr/palm/applications/%s/' % app
    data = tar({base + 'appinfo.json': json.dumps(info).encode(), base + 'index.html': HTML.encode(), base + 'icon.png': icon,
                'usr/palm/packages/%s/packageinfo.json' % app: json.dumps({'id': app, 'version': '1.0.0', 'app': app}).encode()})
    control = tar({'control': ('Package: %s\nVersion: 1.0.0\nSection: misc\nPriority: optional\nArchitecture: all\nMaintainer: webos-multiview\n'
                               'Description: web page in a pane\n' % app).encode()})
    out = b'!<arch>\n'
    for name, d in (('debian-binary', b'2.0\n'), ('control.tar.gz', control), ('data.tar.gz', data)):
        out += b'%-16s%-12d%-6d%-6d%-8s%-10d`\n' % (name.encode(), 0, 0, 0, b'100644', len(d)) + d + b'\n' * (len(d) % 2)
    return out


def installed(app): return call('com.webos.applicationManager/getAppInfo', {'id': app}).get('returnValue', False)


def install():
    for app in IDS:
        if installed(app): continue
        path = '/tmp/%s.ipk' % app
        if os.path.lexists(path): os.remove(path)                      # /tmp is open to every program on the TV
        with open(path, 'xb') as f: f.write(package(app))
        r = call('com.webos.appInstallService/dev/install', {'id': app, 'ipkUrl': path, 'subscribe': True}, 15)
        for _ in range(20):
            if installed(app): break
            time.sleep(1)
        os.remove(path)
        if not installed(app): return 'not installed: %s' % r
    return 'installed'


def remove():
    for app in IDS:
        if installed(app): call('com.webos.appInstallService/dev/remove', {'id': app, 'subscribe': True}, 15)
