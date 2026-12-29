/* webos-multiview { Split screen on the page for the phone, where the quick menu can be arranged too. In the menu itself hook.js does this. */
(function (root) {
  try {
    if (typeof document === 'undefined' || document.getElementById('rail')) return;
    var ID = 'act.split', s = { act: 'split' };
    root.ICON.split = root.icon('<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M12 5v14"/>');
    root.TEXTS.en.names.split = 'Split screen';
    root.QUICK.rows.push(s);
    ['tv', 'game'].forEach(function (v) { var l = root.QUICK[v], i = l.indexOf('sound.soundMode') + 1 || l.length; l.splice(i, 0, ID); root.QUICK.most[v]++; });
    root.PAGES.filter(function (p) { return p.id === 'tv'; })[0].rows.push(s);
  } catch (e) {}
})(window);
/* } webos-multiview */
