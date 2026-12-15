// Paste into the console of the built page (served over http). Loads the same page in hidden
// frames at four widths and in each language, opens every tab and <details>, and lists elements
// that cross the right edge. Code blocks and .scroll tables may scroll and are skipped.
(async () => {
  const out = [];
  const langs = [...new Set([...document.querySelectorAll('[data-set-lang]')].map(b => b.dataset.setLang))];
  for (const vw of [320, 375, 768, 1280]) for (const lang of langs.length ? langs : [document.documentElement.lang]) {
    const f = document.createElement('iframe');
    f.style.cssText = `width:${vw}px;height:800px;border:0;position:absolute;left:-9999px`;
    f.src = location.pathname;
    document.body.appendChild(f);
    await new Promise(r => { f.onload = r; });
    const d = f.contentDocument;
    d.documentElement.lang = lang;
    const radio = d.getElementById('lang-' + lang); if (radio) { radio.checked = true; }
    d.querySelectorAll('[hidden]').forEach(e => { e.hidden = false; });
    d.querySelectorAll('details').forEach(e => { e.open = true; });
    await new Promise(r => setTimeout(r, 50));
    const W = d.documentElement.clientWidth;
    const bad = [...d.body.querySelectorAll('*')]
      .filter(e => { const r = e.getBoundingClientRect(); return r.width && r.right > W + 1 && !e.closest('pre,.scroll'); })
      .slice(0, 5).map(e => e.tagName.toLowerCase() + '.' + [...e.classList].join('.'));
    if (bad.length || d.documentElement.scrollWidth > W) { out.push(`${vw}px ${lang}: ${bad.join(' ')}`); }
    f.remove();
  }
  return out.join('\n') || 'no overflow';
})()
