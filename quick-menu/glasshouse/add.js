/* A tile on Glasshouse Home that leads back to a split screen waiting behind it, and Back does the same. ../menu.sh runs it on the TV.
     node add.js           puts it into Glasshouse        node add.js remove    takes it out again
   Says "changed" when Glasshouse has to be restarted. Every piece is marked, and what does not fit this version of Glasshouse is left out.
   The way of doing it is that of webos-quick-menu by Luciano Gertrudes (see ../LICENSE). */
'use strict';
var fs = require('fs'), path = require('path'), vm = require('vm');
var G = process.env.GLASSHOUSE || '/var/lib/tvweb', remove = process.argv[2] === 'remove', TAG = 'WEBOS-MULTIVIEW', changed = false;
var SPLIT = "require('" + path.join(__dirname, 'split.js') + "')", OLD = 'WEBOS-QUICK-MENU';   // the pieces of webos-multiview before 29 December 2026 have that name

function file(name, pieces, code) {
  var f = path.join(G, name), was, s;
  try { was = fs.readFileSync(f, 'utf8'); } catch (e) { return console.log('note: ' + name + ' not found'); }
  s = was.replace(new RegExp('^.*/\\* ' + TAG + ' \\*/\\r?\\n', 'gm'), '').replace(new RegExp('<!-- ' + TAG + ' -->[\\s\\S]*?<!-- /' + TAG + ' -->\\r?\\n', 'g'), '').replace(new RegExp('/\\* ' + TAG + ' \\*/.*?/\\* /' + TAG + ' \\*/', 'g'), '')
    .replace(new RegExp('^.*/\\* ' + OLD + ' \\*/\\r?\\n', 'gm'), function (l) { return /glasshouse\/split\.js|=== 'split'/.test(l) ? '' : l; })
    .replace(new RegExp('/\\* ' + OLD + ' \\*/.*?/\\* /' + OLD + ' \\*/', 'g'), function (l) { return /glasshouse\/split\.js/.test(l) ? '' : l; });
  if (!remove) pieces.forEach(function (p) {
    var at = p.at, add = p.html ? '<!-- ' + TAG + ' -->\n' + p.add + '\n<!-- /' + TAG + ' -->\n' : p.add + ' /* ' + TAG + ' */\n';
    // Newer versions of Glasshouse have their server all in one line: there the same place reads differently.
    if (p.packed && s.split(p.packed).length === 2) { at = p.packed; add = '/* ' + TAG + ' */' + p.add.trim() + '/* /' + TAG + ' */'; }
    if (s.split(at).length !== 2) return console.log('note: ' + name + ': this version of Glasshouse is different, left out: ' + p.what);
    s = s.replace(at, function () { return p.before ? add + at : at + add; });
  });
  if (s === was) return;
  if (code) try { new vm.Script('(function (exports, require, module) {' + s.replace(/^#!.*/, '') + '\n})'); } catch (e) { return console.log('note: ' + name + ' left alone: ' + e.message); }
  fs.writeFileSync(f + '.new', s, { mode: fs.statSync(f).mode & 511 }); fs.renameSync(f + '.new', f); changed = true;
}

file('lib/home.js', [
  { what: 'the tile', at: "  ROWS.forEach(function (r) { if (c.sort[r] === 'recent') order[r] = lastOpenedFirst(r, order[r]); });\n", packed: 'ROWS.forEach(function(r){if(c.sort[r]==="recent")order[r]=lastOpenedFirst(r,order[r])});',
    add: '  try { var split = ' + SPLIT + '.tile(); if (split) { devs = [split].concat(devs || []); order.dev = [split.id].concat(order.dev); } } catch (e) {}' },
  { what: 'opening it', at: "  if (kind === 'dev' && id === GUIDE_TILE) {\n", packed: 'if(kind==="dev"&&id===GUIDE_TILE){', before: true,
    add: "  if (kind === 'dev') { try { if (" + SPLIT + ".open(id, id === 'split' ? cb : opened('dev', id, cb))) return; } catch (e) {} }" }], true);
file('assets/home.html', [
  { what: 'its picture', html: true, at: '<script src="/assets/devicons.js"></script>\n',
    add: '<script>(function (icon) { if (icon) window.glasshouseDevIcon = function (d) { return d && d.id === "split" ? \'<i class="dico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><rect x="2.5" y="5" width="19" height="14" rx="2.5"/><path d="M12.8 5v14M12.8 12h8.7"/></svg></i>\' : icon.apply(this, arguments); }; })(window.glasshouseDevIcon);</script>' },
  { what: 'what is in it', at: "      var path = d.unused ? ''\n", add: "        : d.kind === 'split' ? d.address" },
  { what: 'Back', at: '        return leaveOrRecents();\n      }\n',
    add: "      if (data && data.devices && data.devices[0] && data.devices[0].id === 'split') return postJson('/api/home/open', { kind: 'dev', id: 'split' }, function (r) { if (!r || !r.ok) openRecents(); });" }]);
console.log(changed ? 'changed' : 'same');
