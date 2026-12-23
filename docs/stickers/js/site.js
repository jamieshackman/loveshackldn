(function () {
  document.documentElement.classList.add('js');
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

  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Giant titles: fit to the container width (Knead-style)
  function fit() {
    document.querySelectorAll('[data-fit]').forEach(function (h) {
      var cs = getComputedStyle(h.parentElement);
      var w = h.parentElement.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      h.classList.remove('wrap-ok');
      h.style.display = 'inline-block'; h.style.fontSize = '100px';
      var nat = Math.max(h.getBoundingClientRect().width, h.scrollWidth) || 1;
      h.style.display = '';
      var size = Math.min(100 * w / nat * 0.99, 320);
      if (size < 60 && !h.classList.contains('foot-word')) {
        h.classList.add('wrap-ok');
        var words = h.textContent.trim().split(/\s+/), longest = 1, probe = document.createElement('span');
        probe.style.cssText = 'position:absolute;visibility:hidden;white-space:nowrap;font:inherit;font-size:100px;text-transform:uppercase';
        h.appendChild(probe);
        words.forEach(function (wd) { probe.textContent = wd; longest = Math.max(longest, probe.getBoundingClientRect().width); });
        h.removeChild(probe);
        size = Math.min(100 * w / longest * 0.98, 140);
      }
      h.style.fontSize = size + 'px';
    });
  }
  fit();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
  window.addEventListener('resize', fit);

  // Scroll reveals
  var rvSel = '.section h2, .section-head, .grid > *, .strip figure, .panel, .feature > *, .ed, .prose > *, .side > *';
  var rvEls = document.querySelectorAll(rvSel);
  rvEls.forEach(function (el) {
    if (el.closest('.vhero') || el.closest('.chat')) return;
    el.setAttribute('data-rv', '');
    var sibs = el.parentElement ? Array.prototype.indexOf.call(el.parentElement.children, el) : 0;
    el.style.setProperty('--d', Math.min(sibs % 6, 5) * 0.08 + 's');
  });
  // Anything already on screen shows straight away; only content below the fold animates
  document.querySelectorAll('[data-rv]').forEach(function (el) {
    if (el.getBoundingClientRect().top < window.innerHeight * 0.92) el.classList.add('in');
  });
  // Failsafe: never leave content hidden (anchor jumps, print, previews)
  setTimeout(function () { document.querySelectorAll('[data-rv]:not(.in)').forEach(function (el) { el.classList.add('in'); }); }, 2500);
  window.addEventListener('beforeprint', function () { document.querySelectorAll('[data-rv]').forEach(function (el) { el.classList.add('in'); }); });
  if ('IntersectionObserver' in window && !reduce) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    document.querySelectorAll('[data-rv]').forEach(function (el) { io.observe(el); });
  } else {
    document.querySelectorAll('[data-rv]').forEach(function (el) { el.classList.add('in'); });
  }

  // Count-up numbers
  var counters = document.querySelectorAll('[data-count]');
  if (counters.length && 'IntersectionObserver' in window && !reduce) {
    var cio = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return; cio.unobserve(e.target);
        var el = e.target, end = +el.dataset.count, t0 = null;
        function step(t) { if (!t0) t0 = t; var p = Math.min((t - t0) / 1400, 1); p = 1 - Math.pow(1 - p, 3);
          var dp = (el.dataset.count.split('.')[1] || '').length; el.textContent = (el.dataset.prefix || '') + (end * p).toFixed(dp) + (el.dataset.suffix || ''); if (p < 1) requestAnimationFrame(step); }
        requestAnimationFrame(step);
      });
    }, { threshold: 0.6 });
    counters.forEach(function (c) { cio.observe(c); });
  }

  // Parallax photos + header behaviour
  var header = document.querySelector('.site-header');
  var pars = Array.prototype.slice.call(document.querySelectorAll('[data-par]'));
  document.querySelectorAll('.ph:not([data-par]) img').forEach(function () {});
  var lastY = window.scrollY, ticking = false;
  function onScroll() {
    var y = window.scrollY, vh = window.innerHeight;
    if (header) {
      header.classList.toggle('scrolled', y > 40);
      header.classList.toggle('hide', y > 400 && y > lastY && !document.getElementById('nav').classList.contains('open'));
    }
    lastY = y;
    if (!reduce) pars.forEach(function (el) {
      var r = el.getBoundingClientRect();
      if (r.bottom < -100 || r.top > vh + 100) return;
      var c = (r.top + r.height / 2 - vh / 2);
      var img = el.querySelector('img');
      if (img) img.style.transform = 'translate3d(0,' + (c * parseFloat(el.dataset.par) - r.height * 0.09) + 'px,0)';
    });
    ticking = false;
  }
  window.addEventListener('scroll', function () { if (!ticking) { requestAnimationFrame(onScroll); ticking = true; } }, { passive: true });
  onScroll();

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

