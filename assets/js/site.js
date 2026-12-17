// Behaviour shared by every page:
// - page transition: following a link to another page of this site fades the
//   page to black (1s); the new page lifts out of black (1.5s, in site.css)
// - the candle on the home page
// - the unicorn on the Relationship page tires after five minutes
(function () {
  'use strict';

  //
  // Page transition.
  //
  const veil = document.querySelector('.veil');
  const quick = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let leaving = false;

  function isPageLink(a) {
    if (a.target && a.target !== '_self') return false;
    if (a.hasAttribute('download')) return false;
    let url;
    try { url = new URL(a.href, window.location.href); } catch (_) { return false; }
    if (url.origin !== window.location.origin) return false;
    // A link to a spot on this same page just scrolls.
    if (url.pathname === window.location.pathname && url.search === window.location.search) return false;
    // Only pages: paths ending in / or .html, not PDFs, text files or media.
    return /(\/|\.html)$/.test(url.pathname);
  }

  document.addEventListener('click', event => {
    if (!veil || leaving || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const a = event.target.closest && event.target.closest('a[href]');
    if (!a || !isPageLink(a)) return;
    event.preventDefault();
    leaving = true;
    veil.classList.add('down');
    setTimeout(() => { window.location.href = a.href; }, quick ? 200 : 1000);
  });

  // The back button can restore a page that was left black.
  window.addEventListener('pageshow', event => {
    if (!event.persisted || !veil) return;
    leaving = false;
    veil.classList.remove('down');
  });

  //
  // The candle.
  //
  const libri = document.querySelector('.libri');
  const candle = document.querySelector('.candle-btn');
  const hint = document.querySelector('.candle-hint');
  if (libri && candle) {
    candle.addEventListener('click', () => {
      const lit = libri.classList.toggle('snuffed') === false;
      candle.setAttribute('aria-pressed', String(lit));
      const label = lit ? 'Snuff the candle' : 'Light the candle';
      candle.setAttribute('aria-label', label);
      if (candle.title) candle.title = label;
      if (hint) hint.textContent = lit ? 'Snuff the candle' : 'Light it again';
    });
  }

  //
  // The unicorn.
  //
  const unicorn = document.querySelector('.uni-run');
  if (unicorn) setTimeout(() => unicorn.classList.add('tired'), 5 * 60 * 1000);
})();
