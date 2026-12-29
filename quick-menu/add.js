/* Puts the Split screen page into an installed webos-quick-menu, or takes it out again. menu.sh runs it on the TV; it works on a computer too.
     node add.js <app folder of the menu>           says "changed" or "same", or why it does not fit (then nothing was changed)
     node add.js <app folder of the menu> remove    the menu's files are again what they were, byte for byte
   Three of the menu's files get a marked piece, next to things that every version so far has: index.html loads the page, menu.js and pages.js
   get one at their end. All else is done by wrapping the menu's own functions while it runs (hook.js), so a new version of it rarely matters. */
'use strict';
var fs = require('fs'), path = require('path'), vm = require('vm');
var app = process.argv[2], remove = process.argv[3] === 'remove', TAG = 'webos-multiview', changed = false;
var OLD = 'this version of Quick Menu is too old, 1.6.0 or newer is needed. Update it (in the menu: the gear > Info > Check for updates, or with its app from Homebrew Channel), and Split screen is added by itself';
var NEW = 'this version of Quick Menu is too different, so it has no Split screen for now. Please report it: https://github.com/okruts/webos-multiview/issues';
function stop(why) { console.log(why); process.exit(2); }
function read(f) { return fs.readFileSync(f, 'utf8'); }
function write(f, s) {   // whole or not at all, also when the power goes out
  if (fs.existsSync(f) && read(f) === s) return;
  fs.writeFileSync(f + '.new', s, { mode: 420 }); fs.renameSync(f + '.new', f); changed = true;
}
if (!app || !fs.existsSync(path.join(app, 'menu.js'))) stop('usage: node add.js <app folder of webos-quick-menu> [remove]');

var OURS = new RegExp('[ \\t]*/\\* ' + TAG + ' \\{[\\s\\S]*?/\\* \\} ' + TAG + ' \\*/\\n', 'g'), PAGE = new RegExp('<!-- ' + TAG + ' -->[\\s\\S]*?<!-- /' + TAG + ' -->\\n', 'g');
var files = { 'index.html': 0, 'menu.js': 0, 'pages.js': 0 }, own = ['split.js', 'split.css'];
Object.keys(files).forEach(function (n) { files[n] = read(path.join(app, n)).replace(OURS, '').replace(PAGE, ''); });

if (!remove) {
  var menu = files['menu.js'], end = menu.lastIndexOf('})();'), load = /^.*<script src="menu\.js[^"]*"><\/script>/m;
  if (/SplitPage/.test(menu)) stop('the Split screen page of an earlier webos-multiview is in this Quick Menu. Update Quick Menu with its app from Homebrew Channel, and Split screen is added by itself');
  // What hook.js wraps and uses. The menu looks once more itself when it starts.
  var missing = ['move', 'setFocus', 'openView', 'dropView', 'layout', 'drawView', 'refresh', 'start', 'rest', 'open', 'leaveTo', 'pressed', 'canHold', 'offered', 'tick', 'quick', 'drawRows', 'updateAll', 'readInput',
    'closeList', 'leaveList', 'closeFull', 'finish', 'option', 'still', 'wait', 'close', 'nameOf', 'saveOwn', 'keepList', 'paintLogos', 'drawClock', 'el', 'text', 'plain'].filter(function (n) { return !new RegExp('\\bfunction ' + n + '\\(').test(menu); });
  if (!/\bvar STEP\b/.test(menu)) missing.push('STEP');
  if (missing.length || end < 0 || !load.test(files['index.html']) || !/root\.QUICK\b/.test(files['pages.js'])) stop(/function leaveList\(/.test(menu) ? NEW + (missing.length ? ' (' + missing.join(', ') + ')' : '') : OLD);
  files['index.html'] = files['index.html'].replace(load, function (at) { return '<!-- ' + TAG + ' -->\n<link rel="stylesheet" href="split.css">\n<script src="mine/split.js"></script>\n<script src="split.js"></script>\n<!-- /' + TAG + ' -->\n' + at; });
  files['menu.js'] = menu.slice(0, end) + read(path.join(__dirname, 'hook.js')) + menu.slice(end);
  files['pages.js'] = files['pages.js'].replace(/\n?$/, '\n') + read(path.join(__dirname, 'phone.js'));
  ['menu.js', 'pages.js'].forEach(function (n) { try { new vm.Script(files[n]); } catch (e) { stop(NEW + ' (' + n + ': ' + e.message + ')'); } });
  own.forEach(function (n) { write(path.join(app, n), read(path.join(__dirname, n))); });
}
// index.html last when it goes in, first when it comes out: it never loads what is not there
(remove ? ['index.html', 'menu.js', 'pages.js'] : ['pages.js', 'menu.js', 'index.html']).forEach(function (n) { write(path.join(app, n), files[n]); });
if (remove) own.forEach(function (n) { var f = path.join(app, n); if (fs.existsSync(f)) { fs.unlinkSync(f); changed = true; } });

// A part of the menu closes, once after a start, inputs that LG's banner is still in. It asks the TV for "the" app on screen, but side by side
// there are several, and it would end the split screen. With this it looks at all of them, and does nothing while a split is on.
var banner = path.join(app, '../tweaks/banner.sh'), sh = fs.existsSync(banner) && read(banner);
if (sh) {
  var had = sh.replace(new RegExp('# ' + TAG + ' \\{[\\s\\S]*?# \\} ' + TAG + '\\n', 'g'), ''), at = had.search(/^\[ "\$1" = (stale|refresh) \]/m);
  if (!remove && at > 0 && /^refresh\(\)/m.test(had) && /^stale\(\)/m.test(had) && /^ask\(\)/m.test(had)) had = had.slice(0, at) + read(path.join(__dirname, 'banner.sh')) + had.slice(at);
  if (had !== sh) { fs.writeFileSync(banner + '.new', had, { mode: fs.statSync(banner).mode & 511 }); fs.renameSync(banner + '.new', banner); console.log('banner'); }
}
console.log(changed ? 'changed' : 'same');
