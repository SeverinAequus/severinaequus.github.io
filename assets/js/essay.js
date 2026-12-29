// The essay pages: the "Text width" slider, and "Back to", which closes the tab.
(function () {
  'use strict';

  //
  // Text width. The choice is kept in this browser and used on every essay.
  // The slider goes past the width of the screen on purpose.
  //
  const USUAL = 760;
  const root = document.documentElement;
  const control = document.querySelector('.essay-width');
  const slider = control.querySelector('input');
  const reset = control.querySelector('button');

  const picked = () => parseInt(root.style.getPropertyValue('--column'), 10) || 0;

  function show() {
    const width = picked() || USUAL;
    slider.max = Math.max(1200, Math.round(window.innerWidth * 0.15) * 10, width);
    slider.value = width;
    slider.setAttribute('aria-valuetext', width + ' pixels');
    reset.classList.toggle('off', !picked());
  }

  function pick(width) {
    if (width) root.style.setProperty('--column', width + 'px');
    else root.style.removeProperty('--column');
    try {
      if (width) localStorage.essayWidth = width;
      else localStorage.removeItem('essayWidth');
    } catch (_) { /* no storage: the choice lasts for this page */ }
    show();
  }

  slider.addEventListener('input', () => pick(+slider.value));
  reset.addEventListener('click', () => { pick(0); slider.focus(); });
  window.addEventListener('resize', show);
  show();
  control.hidden = false;

  //
  // Back to the list. A list page opened this tab: close it, and the list is
  // there as the reader left it. Anyone who came another way (a shared link, a
  // search) has no list behind this tab, so the link just goes there.
  //
  function listIsOpen(link) {
    try {
      return window.opener && !window.opener.closed &&
        window.opener.location.pathname === new URL(link.href).pathname;
    } catch (_) { return false; }  // that tab has moved on to another site
  }

  document.querySelectorAll('.essay-back').forEach(link => {
    link.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      if (!listIsOpen(link)) return;
      event.preventDefault();
      window.close();
    });
  });
})();
