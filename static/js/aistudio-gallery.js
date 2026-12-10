/* Native links are the no-JS fallback; dialog provides keyboard/focus handling. */
(() => {
  const dialog = document.querySelector('[data-aistudio-lightbox]');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  const picture = dialog.querySelector('[data-aistudio-lightbox-image]');
  const title = dialog.querySelector('[data-aistudio-lightbox-title]');
  let trigger = null;
  document.querySelectorAll('[data-aistudio-image]').forEach(link => {
    link.addEventListener('click', event => {
      if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      trigger = link;
      picture.src = link.href;
      picture.alt = link.dataset.imageAlt;
      title.textContent = link.dataset.imageTitle;
      dialog.showModal();
    });
  });
  const closeButton = dialog.querySelector('[data-aistudio-lightbox-close]');
  closeButton.addEventListener('click', () => dialog.close());
  // The close button is this viewer's only interactive control. Keep Tab on it
  // rather than allowing the browser toolbar to take focus while the viewer is open.
  dialog.addEventListener('keydown', event => {
    if (event.key === 'Tab') {
      event.preventDefault();
      closeButton.focus();
    }
  });
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const bounds = dialog.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
  });
  dialog.addEventListener('close', () => {
    if (trigger?.isConnected) trigger.focus({preventScroll: true});
  });
})();