// Open-now badge in the header (Europe/London time, from the hours data)
(function () {
  var el = document.getElementById('open-badge'), src = document.getElementById('ls-chat-data');
  if (!el || !src) return;
  try {
    var D = JSON.parse(src.textContent), H = D.hours;
    var parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(new Date());
    var get = function (t) { return (parts.filter(function (p) { return p.type === t; })[0] || {}).value; };
    var days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], d = days.indexOf(get('weekday'));
    var mins = (+get('hour') % 24) * 60 + (+get('minute'));
    var toMin = function (s) { var a = s.split(':'); return +a[0] * 60 + +a[1]; };
    var nice = function (s) { return s === '00:00' ? 'midnight' : s; };
    var t = H[d], y = H[(d + 6) % 7], o = toMin(t.open), c = toMin(t.close), yc = toMin(y.close), yo = toMin(y.open);
    var txt, open = false;
    if (yc < yo && mins < yc) { open = true; txt = 'Open now · till ' + nice(y.close); }
    else if (mins >= o && (c <= o || mins < c)) { open = true; txt = 'Open now · till ' + nice(t.close); }
    else if (mins < o) { txt = 'Opens ' + t.open + ' today'; }
    else { var n = H[(d + 1) % 7]; txt = 'Opens ' + n.open + ' tomorrow'; }
    el.textContent = txt; el.classList.toggle('is-open', open); el.hidden = false;
  } catch (e) {}
})();

// Announcement bar
(function () {
  var a = document.getElementById('announce'); if (!a) return;
  try { var sw = a.getAttribute('data-swap-after'); if (sw && new Date() >= new Date(sw + 'T00:00:00')) { var l = a.querySelector('a'); l.textContent = a.getAttribute('data-swap-text'); l.href = a.getAttribute('data-swap-href'); } } catch (e) {}
  try { if (localStorage.getItem('ls_announce_x') === a.textContent.trim().slice(0, 40)) a.hidden = true; } catch (e) {}
  var b = a.querySelector('[data-close-announce]');
  if (b) b.addEventListener('click', function () { a.hidden = true; try { localStorage.setItem('ls_announce_x', a.textContent.trim().slice(0, 40)); } catch (e) {} });
})();

