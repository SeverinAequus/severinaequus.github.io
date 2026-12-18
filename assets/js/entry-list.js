// Browser-side behaviour for pages built with _layouts/list.html. The entries
// are already in the page; this adds the filter, the copy-link buttons, and
// Listen/Watch players for the .m4a/.mp4 files in the page's GitHub release.
// Players open right under the title, one at a time; #listen-<id> or
// #watch-<id> in the address opens one directly.
(function () {
  'use strict';

  const list = document.querySelector('.entry-list');
  if (!list) return;

  const entries = Array.from(list.querySelectorAll('.entry'));
  const empty = document.querySelector('.entry-empty');
  const input = document.getElementById('entry-filter-input');
  const status = document.querySelector('.entry-status');
  const noun = status ? status.dataset.noun : 'essays';

  //
  // Essays that moved to another page: send old #links there.
  //
  // data-moved is "<id>=<page> <id>=<page> …".
  if (list.dataset.moved && window.location.hash) {
    const id = window.location.hash.slice(1).replace(/^(listen|watch)-/, '');
    const moved = new Map(list.dataset.moved.trim().split(/\s+/).map(pair => pair.split('=')));
    if (moved.has(id)) {
      window.location.replace(moved.get(id) + window.location.hash);
      return;
    }
  }

  //
  // Title filter: every word typed must appear somewhere in the title.
  //
  const titles = new Map(entries.map(entry =>
    [entry, entry.querySelector('.entry-title').textContent.toLowerCase()]));

  function applyFilter() {
    const words = input ? input.value.toLowerCase().split(/\s+/).filter(Boolean) : [];
    let shown = 0;
    for (const entry of entries) {
      const match = words.every(word => titles.get(entry).includes(word));
      entry.hidden = !match;
      if (match) shown++;
    }
    if (empty) empty.hidden = shown !== 0;
    // Screen readers only (the line is visually hidden): announce how many
    // entries a search leaves. Nothing is shown on the page.
    if (status) status.textContent = words.length ? `${shown} of ${entries.length} ${noun}` : '';
  }
  if (input) input.addEventListener('input', applyFilter);

  //
  // Direct links (#slug): if the filter hides the entry, clear the filter.
  //
  function entryFromHash() {
    let id;
    try { id = decodeURIComponent(window.location.hash.slice(1)); } catch (_) { return null; }
    id = id.replace(/^(listen|watch)-/, '');
    const target = id && document.getElementById(id);
    return target && list.contains(target) ? target : null;
  }
  window.addEventListener('hashchange', () => {
    const target = entryFromHash();
    if (target && target.hidden && input) {
      input.value = '';
      applyFilter();
      target.scrollIntoView();
    }
  });

  //
  // Summaries on phones: folded away, and tapping a title that has one unfolds
  // it instead of opening the essay (Read still opens it). The first summary,
  // and the one a #link points to, start unfolded so readers see they exist.
  //
  const phone = window.matchMedia('(max-width: 600px)');
  const withSummary = entries.filter(entry => entry.classList.contains('has-summary'));
  if (withSummary.length) {
    list.classList.add('fold');
    const linked = entryFromHash();
    for (const entry of withSummary) {
      if (entry === withSummary[0] || entry === linked) entry.classList.add('unfolded');
    }
    function syncAria() {
      for (const entry of withSummary) {
        const title = entry.querySelector('.entry-title');
        if (phone.matches) {
          title.setAttribute('aria-expanded', String(entry.classList.contains('unfolded')));
          title.setAttribute('aria-controls', entry.id + '-summary');
        } else {
          title.removeAttribute('aria-expanded');
          title.removeAttribute('aria-controls');
        }
      }
    }
    syncAria();
    phone.addEventListener('change', syncAria);
    for (const entry of withSummary) {
      entry.querySelector('.entry-title').addEventListener('click', event => {
        if (!phone.matches) return;
        event.preventDefault();
        entry.classList.toggle('unfolded');
        syncAria();
      });
    }
  }

  //
  // Copy-link buttons.
  //
  const CHECK_ICON = '<svg viewBox="0 0 24 24" width="0.8em" height="0.8em" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>';
  for (const entry of entries) {
    const button = entry.querySelector('.entry-copy');
    if (!button) continue;
    const link = window.location.origin + window.location.pathname + '#' + entry.id;
    const copyIcon = button.innerHTML;
    button.hidden = false;
    button.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(link);
        button.innerHTML = CHECK_ICON;
        button.title = 'Link copied';
        setTimeout(() => { button.innerHTML = copyIcon; button.title = 'Copy link to this essay'; }, 1500);
      } catch (_) {
        window.prompt('Copy this link:', link);
      }
    });
  }

  //
  // Players.
  //
  const ICON_PLAY = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>';
  const ICON_PAUSE = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M7 5h4v14H7zM13 5h4v14h-4z" fill="currentColor"/></svg>';
  const ICON_CLOSE = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  const RATES = [1, 1.25, 1.5, 2];
  let rate = 1;
  let open = null; // { entry, kind, panel, media, button }

  function fmt(t) {
    t = Math.max(0, Math.floor(t || 0));
    const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = t % 60;
    const ss = (s < 10 ? '0' : '') + s;
    return h ? `${h}:${m < 10 ? '0' : ''}${m}:${ss}` : `${m}:${ss}`;
  }

  function el(tag, attrs, html) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
    if (html) node.innerHTML = html;
    return node;
  }

  function close(updateHash) {
    if (!open) return;
    try { open.media.pause(); } catch (_) {}
    open.media.removeAttribute('src');
    open.panel.remove();
    open.button.setAttribute('aria-expanded', 'false');
    open = null;
    if (updateHash) history.replaceState(null, '', window.location.pathname + window.location.search);
  }

  function audioPanel(title, src) {
    const panel = el('div', { class: 'player', role: 'group', 'aria-label': `Podcast: ${title}` });
    const audio = el('audio', { preload: 'metadata' });
    const play = el('button', { type: 'button', class: 'pbtn play', 'aria-label': 'Play' }, ICON_PLAY);
    const back = el('button', { type: 'button', class: 'pbtn', 'aria-label': 'Back 15 seconds' }, '&#8722;15');
    const cur = el('span', { class: 'ptime' }, '0:00');
    const seek = el('input', { class: 'seek', type: 'range', min: '0', max: '0', step: '1', value: '0', 'aria-label': 'Position in podcast' });
    const dur = el('span', { class: 'ptime' }, '--:--');
    const speed = el('button', { type: 'button', class: 'pbtn', 'aria-label': `Playback speed, now ${rate}×` }, `${rate}×`);
    const shut = el('button', { type: 'button', class: 'pbtn', 'aria-label': 'Close player' }, ICON_CLOSE);
    panel.append(audio, play, back, cur, seek, dur, speed, shut);

    let dragging = false;
    audio.addEventListener('loadedmetadata', () => {
      audio.playbackRate = rate;
      seek.max = String(Math.floor(audio.duration || 0));
      dur.textContent = fmt(audio.duration);
    });
    audio.addEventListener('timeupdate', () => {
      cur.textContent = fmt(audio.currentTime);
      if (!dragging) seek.value = String(Math.floor(audio.currentTime));
    });
    audio.addEventListener('play', () => { play.innerHTML = ICON_PAUSE; play.setAttribute('aria-label', 'Pause'); });
    const paused = () => { play.innerHTML = ICON_PLAY; play.setAttribute('aria-label', 'Play'); };
    audio.addEventListener('pause', paused);
    audio.addEventListener('ended', paused);
    play.addEventListener('click', () => { if (audio.paused) audio.play(); else audio.pause(); });
    back.addEventListener('click', () => { audio.currentTime = Math.max(0, audio.currentTime - 15); });
    seek.addEventListener('input', () => { dragging = true; cur.textContent = fmt(Number(seek.value)); });
    seek.addEventListener('change', () => { audio.currentTime = Number(seek.value); dragging = false; });
    speed.addEventListener('click', () => {
      rate = RATES[(RATES.indexOf(rate) + 1) % RATES.length];
      audio.playbackRate = rate;
      speed.textContent = `${rate}×`;
      speed.setAttribute('aria-label', `Playback speed, now ${rate}×`);
    });
    shut.addEventListener('click', () => { const b = open && open.button; close(true); if (b) b.focus(); });

    audio.src = src;
    return { panel, media: audio };
  }

  function videoPanel(title, src) {
    const panel = el('div', { class: 'vwrap' });
    const video = el('video', { controls: '', playsinline: '', preload: 'metadata', 'aria-label': `Video: ${title}` });
    video.src = src;
    panel.append(video);
    return { panel, media: video };
  }

  function toggle(entry, kind, src, button, fromHash) {
    const same = open && open.entry === entry && open.kind === kind;
    close(false);
    if (same) {
      history.replaceState(null, '', window.location.pathname + window.location.search);
      return;
    }
    const title = entry.querySelector('.entry-title').textContent;
    const made = kind === 'audio' ? audioPanel(title, src) : videoPanel(title, src);
    entry.append(made.panel);
    button.setAttribute('aria-expanded', 'true');
    open = { entry, kind, panel: made.panel, media: made.media, button };
    history.replaceState(null, '', `#${kind === 'audio' ? 'listen' : 'watch'}-${entry.id}`);
    // A deep link can't autoplay with sound in most browsers; a click can.
    if (!fromHash) {
      const p = made.media.play();
      if (p && p.catch) p.catch(() => {});
    }
  }

  //
  // Media from the release tagged with this page's release name.
  //
  const { repo, release } = list.dataset;
  if (!repo || !release) { applyFilter(); return; }

  applyFilter();
  fetch(`https://api.github.com/repos/${repo}/releases/tags/${encodeURIComponent(release)}`)
    .then(response => {
      if (response.status === 404) return null; // No release: no media.
      if (!response.ok) throw new Error(`GitHub API returned ${response.status}`);
      return response.json();
    })
    .then(data => {
      if (!data) return;
      const assets = new Map();
      for (const asset of data.assets) assets.set(asset.name.toLowerCase(), asset);

      for (const entry of entries) {
        const base = entry.dataset.base.toLowerCase();
        const actions = entry.querySelector('.entry-actions');
        const audio = assets.get(`${base}.m4a`);
        const video = assets.get(`${base}.mp4`);
        for (const [asset, kind, label] of [[audio, 'audio', 'Listen'], [video, 'video', 'Watch']]) {
          if (!asset) continue;
          const b = el('button', { type: 'button', class: 'mlink', 'aria-expanded': 'false' }, label);
          b.dataset.kind = kind;
          b.addEventListener('click', () => toggle(entry, kind, asset.browser_download_url, b, false));
          actions.append(b);
        }
      }

      // Open the player a #listen-/#watch- link asks for.
      const m = /^#(listen|watch)-(.+)$/.exec(window.location.hash);
      if (m) {
        const entry = entryFromHash();
        const kind = m[1] === 'watch' ? 'video' : 'audio';
        const button = entry && entry.querySelector(`.mlink[data-kind="${kind}"]`);
        if (button) {
          if (entry.hidden && input) { input.value = ''; applyFilter(); }
          const asset = assets.get(`${entry.dataset.base.toLowerCase()}.${kind === 'audio' ? 'm4a' : 'mp4'}`);
          toggle(entry, kind, asset.browser_download_url, button, true);
          entry.scrollIntoView({ block: 'start' });
        }
      }
    })
    .catch(error => {
      console.error(error);
      const note = el('p', { class: 'entry-media-error' });
      note.textContent = 'Listen and Watch could not be loaded right now. Try again later.';
      list.before(note);
    });
})();
