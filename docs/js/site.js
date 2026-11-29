(function () {
  // Mobile nav
  var toggle = document.querySelector('.nav-toggle');
  var nav = document.getElementById('nav');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // Hero video: respect reduced motion + pause button
  var hv = document.getElementById('hero-video');
  var vt = document.querySelector('.vtoggle');
  if (hv && vt) {
    var playIcon = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z"/></svg>';
    var pauseIcon = vt.innerHTML;
    function setPaused(p) {
      if (p) { hv.pause(); vt.innerHTML = playIcon; vt.setAttribute('aria-label', 'Play background video'); vt.setAttribute('aria-pressed', 'true'); }
      else { hv.play().catch(function () {}); vt.innerHTML = pauseIcon; vt.setAttribute('aria-label', 'Pause background video'); vt.setAttribute('aria-pressed', 'false'); }
    }
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) setPaused(true);
    vt.addEventListener('click', function () { setPaused(!hv.paused); });
  }

  // Highlight today's hours
  var dayIdx = (new Date().getDay() + 6) % 7; // Mon=0
  document.querySelectorAll('[data-day="' + dayIdx + '"]').forEach(function (el) { el.classList.add('today'); });

  // Menu dietary filters
  var chips = document.querySelectorAll('.chip[data-filter]');
  if (chips.length) {
    var active = {};
    var status = document.getElementById('filter-status');
    chips.forEach(function (chip) {
      chip.addEventListener('click', function () {
        var f = chip.dataset.filter;
        active[f] = !active[f];
        chip.setAttribute('aria-pressed', active[f] ? 'true' : 'false');
        var shown = 0, total = 0;
        document.querySelectorAll('.item').forEach(function (item) {
          total++;
          var tags = (item.dataset.tags || '').split(' ');
          var ok = Object.keys(active).every(function (k) {
            if (!active[k]) return true;
            if (k === 'gf') return tags.indexOf('GF') > -1 || tags.indexOf('GFO') > -1;
            return tags.indexOf(k) === -1; // "no-X" filters: hide items containing allergen
          });
          item.hidden = !ok;
          if (ok) shown++;
        });
        document.querySelectorAll('.menu-section').forEach(function (sec) {
          sec.hidden = !sec.querySelector('.item:not([hidden])');
        });
        if (status) status.textContent = 'Showing ' + shown + ' of ' + total + ' items';
      });
    });
  }

  // ---------- FAQ chat ----------
  var dataEl = document.getElementById('ls-chat-data');
  if (!dataEl) return;
  var D = JSON.parse(dataEl.textContent);
  var fab = document.querySelector('.chat-fab');
  var box = document.getElementById('chat');
  var log = box.querySelector('.chat-log');
  var form = box.querySelector('.chat-form');
  var input = form.querySelector('input');
  var started = false;

  function linkFor(l) {
    if (!l) return null;
    var href = l[1] === 'BOOK' ? D.book : l[1] === 'HIRE' ? D.hire : l[1] === 'EVENTS' ? D.events : l[1] === 'MAPS' ? D.maps : l[1];
    if (href.charAt(0) === '/') href = (D.base || '') + href;
    return { text: l[0], href: href };
  }
  function say(text, who, link) {
    var m = document.createElement('div');
    m.className = 'msg ' + (who || 'bot');
    var p = document.createElement('div');
    p.textContent = text;
    m.appendChild(p);
    if (link) {
      var a = document.createElement('a');
      a.className = 'btn btn-pink';
      a.href = link.href;
      a.textContent = link.text;
      if (/^https?:/.test(link.href)) { a.target = '_blank'; a.rel = 'noopener'; }
      m.appendChild(a);
    }
    log.appendChild(m);
    log.scrollTop = log.scrollHeight;
  }
  function toMin(t) { var p = t.split(':'); return (+p[0]) * 60 + (+p[1]); }
  function openNow() {
    var now = new Date(new Date().toLocaleString('en-US', { timeZone: 'Europe/London' }));
    var mins = now.getHours() * 60 + now.getMinutes();
    var d = (now.getDay() + 6) % 7;
    var today = D.hours[d], yest = D.hours[(d + 6) % 7];
    var yClose = toMin(yest.close), yOpen = toMin(yest.open);
    if (yClose <= yOpen && mins < yClose) return 'Yes, we’re open right now until ' + yest.close + '.';
    var o = toMin(today.open), c = toMin(today.close);
    if (mins >= o && (c <= o || mins < c)) return 'Yes, we’re open now! Today we’re open until ' + (today.close === '00:00' ? 'midnight' : today.close) + '.';
    if (mins < o) return 'Not just yet. We open today at ' + today.open + ' and close at ' + (today.close === '00:00' ? 'midnight' : today.close) + '.';
    var tm = D.hours[(d + 1) % 7];
    return 'We’re closed for the night. Tomorrow (' + tm.label + ') we open at ' + tm.open + '.';
  }
  function norm(s) { return s.toLowerCase().replace(/[’']/g, "'").replace(/[^a-z0-9' ]+/g, ' '); }
  function answer(q) {
    var n = ' ' + norm(q) + ' ';
    if (/\b(open (now|today|tonight)|are you open|is it open|open right now)\b/.test(n)) {
      return say(openNow(), 'bot', { text: 'Book a table', href: D.book });
    }
    var best = null, bestScore = 0;
    D.faq.forEach(function (f) {
      var s = 0;
      f.k.forEach(function (k) { if (n.indexOf(' ' + k) > -1 || n.indexOf(k + ' ') > -1) s += k.length > 4 ? 2 : 1; });
      if (s > bestScore) { bestScore = s; best = f; }
    });
    // dish search
    var words = norm(q).split(' ').filter(function (w) { return w.length > 3; });
    var hits = D.dishes.filter(function (d) {
      var name = norm(d.n);
      return words.some(function (w) { return name.indexOf(w) > -1; });
    });
    if (hits.length && bestScore < 2) {
      var h = hits[0];
      var more = hits.length > 1 ? ' We’ve also got ' + hits.slice(1, 4).map(function (x) { return x.n; }).join(', ') + '.' : '';
      return say('Yes! ' + h.n + (h.p ? ' (£' + h.p + ')' : '') + ' is on our ' + h.m + ' menu.' + more, 'bot', { text: 'See the ' + h.m + ' menu', href: (D.base || '') + '/menu/' + h.s + '/' });
    }
    if (best && bestScore > 0) return say(best.a, 'bot', linkFor(best.link));
    say('Hmm, I’m not sure about that one. Drop us a line at ' + D.email + ' or call ' + D.phone + ' and a human will help.', 'bot', { text: 'Email us', href: 'mailto:' + D.email });
  }
  function start() {
    if (started) return; started = true;
    say('Ahoy! I’m the Love Shack helper. Ask me about bookings, hours, dogs, allergies, the menu, parties, anything.');
  }
  function openChat() { box.hidden = false; fab.setAttribute('aria-expanded', 'true'); start(); input.focus(); }
  function closeChat() { box.hidden = true; fab.setAttribute('aria-expanded', 'false'); fab.focus(); }
  fab.addEventListener('click', function () { box.hidden ? openChat() : closeChat(); });
  box.querySelector('.chat-close').addEventListener('click', closeChat);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !box.hidden) closeChat(); });
  box.querySelectorAll('.chips button').forEach(function (b) {
    b.addEventListener('click', function () { say(b.textContent, 'me'); answer(b.dataset.q || b.textContent); });
  });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var q = input.value.trim(); if (!q) return;
    say(q, 'me'); input.value = '';
    setTimeout(function () { answer(q); }, 250);
  });
})();