// Cookie consent + analytics (GA4, Meta pixel) + conversion events
(function () {
  var cfgEl = document.getElementById('ls-config'), cfg = {};
  try { cfg = JSON.parse(cfgEl.textContent); } catch (e) {}
  var box = document.getElementById('consent');
  var has = cfg.ga4 || cfg.pixel;
  var get = function () { try { return localStorage.getItem('ls_consent'); } catch (e) { return null; } };
  var set = function (v) { try { localStorage.setItem('ls_consent', v); } catch (e) {} };
  var loaded = false;
  function load() {
    if (loaded) return; loaded = true;
    if (cfg.ga4) {
      var s = document.createElement('script'); s.async = true; s.src = 'https://www.googletagmanager.com/gtag/js?id=' + cfg.ga4; document.head.appendChild(s);
      window.dataLayer = window.dataLayer || []; window.gtag = function () { dataLayer.push(arguments); };
      gtag('js', new Date()); gtag('config', cfg.ga4, { anonymize_ip: true });
    }
    if (cfg.pixel) {
      !function (f, b, e, v, n, t, s) { if (f.fbq) return; n = f.fbq = function () { n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments); }; if (!f._fbq) f._fbq = n; n.push = n; n.loaded = !0; n.version = '2.0'; n.queue = []; t = b.createElement(e); t.async = !0; t.src = v; s = b.getElementsByTagName(e)[0]; s.parentNode.insertBefore(t, s); }(window, document, 'script', 'https://connect.facebook.net/en_US/fbevents.js');
      fbq('init', cfg.pixel); fbq('track', 'PageView');
    }
  }
  window.lsTrack = function (name, params) {
    if (!loaded) return;
    try { if (window.gtag) gtag('event', name, params || {}); } catch (e) {}
    try {
      if (window.fbq) {
        var map = { book_click: 'Lead', book_opentable: 'Lead', event_enquiry: 'Lead', xmas_enquiry: 'Lead', group_enquiry: 'Lead', newsletter_signup: 'CompleteRegistration', voucher_click: 'InitiateCheckout' };
        if (map[name]) fbq('track', map[name], params || {}); else fbq('trackCustom', name, params || {});
      }
    } catch (e) {}
  };
  if (has) {
    var c = get();
    if (c === 'yes') load(); else if (c !== 'no' && box) box.hidden = false;
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-consent]');
    if (t) { var v = t.getAttribute('data-consent'); set(v); box.hidden = true; if (v === 'yes') load(); return; }
    if (e.target.closest('[data-cookie-settings]')) { if (box) box.hidden = false; return; }
    var a = e.target.closest('a[href]'); if (!a) return;
    var h = a.getAttribute('href') || '', tag = a.getAttribute('data-track');
    if (tag) lsTrack(tag);
    else if (/opentable\./.test(h)) lsTrack('book_opentable');
    else if (/\/book\/?$/.test(h)) lsTrack('book_click', { location: location.pathname });
    else if (/mylightspeed\.app\/giftcard/.test(h)) lsTrack('voucher_click');
    else if (/events\.loveshackldn\.com/.test(h)) lsTrack('event_enquiry', { link: h });
    else if (/^tel:/.test(h)) lsTrack('call_click');
    else if (/^mailto:/.test(h)) lsTrack('email_click');
  });
  document.addEventListener('submit', function (e) {
    var f = e.target, n = f.getAttribute('data-track-form') || (f.getAttribute('name') === 'group-booking' ? 'group_enquiry' : 'form_submit_' + (f.getAttribute('name') || ''));
    lsTrack(n);
  });
})();

// Gift voucher pop-up: once every 14 days, after 15s or half a page of scrolling, never over the cookie banner
(function () {
  var box = document.getElementById('vpop');
  if (!box) return;
  if (/gift-vouchers|\/book\/|\/privacy\//.test(location.pathname)) return;
  var KEY = 'ls_vpop', DAYS = 14;
  try { var last = +localStorage.getItem(KEY); if (last && Date.now() - last < DAYS * 864e5) return; } catch (e) {}
  var shown = false, lastFocus;
  function show() {
    if (shown) return;
    var c = document.getElementById('consent');
    if (c && !c.hidden) { setTimeout(show, 4000); return; }
    shown = true; lastFocus = document.activeElement;
    box.hidden = false; requestAnimationFrame(function () { box.classList.add('on'); });
    try { localStorage.setItem(KEY, String(Date.now())); } catch (e) {}
    var x = box.querySelector('.vpop-x'); if (x) x.focus();
    window.removeEventListener('scroll', onScroll);
  }
  function hide() {
    box.classList.remove('on');
    setTimeout(function () { box.hidden = true; }, 250);
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  function onScroll() {
    var h = document.documentElement;
    if ((h.scrollTop + innerHeight) / h.scrollHeight > 0.5) show();
  }
  setTimeout(show, 15000);
  window.addEventListener('scroll', onScroll, { passive: true });
  box.addEventListener('click', function (e) {
    if (e.target === box || e.target.closest('[data-vpop-close]')) {
      if (e.target.closest('a')) { box.hidden = true; return; }
      hide();
    }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !box.hidden) hide(); });
})();
