/* Native navigation remains usable with JavaScript disabled. */
(() => {
  const menu = document.querySelector('.mobile-menu');
  if (!menu) return;
  const summary = menu.querySelector('summary');
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menu.open) {
      menu.open = false;
      summary.focus();
    }
  });
  document.addEventListener('click', (event) => {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  matchMedia('(min-width: 735px)').addEventListener('change', (event) => {
    if (event.matches) menu.open = false;
  });
})();

/* Open a historical case when its overview link or a deep link selects it. */
(() => {
  const overview = document.querySelector('.ace-demo-overview');
  if (!overview) return;
  function openCase(hash) {
    const target = document.getElementById(hash.slice(1));
    if (target && target.matches('details.ace-demo-case')) target.open = true;
  }
  overview.addEventListener('click', (event) => {
    const link = event.target.closest('a[href^="#demo-"]');
    if (link) openCase(link.hash);
  });
  window.addEventListener('hashchange', () => openCase(location.hash));
  openCase(location.hash);
})();
