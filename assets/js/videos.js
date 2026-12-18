// The Videos page: a click on a thumbnail puts the YouTube player in its
// place and starts it. Starting one video pauses any other that is playing.
(function () {
  'use strict';

  const players = [];

  function pauseOthers(current) {
    for (const f of players) {
      if (f !== current && f.contentWindow) {
        f.contentWindow.postMessage('{"event":"command","func":"pauseVideo","args":""}', 'https://www.youtube-nocookie.com');
      }
    }
  }

  document.querySelectorAll('button.video-poster').forEach(button => {
    button.addEventListener('click', () => {
      const frame = document.createElement('iframe');
      const params = new URLSearchParams({ autoplay: '1', rel: '0', enablejsapi: '1', origin: window.location.origin });
      frame.src = 'https://www.youtube-nocookie.com/embed/' + encodeURIComponent(button.dataset.id) + '?' + params;
      frame.title = button.dataset.title;
      frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      frame.allowFullscreen = true;
      frame.referrerPolicy = 'strict-origin-when-cross-origin';
      pauseOthers(frame);
      players.push(frame);
      button.replaceWith(frame);
      frame.focus();
    });
  });

  // Clicking into a player that is already loaded also pauses the rest.
  window.addEventListener('blur', () => {
    setTimeout(() => {
      const active = document.activeElement;
      if (active && players.includes(active)) pauseOthers(active);
    });
  });
})();
