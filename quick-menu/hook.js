  /* webos-multiview { Split screen, https://github.com/okruts/webos-multiview. Its installer puts this in, and takes it out again.
     It stands at the end of the menu's own code and only wraps what is there. When something it needs has another name one day, it does nothing. */
  try { (function () {
    if (!window.SplitPage || !window.MENU_SPLIT) return;
    var ID = 'act.split', picking = false;   // picking: opened with the Input button, with only the inputs and Split screen
    var was = { move: move, setFocus: setFocus, openView: openView, dropView: dropView, layout: layout, drawView: drawView, refresh: refresh, start: start, rest: rest,
      open: open, leaveTo: leaveTo, pressed: pressed, canHold: canHold, offered: offered, tick: tick };
    [quick, drawRows, updateAll, readInput, closeList, leaveList, closeFull, finish, option, still, wait, close, nameOf, saveOwn, keepList, paintLogos, drawClock, QUICK.mine, TV.launchParams, Themes.open]
      .concat(Object.keys(was).map(function (k) { return was[k]; })).forEach(function (f) { if (typeof f !== 'function') throw new Error('this version of the menu is different'); });

    var page = SplitPage({ openView: function (r, title) { return openView(r, title); }, option: option, view: function () { return list; }, focus: function () { return focus; }, back: leaveList, closeList: closeList,
      moved: function () { return picking || arranging || moved || mode !== 'quick'; }, setFocus: function (e) { setFocus(e); }, close: close, el: el, text: text, plain: plain, step: STEP, Labels: Labels, nameOf: nameOf, inputs: function () { return inputs; }, update: updateAll });

    /* ---- the row. It can be moved, taken out and added again like the others ---- */
    ICON.split = icon('<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M12 5v14"/>');
    ACTS.split = { show: page.show, press: function (s, r) { page.open(r); } };
    var spec = { act: 'split' }, row = quick(spec, 'split'), update = row.update;
    function after(ids) { var i = ids.indexOf('sound.soundMode') + 1 || ids.length; return ids.slice(0, i).concat(ID, ids.slice(i)); }
    QUICK.rows.push(spec);
    ['tv', 'game'].forEach(function (v) {
      QUICK[v] = after(QUICK[v]); QUICK.most[v]++;
      var l = QUICK.mine(own, v); if (l && !own.split && l.indexOf(ID) < 0) keepList(v, after(l));   // arranged before Split screen came: once it is put there
    });
    if (!own.split) { own.split = 'on'; saveOwn(); }
    row.update = function () { var b = blind; if (picking) blind = false; update(); blind = b; };   // it does not wait for the picture settings there
    offered = function () { was.offered(); if (seen.offered.indexOf(ID) < 0) seen.offered.push(ID); };   // for the page on the phone
    canHold = function (e) { return was.canHold(e) || (!!e && e === row.el && mode === 'quick' && !list && !arranging && !picking); };

    /* ---- its pages are more than a list: they know their own way ---- */
    move = function (dx, dy) {
      var to = list && list.go && list.go(dx, dy);
      if (to) { moved = true; if (to !== true) setFocus(to); return; }
      if (picking && !list && dy) layout().forEach(function (l) { if (l.length > 1 && l.indexOf(focus) >= 0) column = l.indexOf(focus); });
      was.move(dx, dy);
    };
    setFocus = function (e) { var had = focus; was.setFocus(e); if (e && e !== had && focus === e && e.seen) e.seen(); };
    leaveTo = function (app) { var d = inputs.filter(function (x) { return x.appId === app; })[0]; if (!d || !page.leave(d.id)) was.leaveTo(app); };   // an input that is in the split stays alone

    /* ---- opened with the Input button (inputs/): the panel is no taller than what is in it ---- */
    function cardsNow() { return [].filter.call(grid.children, function (e) { return e.ref && !e.hidden; }); }
    function fit() {
      document.body.classList.toggle('picking', picking && !list);
      if (picking) $('#quick').style.setProperty('--pick', 40 + Math.ceil(cardsNow().length / 2) * 146 + (row.el.hidden ? 0 : 84) + 'px');
    }
    openView = function (r, title) { var box = was.openView(r, title); fit(); return box; };
    dropView = function () { var l = was.dropView(); fit(); return l; };
    drawView = function () { was.drawView(); fit(); if (picking && main.classList.contains('compact')) { main.classList.remove('compact'); paintLogos(); } };
    layout = function () {
      if (!picking || list || mode === 'full') return was.layout();
      return was.layout().filter(function (l) { return l[0] && l[0].parentNode === grid; }).concat(row.usable() ? [[row.el]] : []);
    };
    // None of the inputs is on screen (Home is): the split screen behind it, if there is one, or the first input
    start = function () { var c = picking && cardsNow(); return c ? grid.querySelector('.current') || (c.length && !page.behind() ? c[0] : row.el) : was.start(); };
    tick = function () { was.tick(); if (picking && !list && Date.now() - active > 12000) close(); };
    refresh = function (mine) {
      function read() { return still(mine) && page.read(row); }
      if (picking) return Promise.all([readInput(), read()]).then(function () { if (still(mine)) { ready = true; updateAll(); } });
      return Promise.all([was.refresh(mine), wait(60).then(read)]);
    };
    rest = function () { if (!opened && picking) { picking = false; updateAll(); } was.rest(); };
    open = function (view) {
      var pick = view === 'inputs', b = blind;
      if (picking !== pick) { picking = pick; tidy = false; updateAll(); }
      // Laid out before it comes in. While a split is on, that is what the menu is needed for: it opens on the map
      if (!tidy) was.rest();
      if (!pick && view !== 'full') page.opening(row, view === 'split' ? asked : undefined);
      if (pick && loaded) blind = false;   // nothing of the picture is shown, so nothing has to be waited for
      was.open(view); blind = b;
      if (pick) updateAll();
    };
    var asked = '';   // the window of the split that LG's own toolbar is at (toolbar/)
    // The Input button again: the next input is selected, and OK chooses it
    function nextInput() {
      active = Date.now(); moved = true;
      finish(); if (mode === 'full') closeFull();
      closeList();
      var c = cardsNow(), i = c.indexOf(focus);
      if (i < 0) i = c.indexOf(start());
      if (c.length) setFocus(c[(i + 1) % c.length]);
    }
    // The Settings button while only the inputs are there: the whole menu, with what it says read now
    function whole() { active = Date.now(); picking = ready = false; closeList(); updateAll(); refresh(session); }
    function options() { active = Date.now(); finish(); if (mode === 'full') closeFull(); picking = false; closeList(); updateAll(); page.opening(row, asked); }
    pressed = function (p) {
      if (p.view === 'split') asked = p.app || '';
      if (p.preload || !opened || Date.now() - wokeAt < LATE) return was.pressed(p);
      if (p.view === 'split') options(); else if (p.view === 'inputs') nextInput(); else if (picking) whole(); else was.pressed(p);
    };

    drawRows(); updateAll();
    window.Menu.open = function (view) { open(view); };
    if (opened) {   // the button started the page itself: it has opened as the original would
      var first = TV.launchParams();
      if (first.view === 'inputs') { picking = true; updateAll(); setFocus(start()); } else if (first.view !== 'full') page.opening(row, first.view === 'split' ? first.app || '' : undefined);
    }
  })(); } catch (e) { if (window.console) console.error('webos-multiview: no Split screen, ' + e.message); }
  /* } webos-multiview */
