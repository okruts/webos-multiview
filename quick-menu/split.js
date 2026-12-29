/* The Split screen page of the quick menu (webos-quick-menu), for webos-multiview on the same TV. hook.js connects it to the menu.
   mine/split.js, written by the installer, says where the program is and which layouts there are; without it there is no such row.
   While no split is on: a layout, then what every pane shows, one after the other, then a picture in picture. While one is on: a map of the screen.
   OK on a pane brings the sound to it; the rows below are about the pane that was selected last. */
(function (root) {
  'use strict';
  var TEXT = {
    names: { split: 'Split screen', splitAgain: 'Last time', splitBig: 'Big pane', splitPane: '{n} of {m}: choose', splitPip: 'Picture in picture', splitNone: 'None', splitSource: 'Shows', splitAlone: 'Show it alone',
      splitPlace: 'Position', splitSize: 'Size', splitSwap: 'Swap places', splitOther: 'Another layout', splitEnd: 'End split screen', splitAsleep: 'asleep', splitWait: 'One moment…', splitBack: 'Back to split screen', splitBehind: 'waiting', splitS: 'Small', splitM: 'Medium', splitL: 'Large',
      splitTl: 'Top left', splitTr: 'Top right', splitBl: 'Bottom left', splitBr: 'Bottom right', splitC: 'In the middle', splitStart: 'Start' },
    help: { splitOn: 'Split screen is starting. The computers change their resolution by themselves.', splitOff: 'Going back to full screen.', splitMove: 'The arrows move it. OK: start' }
  };
  ['names', 'help'].forEach(function (g) { Object.keys(TEXT[g]).forEach(function (k) { if (!root.TEXTS.en[g][k]) root.TEXTS.en[g][k] = TEXT[g][k]; }); });
  var WHERE = { tl: [0, 0], tr: [1, 0], bl: [0, 1], br: [1, 1], c: [0.5, 0.5] };
  // How a picture in picture can be: the name of the row, and its values with their names, in the order they are stepped through
  var PIP = { size: ['splitSize', { s: 'splitS', m: 'splitM', l: 'splitL' }], place: ['splitPlace', { tl: 'splitTl', tr: 'splitTr', bl: 'splitBl', br: 'splitBr', c: 'splitC' }] };
  var SPEAKER = '<svg class="split-heard" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5v5h3.2L12 18.5v-13L7.2 9.5zM15.5 9.2a4 4 0 010 5.6M18 6.7a7.5 7.5 0 010 10.6"/></svg>';

  root.SplitPage = function (m) {
    var S = root.MENU_SPLIT, L = m.Labels, now = remembered('splitNow') || {}, flip = false, chosen = 0, row = null, cells = [], rows = [], waiting = false, wanted = '';
    function remembered(k) { try { return JSON.parse(localStorage[k] || 'null'); } catch (e) { return null; } }
    function keep(k, v) { try { localStorage[k] = JSON.stringify(v); } catch (e) {} }

    /* ---- sources ---- */
    function isInput(s) { return /^hdmi\d$/.test(s); }
    function isPage(s) { return /:\/\//.test(s); }
    function key(o, v) { return Object.keys(o).filter(function (k) { return o[k] === v; })[0]; }
    function name(s) { return isInput(s) ? m.nameOf('HDMI_' + s.slice(4)) : key(S.pages, s) || key(S.apps, s) || s.replace(/^\w+:\/\//, ''); }
    function inputs() { return m.inputs().map(function (x) { return x.id.replace('_', '').toLowerCase(); }).filter(isInput); }
    function awake(s) { return !isInput(s) || m.inputs().some(function (x) { return x.signal && x.id === 'HDMI_' + s.slice(4); }); }
    function all() { return inputs().concat(Object.keys(S.apps).map(function (k) { return S.apps[k]; }), Object.keys(S.pages).map(function (k) { return S.pages[k]; })); }
    // What the TV can show together: any number of inputs share one video window, and there is one more: for an app, or an input as picture in picture.
    function can(panes, pip) {
      var ins = panes.filter(isInput).length, films = panes.concat(pip || []).filter(function (s) { return !isInput(s) && !isPage(s); }).length;
      return films + (pip && isInput(pip) ? 1 : 0) + (S.many ? Math.min(ins, 1) : ins) <= 2 && panes.concat(pip || []).filter(isPage).length <= 2;
    }
    function on() { return now.state === 'split' || now.state === 'switching'; }
    function behind() { return now.state === 'behind'; }   // Home or an app is in front of it

    /* ---- the program on this TV, through Homebrew Channel like the rest of the menu ---- */
    var Bridge = root.PalmServiceBridge || root.WebOSServiceBridge, lines = [];   // kept until they have answered: one that is collected does not send
    function asRoot(command) {
      if (!Bridge) return root.demoCall('org.webosbrew.hbchannel.service/exec', { command: command }).then(function () { return JSON.stringify(root.DEMO.split || {}); });   // on a computer
      return new Promise(function (ok, no) {
        var b = new Bridge(), t = setTimeout(end, 5000);
        function end(m) { clearTimeout(t); lines = lines.filter(function (x) { return x !== b; }); try { m = JSON.parse(m); } catch (e) { return no(e); } if (m.returnValue === false) no(new Error(m.errorText)); else ok(String(m.stdoutString || '')); }
        lines.push(b); b.onservicecallback = end;
        b.call('luna://org.webosbrew.hbchannel.service/exec', JSON.stringify({ command: command }));
      });
    }
    function state() { return asRoot("cat '" + S.state + "' 2>/dev/null || cat '" + S.last + "' 2>/dev/null || echo '{}'").then(JSON.parse); }
    // The menu is on its way out by then, so the program itself says on the screen when something goes wrong
    function run(args, help) {
      var said = btoa(unescape(encodeURIComponent(JSON.stringify({ sourceId: 'com.webos.service.settings', message: help ? L.help(help) : undefined }))));
      var command = [S.run].concat(args).map(function (a) { return "'" + String(a).replace(/'/g, "'\\''") + "'"; }).join(' ');
      asRoot((help ? 'luna-send -n 1 -w 2000 luna://com.webos.notification/createToast "$(echo ' + said + ' | base64 -d)" </dev/null >/dev/null 2>&1; ' : '') + 'setsid nohup python3 ' + command + ' </dev/null >/dev/null 2>&1 &').catch(function () {});
    }

    /* ---- a page: a picture on top, rows below; the remote moves by what is seen ---- */
    function page(title, back) {
      m.openView(row, title); cells = []; rows = [];
      var v = m.view(); v.go = go; v.up = back || null; v.note = '';
      return v.box;
    }
    function add(label, press, right, nudge) { var e = m.option(label, press, right); e.classList.add('split-row'); e.nudge = nudge; rows.push(e); return e; }
    function stepper(e, value, first, last) { e.lastChild.innerHTML = m.step[0] + value + m.step[1]; e.lastChild.firstChild.classList.toggle('end', !!first); e.lastChild.lastChild.classList.toggle('end', !!last); }
    function chosenOne(e, is) { e.classList.toggle('on', is); if (is) e.lastChild.insertAdjacentHTML('beforeend', root.ICON.check); return e; }
    // Size and position of the picture in picture: rows like the menu's own. Left and right step through the values, OK opens the list of all.
    // now_: how it is. change: it is like this from now on. redraw: the page again, with this row selected
    function settings(now_, change, redraw) {
      Object.keys(PIP).forEach(function (kind) {
        var title = L.name(PIP[kind][0]), names = PIP[kind][1], values = Object.keys(names), e = add(title, open, '', step), line = rows.indexOf(e);
        function is() { return values.indexOf(now_()[kind]); }
        function set(v) { var p = Object.assign({}, now_()); p[kind] = v; change(p); }
        function step(d) { var v = values[is() + d]; if (v) { set(v); e.draw(); } }
        function open() {
          page(title, function () { redraw(line); });
          values.forEach(function (v, i) { chosenOne(add(L.name(names[v]), function () { set(v); redraw(line); }), i === is()); });
          m.setFocus(rows[is()]);
        }
        (e.draw = function () { stepper(e, m.plain(L.name(names[values[is()]])), !is(), is() === values.length - 1); })();
      });
    }
    function near(from, dx, dy) {
      var a = from.getBoundingClientRect(), best = null, least = 1e9;
      cells.forEach(function (c) {
        if (c === from) return;
        var b = c.getBoundingClientRect(), x = b.left + b.width / 2 - a.left - a.width / 2, y = b.top + b.height / 2 - a.top - a.height / 2;
        var ahead = dx ? x * dx : y * dy, aside = Math.abs(dx ? y : x), meets = dx ? b.top < a.bottom - 2 && b.bottom > a.top + 2 : b.left < a.right - 2 && b.right > a.left + 2;
        if (ahead > 3 && meets && ahead + aside < least) { best = c; least = ahead + aside; }
      });
      return best;
    }
    // Where left, right, up and down lead. true: done, nothing to select.
    function go(dx, dy) {
      var f = m.focus(), i = rows.indexOf(f), last = cells[chosen] || cells[0], to;
      if (cells.indexOf(f) >= 0) {
        if ((to = near(f, dx, dy))) return to;
        if (dx) { if (dx < 0) m.back(); return true; }
        return rows[dy > 0 ? 0 : rows.length - 1] || true;
      }
      if (dx) { if (f.nudge) f.nudge(dx); else if (dx < 0) m.back(); return true; }
      return rows[i + dy] || last || rows[dy > 0 ? 0 : rows.length - 1];
    }
    function top() { var s = m.view() && m.view().box; if (s && s.y) { s.y = 0; s.style.transform = ''; } }
    function at(e, p) { [['left', p[0] / 38.4], ['top', p[1] / 21.6], ['width', p[2] / 38.4], ['height', p[3] / 21.6]].forEach(function (s) { e.style[s[0]] = s[1] + '%'; }); }
    // A small screen with its panes: [x, y, width, height] in panel pixels.
    function screen(panes, cls) {
      var box = m.el('split-map' + (cls || ''));
      panes.forEach(function (p) {
        var e = m.el('item split-pane', '<span></span><i></i>');
        at(e, p); box.appendChild(e);
      });
      return box;
    }

    /* ---- 1. the layouts ---- */
    function shape(id) {
      var l = S.layouts[id], e = m.el('item split-shape'), svg = '<svg viewBox="0 0 96 54">';
      l.panes.forEach(function (p, i) { svg += '<rect class="' + (i ? '' : 'first') + '" x="' + (p[0] / 40 + 2) + '" y="' + (p[1] / 40 + 2) + '" width="' + (p[2] / 40 - 4) + '" height="' + (p[3] / 40 - 4) + '" rx="4"/>'; });
      if (id === '1') svg += '<rect class="pip" x="58" y="31" width="32" height="18" rx="3"/>';
      e.innerHTML = svg + '</svg><span></span>';
      m.text(e.lastChild, id === '1' ? '+ 1' : l.panes.length === 2 ? l.name.replace(/ /g, ' ') : String(l.panes.length));
      e.classList.toggle('on', on() && now.layout === id);
      e.press = function () { choose(id, []); };
      e.id_ = id; e.seen = top;
      return e;
    }
    // With the big pane on the left or on the right: one of each pair is shown.
    function shown() {
      return S.order.filter(function (id) {
        var l = S.layouts[id]; if (!l.mirror) return true;
        var big = l.panes.reduce(function (a, b) { return b[2] * b[3] > a[2] * a[3] ? b : a; });
        return big[0] > 0 === flip;
      });
    }
    function pick(at, id) {
      var last = remembered('splitLast'), box = page(L.name('split'), on() ? function () { map(); } : null), grid = m.el('split-shapes');
      cells = shown().map(shape); chosen = 0;
      if (last && !on()) {
        var first = add(L.name(behind() ? 'splitBack' : 'splitAgain'), function () { if (!behind()) return start(last.layout, last.sources, last.pip); again(); run(['resume']); m.close(); }, m.plain(last.sources.concat(last.pip ? last.pip.source : []).map(name).join(', ')));
        first.classList.add('split-again'); first.seen = top;
      }
      cells.forEach(function (c) { grid.appendChild(c); }); box.appendChild(grid);
      var side = add(L.name('splitBig'), function () { flip = !flip; pick('flip'); }, '', function (d) { if (flip !== d > 0) { flip = !flip; pick('flip'); } }); side.id_ = 'flip'; stepper(side, m.plain(L.value('side', flip ? 'right' : 'left')), !flip, flip);
      if (last && !on()) { rows.splice(0, 1); cells.unshift(box.firstChild); }                        // above the shapes: found by its place, like they are
      m.setFocus(at ? side : cells.filter(function (c) { return id ? c.id_ === id : c.classList.contains('on'); })[0] || cells[0]);
    }

    /* ---- 2. what every pane shows, one after the other; then the picture in picture ---- */
    function choose(id, sources) {
      var l = S.layouts[id], n = sources.length, last = remembered('splitLast') || {}, was = on() ? now : last;
      if (n === l.panes.length) return chooseFront(id, sources);
      if (id === '1' && !n && was.layout === '1' && was.sources) last = was;
      page(L.name('splitPane').replace('{n}', n + 1).replace('{m}', l.panes.length), function () { if (n) choose(id, sources.slice(0, -1)); else pick(null, id); });
      preview(l, sources, null, n);
      var list = all().filter(function (s) { return sources.indexOf(s) < 0 && can(sources.concat(s)); });
      list.forEach(function (s) { add(name(s), function () { choose(id, sources.concat(s)); }, awake(s) ? '' : m.plain(L.name('splitAsleep'))); });
      var like = (was.sources || S.sources || [])[n], i = list.indexOf(like);
      if (i < 0) i = list.map(awake).indexOf(true);
      m.setFocus(rows[Math.max(i, 0)]);
    }
    function chooseFront(id, sources, at) {
      var l = S.layouts[id], was = (on() ? now : remembered('splitLast') || {}).pip, is = on() && now.pip, place = is ? is.place : 'br', size = is ? is.size : 'm';
      var list = all().filter(function (s) { return sources.indexOf(s) < 0 && can(sources, s); });
      if (!list.length) return id === '1' ? pick() : start(id, sources, null);
      page(L.name('splitPip'), function () { choose(id, sources.slice(0, -1)); });
      preview(l, sources, { place: place, size: size }, sources.length);
      if (id !== '1') add(L.name('splitNone'), function () { start(id, sources, null); });
      list.forEach(function (s) { add(name(s), function () { where(l.panes, sources, { source: s, place: place, size: size }, function (p) { start(id, sources, p); }, function () { chooseFront(id, sources, s); }); }, awake(s) ? '' : m.plain(L.name('splitAsleep'))); });
      var i = at ? list.indexOf(at) : was ? list.indexOf(was.source) : -1;
      m.setFocus(rows[i < 0 ? 0 : i + (id === '1' ? 0 : 1)]);
    }
    function front(p) {
      var s = S.pip.sizes[p.size], k = WHERE[p.place];
      return [60 + k[0] * (3840 - s[0] - 120), 60 + k[1] * (2160 - s[1] - 120), s[0], s[1]];
    }
    /* ---- 3. how large the picture in picture is, and where: with the rows, or with the arrows in the small screen ---- */
    function where(panes, sources, pip, done, back, line) {
      var box = page(L.name('splitPip'), back), v = m.view(), map = screen(panes.concat([front(pip)]), ' split-under'), e = map.lastChild, hint = m.el('split-hint');
      [].forEach.call(map.children, function (c, i) { if (c !== e) { c.classList.remove('item'); m.text(c.firstChild, name(sources[i])); } });
      e.classList.add('front'); m.text(e.firstChild, name(pip.source)); e.press = function () { done(pip); };
      box.appendChild(map); m.text(hint, L.help('splitMove')); box.appendChild(hint);
      cells = [e]; chosen = 0;
      function change(p) { pip = p; at(e, front(p)); }
      settings(function () { return pip; }, change, function (l) { where(panes, sources, pip, done, back, l); });
      add(L.name('splitStart'), function () { done(pip); });
      v.go = function (dx, dy) {
        if (m.focus() !== e) return go(dx, dy);
        var k = WHERE[pip.place], x = dx ? (dx > 0 ? 1 : 0) : k[0], y = dy ? (dy > 0 ? 1 : 0) : k[1];
        if (x === k[0] && y === k[1]) return dy > 0 ? rows[0] : true;                                // at that edge already: down leads to the rows
        if (x === 0.5) x = 1; if (y === 0.5) y = 1;                                                  // out of the middle: into a corner
        change(Object.assign({}, pip, { place: Object.keys(WHERE).filter(function (p) { return WHERE[p][0] === x && WHERE[p][1] === y; })[0] }));
        rows.forEach(function (r) { if (r.draw) r.draw(); }); return true;
      };
      m.setFocus(line === undefined ? e : rows[line]);
    }
    function preview(l, sources, pip, next) {
      var map = screen(l.panes.concat(pip ? [front(pip)] : []), pip ? ' split-under' : '');
      [].forEach.call(map.children, function (e, i) {
        e.classList.remove('item'); e.classList.toggle('next', i === next); e.classList.toggle('front', !!pip && i === l.panes.length);
        m.text(e.firstChild, sources[i] ? name(sources[i]) : '');
        m.text(e.lastChild, !sources[i] && l.panes[i] ? l.panes[i][2] + ' × ' + l.panes[i][3] + ' · ' + l.panes[i][4] + ' ' + L.name('hz') : pip && i === l.panes.length ? '?' : '');
      });
      m.view().box.appendChild(map);
    }
    function start(id, sources, pip) {
      keep('splitLast', { layout: id, sources: sources, pip: pip });
      now = { state: 'switching', layout: id, sources: sources, pip: pip, panes: [] }; keep('splitNow', now);
      run(['start', id].concat(sources, 'pip=' + (pip ? [pip.source, pip.place, pip.size].join() : '')), 'splitOn'); m.close();
    }

    /* ---- while a split is on: the map ---- */
    function map(line) {
      var panes = now.panes || [], box = page(L.name('split')), pip = now.pip;
      m.view().stop = watch();
      if ((waiting = now.state !== 'split' || !panes.length)) { add(L.name('splitWait'), m.closeList); add(L.name('splitEnd'), end); m.setFocus(rows[0]); return; }
      var s = screen(panes.map(function (p) { return p.at; }), pip ? ' split-under' : ''); box.appendChild(s);
      cells = [].slice.call(s.children); chosen = Math.min(chosen, cells.length - 1);
      cells.forEach(function (e, i) {
        var p = panes[i];
        m.text(e.firstChild, name(p.source)); m.text(e.lastChild, p.up ? '' : L.name('splitAsleep'));
        if (p.sound) e.insertAdjacentHTML('beforeend', SPEAKER);
        e.classList.toggle('front', !!p.pip);
        e.press = function () { hear(i); };
        e.seen = function () { chosen = i; top(); about(); };
      });
      add('', other, ''); add('', alone, '');
      if (pip) settings(function () { return now.pip; }, put, map);
      add(L.name('splitPip'), another, m.plain(pip ? name(pip.source) : L.name('splitNone')));
      add(L.name('splitSwap'), function () { again(); run(['swap'], 'splitOn'); m.close(); });
      add(L.name('splitOther'), function () { pick(); });
      add(L.name('splitEnd'), end);
      var here = wanted ? panes.map(function (p) { return isPage(p.source) ? 'page' : p.source; }).indexOf(wanted) : -1; wanted = '';
      about(); m.setFocus(here >= 0 ? cells[here] : line === undefined ? cells[Math.max(0, panes.map(function (p) { return !!p.sound; }).indexOf(true))] : rows[line] || cells[chosen]);
    }
    // The rows that depend on the selected pane
    function about() {
      var p = now.panes[chosen]; if (!p || !rows.length) return;
      [].forEach.call(cells, function (c, i) { c.classList.toggle('chosen', i === chosen); });
      m.text(rows[0].firstChild, L.name('splitSource')); rows[0].lastChild.innerHTML = m.plain(name(p.source));
      m.text(rows[1].firstChild, L.name('splitAlone')); rows[1].lastChild.innerHTML = m.plain(name(p.source));
    }
    function put(p) {
      var last = now.panes.length - 1; now.pip = p; now.panes[last].at = front(p); if (cells[last]) at(cells[last], front(p));
      run(['pip', p.place, p.size]); quiet = Date.now() + 2500;
    }
    function argument(i) { return now.panes[i].pip ? 'pip' : String(i + 1); }
    function hear(i) {
      if (now.panes[i].sound && now.panes.filter(function (p) { return p.sound; }).length === 1) return;   // LG's toolbar can mix two: then only this one
      run(['sound', argument(i)]); now.panes.forEach(function (p, k) { p.sound = k === i; });
      cells.forEach(function (c, k) { var s = c.querySelector('.split-heard'); if (s) c.removeChild(s); if (k === i) c.insertAdjacentHTML('beforeend', SPEAKER); });
      quiet = Date.now() + 2500;
    }
    function alone() { run(['full', argument(chosen)], 'splitOff'); ended(); }
    function end() { run(['stop'], 'splitOff'); ended(); }
    function ended() { now = Object.assign({}, now, { state: 'full' }); keep('splitNow', now); m.close(); }
    function again() { now = Object.assign({}, now, { state: 'switching' }); keep('splitNow', now); }
    // Another source for the selected pane. One that is in another pane already changes places with it.
    function other() {
      var i = chosen, front_ = !!now.panes[i].pip, had = now.panes[i].source;
      list(L.name('splitSource'), had, function (s) {
        var panes = now.sources.slice(), pip = now.pip && Object.assign({}, now.pip), k = panes.indexOf(s);
        if (k >= 0) panes[k] = had; else if (pip && pip.source === s) pip.source = had;
        if (front_) pip.source = s; else panes[i] = s;
        return { panes: panes, pip: pip };
      });
    }
    function another() {
      list(L.name('splitPip'), now.pip && now.pip.source, function (s) {
        if (now.sources.indexOf(s) >= 0) return null;
        return { panes: now.sources.slice(), pip: s && Object.assign({ place: 'br', size: 'm' }, now.pip, { source: s }) };
      }, now.layout !== '1');
    }
    function list(title, had, change, none) {
      var back = rows.indexOf(m.focus()); page(title, function () { map(back); });
      if (none) chosenOne(add(L.name('splitNone'), function () { take(change(null)); }), !had);
      all().forEach(function (s) {
        var c = change(s); if (!c || !can(c.panes, c.pip && c.pip.source)) return;
        chosenOne(add(name(s), function () { if (s === had) m.back(); else take(c); }, awake(s) ? '' : m.plain(L.name('splitAsleep'))), s === had);
      });
      m.setFocus(rows.filter(function (e) { return e.classList.contains('on'); })[0] || rows[0]);
    }
    function take(c) {
      if (!c.pip || now.pip) return start(now.layout, c.panes, c.pip);
      where(S.layouts[now.layout].panes, c.panes, c.pip, function (p) { start(now.layout, c.panes, p); }, function () { map(); });
    }

    /* ---- what the program says ---- */
    var quiet = 0;   // just changed from here: what is read now may still be the old state
    function read() {
      return state().then(function (s) {
        if (Date.now() < quiet) return false;
        var was = JSON.stringify([now.state, now.panes, now.pip]); now = s || {}; keep('splitNow', now);
        if (now.sources && now.state !== 'switching' && now.state !== 'failed') keep('splitLast', { layout: now.layout, sources: now.sources, pip: now.pip });
        return was !== JSON.stringify([now.state, now.panes, now.pip]);
      }).catch(function () { return false; });
    }
    function watch() {
      var t = setInterval(function () { read().then(function (changed) { if (changed && cells.concat(rows).indexOf(m.focus()) >= 0) refresh(); }); }, 1500);
      return function () { clearInterval(t); };
    }
    function refresh() { if (!on()) return m.closeList(); var i = waiting ? -1 : rows.indexOf(m.focus()); map(i < 0 ? undefined : i); if (i < 0 && cells[chosen]) m.setFocus(cells[chosen]); }

    return {
      // The value next to the row in the quick menu
      show: function () { var l = S.layouts[now.layout]; return m.plain(behind() ? L.name('splitBehind') : on() && l ? l.name.replace(/ \| /g, ' | ') : L.value('', 'off')); },
      // The menu opens. While a split is on, on the map: that is what it is needed for then.
      // app: LG's toolbar at a window of the split asks for the options of that one, and there is a page in any case.
      opening: function (at, app) {
        row = at; wanted = app === undefined ? '' : /^org\.webosmultiview\.page/.test(app) ? 'page' : String(app).replace(/^com\.webos\.app\.(hdmi\d)$/, '$1');
        if (on()) map(); else if (app !== undefined) pick();
      },
      read: function (at) {
        row = at;
        return read().then(function (changed) {
          m.update(); var mine = m.view() && m.view().go === go;
          if (mine && changed) refresh(); else if (!m.view() && on() && !m.moved()) map();
        });
      },
      behind: behind,
      open: function (at) { row = at; chosen = 0; if (on()) map(); else pick(); },
      // An input chosen in the menu while it is one of several on screen: it stays alone. false: it is not one of them
      leave: function (id) {
        var s = id.replace('_', '').toLowerCase(), all_ = on() || behind() ? (now.sources || []).concat(now.pip ? now.pip.source : []) : [], i = all_.indexOf(s);
        if (i < 0) return false;
        run(['full', now.pip && i === all_.length - 1 ? 'pip' : String(i + 1)], 'splitOff'); ended(); return true;
      }
    };
  };
})(window);
