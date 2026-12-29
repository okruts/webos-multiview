/* Glasshouse Home and webos-multiview: while a split screen waits behind Home, Home shows a tile that leads back to it, and Back does the same.
   lib/home.js asks here (add.js puts the calls in). Without webos-multiview, or without a split, there is no tile and nothing is different. */
'use strict';
var fs = require('fs'), net = require('net');
var DIR = process.env.WEBOS_MULTIVIEW_RUN || '/tmp/webos-multiview', ID = 'split';

function state() { try { return JSON.parse(fs.readFileSync(DIR + '/state.json', 'utf8')); } catch (e) { return {}; } }
// "split" and "switching" too: Home is quicker than the split notices that it is behind it.
function waiting() { var s = state(); return ['behind', 'split', 'switching'].indexOf(s.state) >= 0 && fs.existsSync(DIR + '/socket') ? s : null; }

// To the split's own service, which answers when it is done; what matters here is that it took the command.
function send(command, cb) {
  var done = false, c = net.connect(DIR + '/socket');
  function end(ok) { if (done) return; done = true; cb(ok ? { ok: true } : { ok: false, error: 'the split screen does not answer' }); }
  c.on('connect', function () { c.write(JSON.stringify(command) + '\n'); setTimeout(function () { end(true); }, 100); });
  c.on('data', function () {});
  c.on('error', function () { end(false); });
}

// The name an input has in the menu, if the owner gave it one there
function name(p) { var id = p.source.replace(/^hdmi/, 'HDMI_'), own = {}; try { own = require('/var/lib/webos-quick-menu/tools/inputs.js').saved()[id] || {}; } catch (e) {} return own.name || p.name; }

exports.tile = function () {
  var s = waiting(); if (!s) return null;
  return { id: ID, kind: ID, name: 'Split screen', address: (s.panes || []).map(name).join(', '), port: 0, via: null };
};
// An input or our tile was chosen on Home. true: it was about the split, and cb gets the answer.
exports.open = function (id, cb) {
  var s = waiting(); if (id !== ID && !s) return false;
  if (id === ID) { if (s) send(['resume'], cb); else cb({ ok: false, error: 'there is no split screen any more' }); return true; }
  var n = /^hdmi(\d)/.exec(id), panes = s.panes || [];
  for (var i = 0; n && i < panes.length; i++) if (panes[i].source === 'hdmi' + n[1]) { send(['full', panes[i].pip ? 'pip' : String(i + 1)], cb); return true; }
  return false;
};
