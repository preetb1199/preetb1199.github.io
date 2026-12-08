(function () {
  // 1. Mobile Navigation Drawer
  const toggle = document.querySelector('[data-menu-toggle]');
  const nav = document.querySelector('[data-nav]');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      const open = nav.classList.toggle('is-open');
      toggle.setAttribute('aria-expanded', String(open));
    });
    nav.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () {
        nav.classList.remove('is-open');
        toggle.setAttribute('aria-expanded', 'false');
      });
    });
  }

  // 2. Research Category Filter
  const filterButtons = document.querySelectorAll('[data-filter]');
  const filterCards = document.querySelectorAll('[data-category]');
  if (filterButtons.length && filterCards.length) {
    filterButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        const target = btn.getAttribute('data-filter');
        filterButtons.forEach(function (b) {
          b.classList.toggle('is-active', b === btn);
          b.setAttribute('aria-pressed', String(b === btn));
        });
        filterCards.forEach(function (card) {
          const cats = (card.getAttribute('data-category') || '').split(/\s+/);
          const show = target === 'all' || cats.includes(target);
          card.classList.toggle('is-hidden', !show);
        });
      });
    });
  }

  // 3. Copy BibTeX Buttons
  document.querySelectorAll('[data-copy-bib]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const wrap = btn.closest('.bib-wrap');
      const pre = wrap ? wrap.querySelector('pre') : null;
      if (!pre || !navigator.clipboard) return;
      navigator.clipboard.writeText(pre.textContent || '').then(function () {
        const orig = btn.textContent;
        btn.textContent = 'Copied!';
        setTimeout(function () { btn.textContent = orig; }, 1600);
      }).catch(function () {});
    });
  });

  // 4. Hydrate Live Google Scholar Stats (assets/scholar-stats.json)
  const needsScholar = document.querySelector('[data-scholar-citations]');
  if (needsScholar) {
    const path = document.documentElement.getAttribute('data-scholar-path') || '/assets/scholar-stats.json';
    fetch(path)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data) return;
        const fmt = function (n) { return typeof n === 'number' ? n.toLocaleString('en-US') : String(n); };
        document.querySelectorAll('[data-scholar-citations]').forEach(function (el) { el.textContent = fmt(data.citations_all); });
        document.querySelectorAll('[data-scholar-hindex]').forEach(function (el) { el.textContent = fmt(data.h_index_all); });
        document.querySelectorAll('[data-scholar-i10]').forEach(function (el) { el.textContent = fmt(data.i10_index_all); });
        document.querySelectorAll('[data-scholar-summary]').forEach(function (el) {
          el.textContent = 'h-index ' + fmt(data.h_index_all) + ' \u00b7 i10-index ' + fmt(data.i10_index_all);
        });
        if (data.updated_date) {
          document.querySelectorAll('[data-scholar-updated]').forEach(function (el) { el.textContent = data.updated_date; });
        }
      })
      .catch(function () {});
  }
})();
