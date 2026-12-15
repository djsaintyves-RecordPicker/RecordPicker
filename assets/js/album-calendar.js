// Search runs locally. The complete monthly lists and links work without JavaScript.
(() => {
  const box = document.getElementById('album-search');
  if (!box) return;
  const input = box.querySelector('input');
  const list = box.querySelector('ul');
  const status = box.querySelector('[role=status]');
  const locale = document.documentElement.lang;
  const fr = locale.startsWith('fr');
  const fmt = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  const clean = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/['’]/g, '');
  let catalog;
  function show() {
    list.replaceChildren();
    const q = clean(input.value.trim());
    if (!q) { status.textContent = ''; return; }
    const matches = catalog.filter(x => x.key.includes(q));
    const total = matches.length;
    status.textContent = fr ? (total ? total + (total === 1 ? ' résultat' : ' résultats') : 'Aucun résultat dans cette sélection.')
                            : (total ? total + (total === 1 ? ' result' : ' results') : 'No matches in this selection.');
    if (total > 30) status.textContent += fr ? ' · 30 premiers affichés' : ' · First 30 shown';
    for (const {date, artist, title, id} of matches.slice(0, 30)) {
      const row = document.createElement('li');
      const link = document.createElement('a');
      link.href = box.dataset.base + (date.length === 10 ? date.slice(5, 7) : 'nme-2013') + '/#' + id;
      link.textContent = artist + ' — ' + title + ' · ' + (date.length === 10 ? fmt.format(new Date(date)) : 'NME · ' + (date || '?'));
      row.append(link);
      list.append(row);
    }
  }
  const read = path => fetch('/data/' + path + '.json').then(res => {
    if (!res.ok) throw new Error('Calendar unavailable');
    return res.json();
  });
  Promise.all([read('album-anniversaries'),read('nme-2013')]).then(([rows,index]) => {
    const ids = new Set(rows.map(r => r[3]));
    rows.push(...index.filter(r => !ids.has(r[3])));
    catalog = rows.map(([date,artist,title,id]) => ({date,artist,title,id,key:clean(artist+' '+title+' '+date.slice(0,4))}));
    input.addEventListener('input',show);
    box.hidden = false;
    show();
  }).catch(() => { box.hidden = true; });
})();
