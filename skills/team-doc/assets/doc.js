{
  const root = document.documentElement;
  const storeKey = 'team-doc:' + location.pathname + ':';
  const save = (k, v) => { try { localStorage.setItem(storeKey + k, v); } catch (e) {} };
  const load = k => { try { return localStorage.getItem(storeKey + k); } catch (e) { return null; } };
  const labels = {
    en: { copy: 'Copy', copied: 'Copied', selected: 'Selected: press ⌘C' },
    uk: { copy: 'Копіювати', copied: 'Скопійовано', selected: 'Виділено: натисніть ⌘C' },
  };
  const lang = () => (labels[root.lang] ? root.lang : 'en');

  // Language switch: present only in bilingual documents.
  const langButtons = [...document.querySelectorAll('[data-set-lang]')];
  const setLang = value => {
    root.lang = value;
    langButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.setLang === value)));
    document.querySelectorAll('button.copy').forEach(b => { b.textContent = labels[lang()].copy; });
    save('lang', value);
  };
  langButtons.forEach(b => b.addEventListener('click', () => setLang(b.dataset.setLang)));
  if (langButtons.length) { setLang(load('lang') || root.lang); }

  // Tabs: every [role=tablist] works on its own; the top .tabs list also writes the hash.
  const lists = [...document.querySelectorAll('[role="tablist"]')];
  const topList = document.querySelector('.tabs[role="tablist"]');
  const tabsOf = list => [...list.querySelectorAll('[role="tab"]')];
  const select = (tab, writeHash = true) => {
    const list = tab.closest('[role="tablist"]');
    tabsOf(list).forEach(other => {
      const on = other === tab;
      other.setAttribute('aria-selected', String(on));
      other.tabIndex = on ? 0 : -1;
      document.getElementById(other.getAttribute('aria-controls')).hidden = !on;
    });
    if (writeHash && list === topList) { try { history.replaceState(null, '', '#' + tab.getAttribute('aria-controls')); } catch (e) {} }
  };
  lists.forEach(list => tabsOf(list).forEach((tab, i, all) => {
    tab.addEventListener('click', () => select(tab));
    tab.addEventListener('keydown', e => {
      const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!step) { return; }
      const next = all[(i + step + all.length) % all.length];
      select(next); next.focus();
    });
  }));
  const tabFor = id => document.querySelector('[role="tab"][aria-controls="' + CSS.escape(id) + '"]');
  const reveal = el => {
    for (let p = el.closest('[role="tabpanel"]'); p; p = p.parentElement && p.parentElement.closest('[role="tabpanel"]')) {
      const t = tabFor(p.id); if (t) { select(t, false); }
    }
  };
  const openHash = () => {
    const id = decodeURIComponent(location.hash.slice(1));
    const el = id && document.getElementById(id);
    if (!el) { return; }
    const t = tabFor(id);
    if (t) { reveal(t); select(t, false); } else { reveal(el); el.scrollIntoView(); }
  };
  window.addEventListener('hashchange', openHash);
  openHash();
  document.querySelectorAll('[data-go]').forEach(link => link.addEventListener('click', () => {
    const el = document.getElementById(link.dataset.go);
    if (!el) { return; }
    reveal(el);
    const t = tabFor(el.id); if (t) { select(t); }
    el.scrollIntoView({ behavior: 'smooth' });
  }));

  // Copy: the value is the button's data-copy-from target, or the code/pre next to it.
  document.querySelectorAll('button.copy').forEach(btn => {
    btn.textContent = labels[lang()].copy;
    btn.addEventListener('click', async () => {
      const from = btn.dataset.copyFrom && document.getElementById(btn.dataset.copyFrom);
      const src = from || btn.parentElement.querySelector('pre, code');
      if (!src) { return; }
      const flash = text => { btn.textContent = text; setTimeout(() => { btn.textContent = labels[lang()].copy; }, 1600); };
      try { await navigator.clipboard.writeText(src.innerText.trim()); flash(labels[lang()].copied); }
      catch (e) { const r = document.createRange(); r.selectNodeContents(src); const s = getSelection(); s.removeAllRanges(); s.addRange(r); flash(labels[lang()].selected); }
    });
  });

  // Runbook roles: a pressed role card shows only the sections of that role; no pressed card shows all.
  const roleButtons = [...document.querySelectorAll('.who [data-role]')];
  const setRole = role => {
    roleButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.role === role)));
    document.querySelectorAll('section[data-role]').forEach(s => { s.hidden = !!role && !s.dataset.role.split(' ').includes(role); });
    save('role', role || '');
  };
  roleButtons.forEach(b => b.addEventListener('click', () => setRole(b.getAttribute('aria-pressed') === 'true' ? '' : b.dataset.role)));
  if (roleButtons.length) { setRole(load('role') || ''); }

  // Stacked tables: each cell gets its column name in each language for the phone layout.
  const headText = (th, l) => { const part = th.querySelector('[data-l="' + l + '"]'); return (part || th).textContent.trim(); };
  document.querySelectorAll('table.stack').forEach(t => {
    const head = [...t.querySelectorAll('thead th')];
    t.querySelectorAll('tbody tr:not(.more)').forEach(tr => [...tr.children].forEach((td, i) => {
      const th = head[i];
      td.dataset.labelEn = th ? headText(th, 'en') : '';
      td.dataset.labelUk = th ? headText(th, 'uk') : '';
    }));
  });

  // Catalogue: chips of one key combine with OR, different keys and the search combine with AND.
  // A row followed by tr.more opens that detail row on click or Enter.
  document.querySelectorAll('[data-catalogue]').forEach(box => {
    const table = box.querySelector('table.catalogue');
    const rows = [...table.tBodies[0].rows].filter(r => !r.classList.contains('more'));
    const chips = [...box.querySelectorAll('button.chip[data-key]')];
    const search = box.querySelector('input[type="search"]');
    const count = box.querySelector('.count');
    const detailOf = r => (r.nextElementSibling && r.nextElementSibling.classList.contains('more') ? r.nextElementSibling : null);
    const apply = () => {
      const active = {};
      chips.filter(c => c.getAttribute('aria-pressed') === 'true').forEach(c => { (active[c.dataset.key] = active[c.dataset.key] || []).push(c.dataset.value); });
      const q = search ? search.value.trim().toLowerCase() : '';
      let shown = 0;
      rows.forEach(r => {
        const byChips = Object.entries(active).every(([k, vals]) => vals.some(v => (r.dataset[k] || '').split(' ').includes(v)));
        const on = byChips && (!q || r.textContent.toLowerCase().includes(q));
        r.hidden = !on;
        const more = detailOf(r);
        if (more) { more.hidden = !on || !r.classList.contains('open'); }
        if (on) { shown += 1; }
      });
      if (count) { count.textContent = shown + ' / ' + rows.length; }
    };
    chips.forEach(c => {
      c.setAttribute('aria-pressed', c.getAttribute('aria-pressed') || 'false');
      c.addEventListener('click', () => { c.setAttribute('aria-pressed', String(c.getAttribute('aria-pressed') !== 'true')); apply(); });
    });
    if (search) { search.addEventListener('input', apply); }
    rows.forEach(r => {
      const more = detailOf(r);
      if (!more) { return; }
      r.classList.add('has-more');
      r.tabIndex = 0;
      r.setAttribute('aria-expanded', 'false');
      const toggle = () => {
        const open = r.classList.toggle('open');
        r.setAttribute('aria-expanded', String(open));
        more.hidden = !open;
      };
      r.addEventListener('click', e => { if (!e.target.closest('a, button')) { toggle(); } });
      r.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
    });
    apply();
  });
}
