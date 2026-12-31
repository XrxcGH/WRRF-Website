/* ==========================================================================
   Western Region Robotics Forum: site behaviour (one file, vanilla, no dependencies)

   Progressive enhancement only: every page reads and works with this file missing.
   Loaded with `defer`. Strict Content-Security-Policy safe: no inline handlers, no eval,
   same-origin fetch only. Colours come from the stylesheet tokens, never from literals here.

   Each feature is a small module registered with feature(name, init). A module does nothing
   when its elements are absent, and a failure in one module never stops the others.
   Markup hooks are listed in /styleguide ("Script hooks").
   ========================================================================== */
(function () {
  'use strict';

  var win = window;
  var doc = document;
  var root = doc.documentElement;
  root.classList.add('js');

  /* ---------------------------------------------------------------- helpers */
  var reduceQuery = win.matchMedia ? win.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  function calm() { return !!reduceQuery.matches; }
  /* 68.75em is 1100px at a 16px browser font size: the same em breakpoint as the header CSS, so both switch together */
  var desktopNav = win.matchMedia ? win.matchMedia('(min-width: 68.75em)') : { matches: true };

  function $(sel, ctx) { return (ctx || doc).querySelector(sel); }
  function $$(sel, ctx) { return Array.prototype.slice.call((ctx || doc).querySelectorAll(sel)); }
  function el(tag, attrs, children) {
    var node = doc.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === 'class') node.className = v;
      else if (k === 'text') node.textContent = v;
      else if (k === 'hidden') node.hidden = !!v;
      else node.setAttribute(k, v === true ? '' : v);
    });
    (children || []).forEach(function (c) { if (c) node.appendChild(typeof c === 'string' ? doc.createTextNode(c) : c); });
    return node;
  }
  function report(name, err) {
    if (win.console && console.error) console.error('[wrrf] ' + name + ':', err);
  }
  /* wraps a handler so an exception is logged and never breaks other listeners */
  function safe(name, fn) {
    return function () {
      try { return fn.apply(this, arguments); } catch (err) { report(name, err); }
    };
  }
  function on(target, type, handler, opts) {
    if (target) target.addEventListener(type, safe(type, handler), opts || false);
  }
  function clamp(n, min, max) { return Math.max(min, Math.min(max, n)); }
  /* Change the words of an element by rewriting its text node, never by replacing it. A node that is added or removed
     makes the browser test the :has() rules of everything above it again, which on this site can restyle a large part
     of the page (measured: about 10 ms for one textContent assignment against 0.1 ms for this). Used wherever text
     changes while something moves: the countdown, the counting statistics, the live counters. */
  function setText(node, text) {
    var first = node.firstChild;
    text = String(text);
    if (first && first.nodeType === 3 && !first.nextSibling) { if (first.nodeValue !== text) first.nodeValue = text; }
    else node.textContent = text;
  }
  /* changes the layout while `node` stays where it is on the screen: WebKit scrolls along when the content above it
     shrinks for a moment, and does not come back */
  function keepPlace(node, change) {
    var top = node && node.getBoundingClientRect().top;
    change();
    var moved = node && win.scrollY ? Math.round(node.getBoundingClientRect().top - top) : 0;
    if (moved) win.scrollBy({ top: moved, behavior: 'instant' });
  }
  function debounce(fn, ms) {
    var t;
    return function () { var a = arguments, self = this; clearTimeout(t); t = setTimeout(function () { fn.apply(self, a); }, ms); };
  }
  function rafThrottle(fn) {
    var queued = false;
    return function () {
      if (queued) return;
      queued = true;
      win.requestAnimationFrame(function () { queued = false; fn(); });
    };
  }
  var uidCounter = 0;
  function uid(prefix) { uidCounter += 1; return (prefix || 'wrrf') + '-' + uidCounter; }
  function focusables(ctx) {
    return $$('a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])', ctx)
      .filter(function (n) { return (n.offsetParent !== null && win.getComputedStyle(n).visibility !== 'hidden') || n === doc.activeElement; });
  }
  /* staff-editable interface strings, printed by layout.html as JSON in <body data-ui> */
  var UI = {};
  try { UI = JSON.parse(doc.body.getAttribute('data-ui') || '{}') || {}; } catch (err) { UI = {}; }
  function t(key, fallback) { return (UI && typeof UI[key] === 'string' && UI[key]) || fallback || ''; }
  function fill(text, values) {
    return String(text).replace(/\{(\w+)\}/g, function (m, k) { return values[k] !== undefined ? values[k] : m; });
  }
  var ICONS = {
    close: 'M6 6l12 12M18 6 6 18',
    check: 'M5 12.5l4.5 4.5L19 7.5',
    arrow: 'M4 12h15M13 6l6 6-6 6',
    up: 'M12 19V6M6 11l6-6 6 6',
    eye: 'M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
    eyeOff: 'M4 4l16 16M10 6a9 9 0 0 1 2-.5c6 0 9.5 6.5 9.5 6.5a16 16 0 0 1-2.6 3.4M6.3 7.6A15.6 15.6 0 0 0 2.5 12S6 18.5 12 18.500a9 9 0 0 0 3.4-.7',
    page: 'M7 3h7l5 5v13H7zM14 3v5h5',
    event: 'M4 6h16v15H4zM4 10h16M8 3v4M16 3v4',
    person: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0',
    document: 'M12 4v11M7 11l5 5 5-5M5 20h14',
    other: 'M11 17.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM16 16l4.5 4.5'
  };
  function icon(name, size) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = doc.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('width', size || 20);
    svg.setAttribute('height', size || 20);
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '2');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var path = doc.createElementNS(ns, 'path');
    path.setAttribute('d', ICONS[name] || ICONS.other);
    svg.appendChild(path);
    return svg;
  }
  function token(name) { return win.getComputedStyle(root).getPropertyValue(name).trim(); }

  var features = [];
  function feature(name, init) { features.push([name, init]); }

  /* ---------------------------------------------------------------- toasts
     toast('Saved', 'success'); kinds: success, error, info. Errors stay until closed. */
  var toastRegion = null;
  function toast(message, kind, opts) {
    opts = opts || {};
    kind = kind === 'success' || kind === 'error' ? kind : 'info';
    if (!toastRegion) {
      toastRegion = el('div', { 'class': 'toast-region', 'aria-live': 'off' });
      /* toasts stack above the back-to-top button wherever it rests (the chrome module keeps this value current) */
      toastRegion.style.setProperty('--btt-lift', bttLift + 'px');
      doc.body.appendChild(toastRegion);
    }
    var ms = opts.duration !== undefined ? opts.duration : (kind === 'error' ? 0 : 6500);
    var text = el('div', { 'class': 'toast-text' });
    if (message && message.nodeType) text.appendChild(message); else text.textContent = String(message || '');
    if (opts.action && opts.action.label) {
      var act = el('button', { type: 'button', 'class': 'linklike', text: opts.action.label });
      on(act, 'click', function () { opts.action.run(); dismiss(); });
      text.appendChild(doc.createTextNode(' '));
      text.appendChild(act);
    }
    var close = el('button', { type: 'button', 'class': 'toast-close', 'aria-label': t('close', 'Close') }, [icon('close', 18)]);
    var node = el('div', { 'class': 'toast toast--' + kind, role: kind === 'error' ? 'alert' : 'status' },
      [el('span', { 'class': 'toast-icon', 'aria-hidden': 'true' }), text, close]);
    var timer = null, started = 0, remaining = ms;
    function dismiss() {
      clearTimeout(timer);
      if (!node.parentNode) return;
      if (opts.returnFocus && node.contains(doc.activeElement)) opts.returnFocus.focus();
      node.classList.add('is-leaving');
      setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, calm() ? 0 : 260);
    }
    function start() {
      if (!remaining || node.contains(doc.activeElement)) return;      /* never leave while it holds focus */
      started = Date.now();
      node.classList.remove('is-paused');
      timer = setTimeout(dismiss, remaining);
    }
    function pause() {
      if (!remaining || !started) return;
      clearTimeout(timer);
      remaining = Math.max(800, remaining - (Date.now() - started));
      started = 0;
      node.classList.add('is-paused');
    }
    if (ms) {
      node.style.setProperty('--toast-ms', ms + 'ms');
      node.appendChild(el('span', { 'class': 'toast-progress', 'aria-hidden': 'true' }));
      on(node, 'mouseenter', pause);
      on(node, 'mouseleave', start);
      on(node, 'focusin', pause);
      on(node, 'focusout', start);
    }
    on(close, 'click', dismiss);
    on(node, 'keydown', function (e) { if (e.key === 'Escape') dismiss(); });
    toastRegion.appendChild(node);
    start();
    return { dismiss: dismiss, node: node };
  }

  /* Firefox works out the @container steps in ch with the stand-in font and keeps them when Barlow arrives, so a first
     visit gets another layout than the next. No containers for one layout makes it work them out again. First of all
     features: the others measure the page when the fonts are ready. */
  feature('font-steps', function () {
    if (!doc.fonts || !win.CSS || !CSS.supports('-moz-orient', 'inline')) return;      /* only Firefox knows this one */
    doc.fonts.ready.then(safe('font-steps', function () {
      keepPlace(doc.elementFromPoint(win.innerWidth / 2, win.innerHeight / 2), function () {
        root.classList.add('is-restepping');
        void root.offsetHeight;
        root.classList.remove('is-restepping');
      });
    }));
  });

  feature('flash-toasts', function () {
    var wraps = $$('[data-flash-wrap]');
    /* a page that shows the success message itself (form sent state) needs no second copy as a toast */
    var covered = !!$('[data-covers-flash]');
    /* a page that lists what went wrong in its own error summary needs no error toast on top of it (the toast
       stays until closed and sat over the summary's text) */
    var summarized = !!$('main .error-summary:not([data-generated])');
    $$('[data-toast]').forEach(function (flash) {
      var kind = flash.getAttribute('data-toast') || (flash.className.match(/flash-(success|error|info)/) || [])[1] || 'info';
      if (!(covered && kind === 'success') && !(summarized && kind === 'error')) toast(flash.textContent.trim(), kind);
      flash.hidden = true;
    });
    wraps.forEach(function (w) { if (!$('[data-toast]:not([hidden])', w)) w.hidden = true; });
  });

  /* move keyboard and screen reader focus to the element that reports the result of what the visitor just did.
     The focus waits until every other feature has set the page up (tabs close their extra panels, which moves
     everything below them), so the scroll that comes with it lands on the final layout. */
  feature('focus-on-load', function () {
    var node = $('[data-focus-on-load]');
    if (node) win.setTimeout(function () { node.focus(); }, 0);
  });

  /* Page-to-page view transitions (styles.css: @view-transition). The browser aborts the cross-fade of a form post
     (a save, a sign-in or sign-out, a form that comes back with errors) in the page that arrives, and logged an
     uncaught "Transition was aborted" error there each time. A form post therefore skips the cross-fade in the
     page that is left, where it can be done quietly; the promises of every transition are marked as handled, since
     nothing on this site waits for them. Registered at once, not as a feature: these events do not wait for the
     page to finish loading. */
  var postedAt = 0;
  function quietTransition(vt) {
    ['ready', 'finished', 'updateCallbackDone'].forEach(function (name) {
      try { if (vt[name] && typeof vt[name].catch === 'function') vt[name].catch(function () {}); } catch (err) { /* not supported */ }
    });
  }
  on(doc, 'submit', function (e) {
    var form = e.target;
    if (form && !e.defaultPrevented && String(form.method || '').toLowerCase() === 'post') postedAt = Date.now();
  });
  if (win.navigation && win.navigation.addEventListener) {
    win.navigation.addEventListener('navigate', function (e) { if (e && e.formData) postedAt = Date.now(); });
  }
  on(win, 'pageswap', function (e) {
    var vt = e && e.viewTransition;
    if (!vt) return;
    quietTransition(vt);
    if (Date.now() - postedAt < 15000) { try { vt.skipTransition(); } catch (err) { /* already over */ } }
  });
  on(win, 'pagereveal', function (e) { if (e && e.viewTransition) quietTransition(e.viewTransition); });

  /* ---------------------------------------------------------------- dialogs */
  function openDialog(dialog) {
    if (!dialog || dialog.open) return;
    dialog.classList.remove('is-closing');
    if (typeof dialog.showModal === 'function') dialog.showModal(); else dialog.setAttribute('open', '');
  }
  function closeDialog(dialog, value) {
    if (!dialog || !dialog.open) return;
    var finish = function () {
      dialog.classList.remove('is-closing');
      if (typeof dialog.close === 'function') dialog.close(value); else dialog.removeAttribute('open');
    };
    if (calm()) { finish(); return; }
    dialog.classList.add('is-closing');
    setTimeout(finish, 170);
  }
  /* confirmDialog({title, message, ok, cancel, kind}) -> Promise<boolean> */
  function confirmDialog(opts) {
    return new Promise(function (resolve) {
      if (typeof HTMLDialogElement === 'undefined') { resolve(win.confirm(opts.message)); return; }
      var id = uid('confirm');
      var okBtn = el('button', { type: 'button', 'class': 'btn ' + (opts.kind === 'danger' ? 'btn--danger' : 'btn--purple'), text: opts.ok || t('confirmOk', 'Continue') });
      var cancelBtn = el('button', { type: 'button', 'class': 'btn btn--ghost', text: opts.cancel || t('confirmCancel', 'Cancel') });
      var dialog = el('dialog', { 'class': 'modal' + (opts.kind === 'danger' ? ' modal--danger' : ''), 'aria-labelledby': id + '-t', 'aria-describedby': id + '-d' }, [
        el('div', { 'class': 'modal-box' }, [
          el('header', { 'class': 'modal-head' }, [el('h2', { 'class': 'modal-title', id: id + '-t', text: opts.title || t('confirmTitle', 'Please confirm') })]),
          el('div', { 'class': 'modal-body' }, [el('p', { id: id + '-d', text: opts.message })]),
          el('footer', { 'class': 'modal-actions' }, [cancelBtn, okBtn])
        ])
      ]);
      var result = false;
      on(okBtn, 'click', function () { result = true; closeDialog(dialog); });
      on(cancelBtn, 'click', function () { closeDialog(dialog); });
      on(dialog, 'cancel', function (e) { e.preventDefault(); closeDialog(dialog); });
      on(dialog, 'click', function (e) { if (e.target === dialog) closeDialog(dialog); });
      on(dialog, 'close', function () { if (dialog.parentNode) dialog.parentNode.removeChild(dialog); resolve(result); });
      doc.body.appendChild(dialog);
      openDialog(dialog);
      (opts.kind === 'danger' ? cancelBtn : okBtn).focus();
    });
  }

  feature('modals', function () {
    on(doc, 'click', function (e) {
      var opener = e.target.closest && e.target.closest('[data-modal-open]');
      if (opener) {
        var target = $(opener.getAttribute('data-modal-open'));
        if (target) { e.preventDefault(); openDialog(target); }
        return;
      }
      var closer = e.target.closest && e.target.closest('[data-modal-close]');
      if (closer) {
        var dlg = closer.closest('dialog');
        if (dlg) { e.preventDefault(); closeDialog(dlg); }
        return;
      }
      if (e.target.matches && e.target.matches('dialog.modal') && e.target.open) closeDialog(e.target);
    });
  });

  feature('confirm', function () {
    var approved = null;
    on(doc, 'submit', function (e) {
      var form = e.target;
      if (!form || !form.matches || form.tagName !== 'FORM') return;
      var submitter = e.submitter || null;
      var source = (submitter && submitter.hasAttribute('data-confirm')) ? submitter : (form.hasAttribute('data-confirm') ? form : null);
      if (!source) return;
      if (approved === form) { approved = null; return; }
      e.preventDefault();
      e.stopImmediatePropagation();
      confirmDialog({
        message: source.getAttribute('data-confirm'),
        title: source.getAttribute('data-confirm-title'),
        ok: source.getAttribute('data-confirm-ok'),
        cancel: source.getAttribute('data-confirm-cancel'),
        kind: source.getAttribute('data-confirm-kind') || (/delete|remove|reset|discard/i.test(source.getAttribute('data-confirm') || '') ? 'danger' : '')
      }).then(function (yes) {
        if (!yes) { if (submitter && submitter.focus) submitter.focus(); return; }
        approved = form;
        if (typeof form.requestSubmit === 'function') {
          if (submitter && submitter.form === form) form.requestSubmit(submitter); else form.requestSubmit();
        } else {
          approved = null;
          form.submit();
        }
      });
    }, true);
  });

  /* ---------------------------------------------------------------- header, scroll, back to top
     What this module must never do: write a custom property on <html> or <body> while the page scrolls. Every
     element inherits from the root, so one changed property there restyles the whole document, and done on each
     frame (as --scroll once was) that cost 10 to 60 ms a frame on the longer pages. Scroll-driven values are
     written on the one element that draws them, only when they change, and every read (sizes, positions) comes
     before the first write of the frame, so nothing is laid out twice. The condensed header is a class on the
     root that changes transforms only (styles.css, "Header"). */
  var chromeLine = 120;   /* height of the sticky chrome in px, shared with the scroll-spy (set by measure below) */
  var bttLift = 0;        /* how far the back-to-top button is lifted above the footer, shared with the toast region */
  feature('chrome', function () {
    var header = $('[data-header]');
    var subbrand = $('[data-subbrand]');
    var staffbar = $('.staffbar');
    var skip = $('.skip-link');
    var decor = $$('.page-head, .hero.page-hero, [data-parallax]');
    var progress = header ? $('.scroll-progress span', header) : null;
    var lastY = win.pageYOffset || 0;
    var hidden = false;
    var topBtn = null, topWanted = false;
    var footer = $('.site-footer');
    var savebar = $('.admin-savebar');
    /* styles.css places the button and the toasts beside a staff save bar (a class here, not a :has() on body) */
    if (savebar && doc.body) doc.body.classList.add('has-savebar');
    var pinned = true;      /* the header is sticky (false on short screens, where it scrolls away with the page) */
    var headerTop = 0;      /* where the header starts in the page: 0, or the height of the staff bar above it */
    var shrink = 0;         /* how much shorter the condensed header is drawn (--header-shrink in styles.css) */
    var sent = { h: -1, sub: -1, scrolled: null, scroll: '', ring: '', show: null, lift: -1, parallax: '' };

    /* Does anything in the page stick under the chrome? Only such parts read --chrome-vis, the root property that
       changes when the header slides away on phones and tablets (styles.css). A page without one is marked
       html.chrome-free, and the slide then changes no root property at all. Looked up while the page is idle, and
       again after a resize (a part may be sticky at one width only); until it has run, the page behaves as if it
       had sticky parts, which is always correct. */
    var stickyTimer = null;
    function findSticky() {
      stickyTimer = null;
      if (desktopNav.matches) { root.classList.remove('chrome-free'); return; }   /* the header never slides away there */
      var nodes = doc.querySelectorAll('main *'), any = false;
      for (var i = 0; i < nodes.length && !any; i += 1) any = win.getComputedStyle(nodes[i]).position === 'sticky';
      root.classList.toggle('chrome-free', !any);
    }
    function lookForSticky() {
      if (stickyTimer) return;
      stickyTimer = win.requestIdleCallback ? win.requestIdleCallback(safe('chrome-sticky', findSticky), { timeout: 2500 }) : win.setTimeout(safe('chrome-sticky', findSticky), 600);
    }

    function measure() {
      if (!header) return;
      headerTop = staffbar ? staffbar.offsetHeight : 0;
      /* the focused skip link sits over the logo, under the staff bar of a signed-in visitor */
      if (skip) skip.style.setProperty('--staffbar-h', headerTop + 'px');
      /* on short screens the chrome scrolls with the page (styles.css), so nothing is pinned to clear */
      pinned = /sticky|fixed/.test(win.getComputedStyle(header).position);
      var h = 0, sub = 0;
      if (pinned) {
        /* the bar is measured at its condensed size, the size it has whenever something sticks under it */
        shrink = parseFloat(win.getComputedStyle(header).getPropertyValue('--header-shrink')) || 0;
        h = header.offsetHeight - shrink;
        var subNav = subbrand ? $('.subbrand-nav', subbrand) : null;
        if (subbrand) sub = win.matchMedia('(max-width: 899.98px)').matches && subNav ? subNav.offsetHeight + 1 : subbrand.offsetHeight;
      }
      chromeLine = h + sub;
      /* written only when the size changes (load, resize, a font arriving): a root property restyles the page */
      if (sent.h !== h + sub) { sent.h = h + sub; root.style.setProperty('--chrome-h', (h + sub) + 'px'); }
      /* what stays on screen while the header has slid away (phones and tablets): only the sub-brand bar. Sticky
         page parts sit under --chrome-vis (styles.css), which switches to this value on html.header-hidden */
      if (sent.sub !== sub) { sent.sub = sub; root.style.setProperty('--chrome-sub', sub + 'px'); }
    }

    if (doc.body) {
      var label = doc.body.getAttribute('data-back-to-top-label') || t('backToTop', 'Back to top');
      var ring = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
      ring.setAttribute('class', 'ring');
      ring.setAttribute('viewBox', '0 0 52 52');
      ring.setAttribute('aria-hidden', 'true');
      ['ring-track', 'ring-value'].forEach(function (cls) {
        var c = doc.createElementNS('http://www.w3.org/2000/svg', 'circle');
        c.setAttribute('class', cls);
        c.setAttribute('cx', '26'); c.setAttribute('cy', '26'); c.setAttribute('r', '24');
        c.setAttribute('fill', 'none'); c.setAttribute('stroke-width', '3'); c.setAttribute('pathLength', '100');
        ring.appendChild(c);
      });
      topBtn = el('button', { type: 'button', 'class': 'back-to-top', 'aria-label': label, tabindex: '-1' }, [ring, icon('up', 22)]);
      on(topBtn, 'click', function () {
        win.scrollTo({ top: 0, behavior: calm() ? 'auto' : 'smooth' });
        var main = $('#main');
        if (main) main.focus({ preventScroll: true });
      });
      doc.body.appendChild(topBtn);
    }

    var update = rafThrottle(function () {
      /* ---- read: the scroll position and the few boxes this frame needs */
      var y = Math.max(0, win.pageYOffset || 0);
      var vh = win.innerHeight;
      var full = root.scrollHeight;
      var max = Math.max(1, full - vh);
      var active = doc.activeElement;
      var compact = !desktopNav.matches;
      var drawer = root.classList.contains('nav-open');
      var floor = vh;
      /* the footer and a staff save bar only matter once the end of the page is near: no box is read before that */
      if (topBtn && (y + vh >= full - vh || savebar)) {
        if (footer) floor = footer.getBoundingClientRect().top;
        if (savebar) {
          var sb = savebar.getBoundingClientRect();
          if (sb.height > 0 && sb.top < vh) floor = Math.min(floor, sb.top);
        }
      }
      var dy = y - lastY;
      lastY = y;

      /* ---- write: classes and element-level properties, each only when its value changed */
      /* The header condenses once the page has scrolled under it by the height it gives up (past the staff bar, when
         there is one). Not sooner: the bar is drawn shorter with a transform, so the page must already cover the
         strip it leaves. Not later: this is also the point where a sub-brand bar reaches its sticky offset, so the
         bar never rests with its top edge under the full-height header. With reduced motion the bar gives up
         nothing (--header-shrink is 0) and the class only brings its shadow in. */
      var scrolled = pinned && y > headerTop + Math.max(shrink, 12);
      if (scrolled !== sent.scrolled) { sent.scrolled = scrolled; root.classList.toggle('is-scrolled', scrolled); }
      var ratio = clamp(y / max, 0, 1);
      var bar = ratio.toFixed(4);
      if (progress && bar !== sent.scroll) { sent.scroll = bar; progress.style.setProperty('--scroll', bar); }
      /* phones and tablets: the header slides away on the way down and returns on the way up */
      if (compact && !drawer) {
        if (y > 320 && dy > 6 && !hidden && !(header && header.contains(active))) { hidden = true; root.classList.add('header-hidden'); }
        else if ((dy < -6 || y <= 320) && hidden) { hidden = false; root.classList.remove('header-hidden'); }
      } else if (hidden) { hidden = false; root.classList.remove('header-hidden'); }
      if (topBtn) {
        /* the button appears when the reader heads back up (or reaches the end), and steps aside while they read
           on down, so it never sits on the text being read */
        var far = y > vh * 0.9;
        var nearEnd = y + vh >= full - 160;
        if (!far) topWanted = false;
        else if (dy < -4 || nearEnd || active === topBtn) topWanted = true;
        else if (dy > 4) topWanted = false;
        var show = topWanted;
        if (show !== sent.show) {
          sent.show = show;
          topBtn.classList.toggle('is-visible', show);
          doc.body.classList.toggle('has-back-to-top', show);
          topBtn.tabIndex = show ? 0 : -1;
        }
        /* the ring around the arrow shows how far down the page is: drawn only while the button shows */
        var arc = ratio.toFixed(3);
        if (show && arc !== sent.ring) { sent.ring = arc; topBtn.style.setProperty('--scroll', arc); }
        /* once the footer scrolls into view the button rides up with it, so it never covers the footer's links,
           buttons or legal line (styles.css: translate by --btt-lift). A staff form's sticky save bar is a floor
           too: the button rests just above the bar instead of on its Save button. The lift is written on the
           button, and on the toast region (toast() reads bttLift when it builds the region), so toasts stack above
           the button wherever it rests. */
        var lift = Math.max(0, Math.round(vh - floor));
        if (lift !== sent.lift) {
          sent.lift = lift; bttLift = lift;
          topBtn.style.setProperty('--btt-lift', lift + 'px');
          if (toastRegion) toastRegion.style.setProperty('--btt-lift', lift + 'px');
        }
      }
      if (!calm() && decor.length && y < 900) {
        var shift = (y * 0.14).toFixed(1);
        if (shift !== sent.parallax) { sent.parallax = shift; decor.forEach(function (d) { d.style.setProperty('--parallax', shift); }); }
      }
    });
    on(win, 'scroll', update, { passive: true });
    on(win, 'resize', debounce(function () { measure(); update(); lookForSticky(); }, 120));
    /* while the window is being resized the header's menus and drawer switch layout; their open and close
       transitions are paused so no half-faded menu panel shows over the page (html.is-resizing in styles.css) */
    var resizeEnd = debounce(function () { root.classList.remove('is-resizing'); }, 200);
    on(win, 'resize', function () { root.classList.add('is-resizing'); resizeEnd(); });
    on(header, 'focusin', function () { if (hidden) { hidden = false; root.classList.remove('header-hidden'); } });
    if (win.ResizeObserver && header) {
      var ro = new ResizeObserver(safe('chrome-measure', measure));
      ro.observe(header);
      if (subbrand) ro.observe(subbrand);
      if (staffbar) ro.observe(staffbar);
    }
    measure();
    update();
    lookForSticky();
  });

  /* ---------------------------------------------------------------- primary navigation */
  feature('nav', function () {
    var nav = $('[data-nav]');
    var header = $('[data-header]');
    if (!nav || !header) return;
    var list = $('[data-nav-list]', nav);
    var items = $$('[data-nav-item]', nav);
    var menus = items.filter(function (i) { return i.classList.contains('has-menu'); });
    var toggle = $('[data-nav-toggle]', header);
    var toggleLabel = toggle ? $('[data-nav-toggle-label]', toggle) : null;
    var wrap = $('[data-nav-wrap]', header);
    var indicator = $('.nav-indicator', nav);
    var openTimer = null, closeTimer = null;

    function trigger(item) { return $('[data-nav-trigger]', item); }
    function menuLinks(item) { return $$('.nav-menu-link', item); }
    function setOpen(item, open) {
      var btn = trigger(item);
      item.classList.toggle('is-open', open);
      if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }
    function closeAll(except) {
      menus.forEach(function (m) { if (m !== except) setOpen(m, false); });
    }
    function isOpen(item) { return item.classList.contains('is-open'); }

    /* gliding underline (desktop) */
    function moveIndicator(target) {
      if (!indicator || !list || !desktopNav.matches) return;
      var link = target || $('.nav-link[aria-current="page"]', list) || $('.nav-item.is-current > .nav-link', list);
      if (!link || link.offsetParent === null) { list.style.setProperty('--ind-o', '0'); return; }
      var label = $('span', link) || link;
      var a = label.getBoundingClientRect(), b = list.getBoundingClientRect();
      list.style.setProperty('--ind-x', (a.left - b.left).toFixed(1) + 'px');
      list.style.setProperty('--ind-w', (a.width / 100).toFixed(4));
      list.style.setProperty('--ind-o', '1');
    }
    if (indicator && list) {
      list.classList.add('has-indicator');
      $$('.nav-link', list).forEach(function (link) {
        on(link, 'mouseenter', function () { moveIndicator(link); });
        on(link, 'focus', function () { moveIndicator(link); });
      });
      on(list, 'mouseleave', function () { var open = $('.nav-item.is-open > .nav-link', list); moveIndicator(open || null); });
      on(list, 'focusout', function (e) { if (!list.contains(e.relatedTarget)) moveIndicator(null); });
      on(win, 'resize', debounce(function () { moveIndicator(null); }, 150));
      if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(function () { moveIndicator(null); });
      /* the labels also move without a window resize: a visitor's own text spacing or font size, a late font.
         The underline is measured again whenever the list or one of its links changes size. */
      if (win.ResizeObserver) {
        var indicatorWatch = new ResizeObserver(debounce(safe('nav-indicator', function () {
          if (!$('.nav-link:hover, .nav-link:focus-visible', list)) moveIndicator($('.nav-item.is-open > .nav-link', list) || null);
        }), 60));
        indicatorWatch.observe(list);
        $$('.nav-link', list).forEach(function (link) { indicatorWatch.observe(link); });
      }
      moveIndicator(null);
    }

    menus.forEach(function (item) {
      var btn = trigger(item);
      if (!btn) return;
      on(btn, 'click', function (e) {
        e.preventDefault();
        clearTimeout(openTimer); clearTimeout(closeTimer);
        var open = !isOpen(item);
        closeAll(item);
        setOpen(item, open);
      });
      /* hover with intent, desktop pointers only */
      on(item, 'pointerenter', function (e) {
        if (!desktopNav.matches || e.pointerType === 'touch') return;
        clearTimeout(closeTimer); clearTimeout(openTimer);
        openTimer = setTimeout(function () { closeAll(item); setOpen(item, true); }, $('.nav-item.is-open', nav) ? 0 : 90);
      });
      on(item, 'pointerleave', function (e) {
        if (!desktopNav.matches || e.pointerType === 'touch') return;
        clearTimeout(openTimer); clearTimeout(closeTimer);
        closeTimer = setTimeout(function () { setOpen(item, false); moveIndicator(null); }, 220);
      });
      on(item, 'keydown', function (e) {
        var links = menuLinks(item);
        var idx = links.indexOf(doc.activeElement);
        if (e.key === 'Escape' && isOpen(item)) {
          e.preventDefault(); e.stopPropagation();
          setOpen(item, false); btn.focus();
        } else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && doc.activeElement === btn) {
          e.preventDefault();
          closeAll(item); setOpen(item, true);
          var first = e.key === 'ArrowDown' ? links[0] : links[links.length - 1];
          if (first) win.requestAnimationFrame(function () { first.focus(); });
        } else if (e.key === 'ArrowDown' && idx > -1) {
          e.preventDefault(); links[(idx + 1) % links.length].focus();
        } else if (e.key === 'ArrowUp' && idx > -1) {
          e.preventDefault(); links[(idx - 1 + links.length) % links.length].focus();
        } else if (e.key === 'Home' && idx > -1) {
          e.preventDefault(); links[0].focus();
        } else if (e.key === 'End' && idx > -1) {
          e.preventDefault(); links[links.length - 1].focus();
        }
      });
      on(item, 'focusout', function (e) {
        if (!desktopNav.matches) return;
        if (!item.contains(e.relatedTarget)) setOpen(item, false);
      });
    });
    /* left and right arrows walk the top-level items on desktop */
    on(list, 'keydown', function (e) {
      if (!desktopNav.matches || (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft')) return;
      var tops = $$('.nav-item > .nav-link', list).filter(function (n) { return n.offsetParent !== null; });
      var i = tops.indexOf(doc.activeElement);
      if (i === -1) return;
      e.preventDefault();
      closeAll();
      tops[(i + (e.key === 'ArrowRight' ? 1 : -1) + tops.length) % tops.length].focus();
    });
    on(doc, 'click', function (e) { if (desktopNav.matches && !nav.contains(e.target)) closeAll(); });
    on(doc, 'keydown', function (e) {
      if (e.key !== 'Escape') return;
      if (root.classList.contains('nav-open')) { closeDrawer(true); return; }
      var open = $('.nav-item.is-open', nav);
      if (open) { var had = open.contains(doc.activeElement); setOpen(open, false); if (had) trigger(open).focus(); }
    });

    /* drawer below 1100px: a modal panel. Everything outside the header is inert while it is open (no Tab stops,
       hidden from screen readers), and Tab cycles through the menu button and the drawer links only. */
    var inerted = [];
    function setInert(on_) {
      if (on_) {
        inerted = Array.prototype.filter.call(doc.body.children, function (n) {
          return n !== header && !n.contains(header) && !n.hasAttribute('inert') && !/^(SCRIPT|TEMPLATE|DIALOG)$/.test(n.tagName);
        });
        inerted.forEach(function (n) { n.setAttribute('inert', ''); if (!('inert' in n)) n.setAttribute('aria-hidden', 'true'); });
      } else {
        inerted.forEach(function (n) { n.removeAttribute('inert'); n.removeAttribute('aria-hidden'); });
        inerted = [];
      }
    }
    function drawerOpen() { return root.classList.contains('nav-open'); }
    function openDrawer() {
      if (!toggle) return;
      var rect = header.getBoundingClientRect();
      header.style.setProperty('--drawer-h', Math.max(200, win.innerHeight - rect.bottom) + 'px');
      root.classList.remove('header-hidden');
      root.classList.add('nav-open');
      toggle.setAttribute('aria-expanded', 'true');
      if (toggleLabel) toggleLabel.textContent = toggle.getAttribute('data-label-close') || '';
      var current = $('.nav-item.has-menu.is-current', nav);
      closeAll(current);
      if (current) setOpen(current, true);
      setInert(true);
    }
    function closeDrawer(returnFocus) {
      if (!drawerOpen()) return;
      setInert(false);
      root.classList.remove('nav-open');
      if (toggle) {
        toggle.setAttribute('aria-expanded', 'false');
        if (toggleLabel) toggleLabel.textContent = toggle.getAttribute('data-label-open') || '';
        if (returnFocus) toggle.focus();
      }
      closeAll();
    }
    on(toggle, 'click', function () { if (drawerOpen()) closeDrawer(false); else openDrawer(); });
    on(wrap, 'click', function (e) { if (e.target === wrap) closeDrawer(true); });
    on(nav, 'click', function (e) {
      var link = e.target.closest && e.target.closest('a[href]');
      if (link && drawerOpen() && !link.hasAttribute('data-search-open')) closeDrawer(false);
    });
    /* Tab and Shift+Tab cycle: menu button, then the drawer links in order, then back to the menu button. The
       button sits after the drawer in the header's source order, so the order is set here, on the document. */
    on(doc, 'keydown', function (e) {
      if (e.key !== 'Tab' || !drawerOpen()) return;
      var f = focusables(nav);
      if (toggle) f.unshift(toggle);
      if (!f.length) return;
      var i = f.indexOf(doc.activeElement);
      e.preventDefault();
      if (i === -1) { f[e.shiftKey ? f.length - 1 : 0].focus(); return; }
      f[(i + (e.shiftKey ? -1 : 1) + f.length) % f.length].focus();
    });
    var reset = function () { clearTimeout(openTimer); clearTimeout(closeTimer); closeDrawer(false); closeAll(); moveIndicator(null); };
    if (desktopNav.addEventListener) desktopNav.addEventListener('change', safe('nav-reset', reset));
    else if (desktopNav.addListener) desktopNav.addListener(safe('nav-reset', reset));
    on(win, 'pageshow', function (e) { if (e.persisted) reset(); });
  });

  /* ---------------------------------------------------------------- search overlay */
  feature('search', function () {
    var overlay = $('[data-search-overlay]');
    if (!overlay || typeof overlay.showModal !== 'function') return;
    var input = $('[data-search-input]', overlay);
    var results = $('[data-search-results]', overlay);
    var status = $('[data-search-status]', overlay);
    var allLink = $('[data-search-all]', overlay);
    var form = $('form', overlay);
    if (!input || !results || !status) return;
    var suggestUrl = overlay.getAttribute('data-suggest-url') || '/search/suggest';
    var searchUrl = overlay.getAttribute('data-search-url') || '/search';
    var txt = function (k) { return overlay.getAttribute('data-text-' + k) || ''; };
    var cache = {};
    var controller = null;
    var active = -1;
    var options = [];
    var lastQuery = '';
    var retry = null, tries = 0;

    function setStatus(message, isError, isCount) {
      status.textContent = message || '';
      status.hidden = !message;
      status.classList.toggle('is-error', !!isError);
      /* the count line names the arrow keys: styles.css keeps it for screen readers only on touch screens */
      status.classList.toggle('is-count', !!isCount);
    }
    function clearResults() {
      results.textContent = '';
      options = []; active = -1;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
    }
    function setActive(i) {
      if (!options.length) return;
      active = (i + options.length) % options.length;
      options.forEach(function (o, n) {
        o.classList.toggle('is-active', n === active);
        o.setAttribute('aria-selected', n === active ? 'true' : 'false');
      });
      input.setAttribute('aria-activedescendant', options[active].id);
      options[active].scrollIntoView({ block: 'nearest' });
    }
    function highlight(text, q) {
      var frag = doc.createDocumentFragment();
      var words = q.split(/\s+/).filter(function (w) { return w.length > 1; })
        .map(function (w) { return w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); });
      if (!words.length) { frag.appendChild(doc.createTextNode(text)); return frag; }
      var re = new RegExp('(' + words.join('|') + ')', 'ig');
      String(text).split(re).forEach(function (part, i) {
        if (!part) return;
        frag.appendChild(i % 2 ? el('mark', { text: part }) : doc.createTextNode(part));
      });
      return frag;
    }
    function typeKey(value) {
      var k = String(value || '').toLowerCase().replace(/s$/, '');
      return ['page', 'event', 'person', 'document'].indexOf(k) > -1 ? k : (k === 'people' ? 'person' : 'other');
    }
    function safeHref(url) {
      return typeof url === 'string' && url.charAt(0) === '/' && url.charAt(1) !== '/' && url.charAt(1) !== '\\' ? url : null;
    }
    function render(list, q) {
      clearResults();
      var groups = {}, order = [];
      list.forEach(function (item) {
        if (!item || typeof item !== 'object') return;
        var href = safeHref(item.url), title = typeof item.title === 'string' ? item.title.trim() : '';
        if (!href || !title) return;
        var key = typeKey(item.type_key || item.type);
        if (!groups[key]) { groups[key] = []; order.push(key); }
        groups[key].push({ href: href, title: title, snippet: typeof item.snippet === 'string' ? item.snippet : '' });
      });
      order.forEach(function (key) {
        var gid = uid('sg');
        var group = el('div', { role: 'group', 'aria-labelledby': gid });
        group.appendChild(el('p', { 'class': 'search-group-label label', id: gid, text: overlay.getAttribute('data-group-' + key) || key }));
        groups[key].forEach(function (r) {
          var opt = el('a', { 'class': 'search-option', href: r.href, role: 'option', id: uid('so'), 'aria-selected': 'false', tabindex: '-1' }, [
            el('span', { 'class': 'search-option-icon', 'aria-hidden': 'true' }, [icon(key, 20)])
          ]);
          var title = el('span', { 'class': 'search-option-title' });
          title.appendChild(highlight(r.title, q));
          opt.appendChild(title);
          opt.appendChild(el('span', { 'class': 'search-option-go', 'aria-hidden': 'true' }, [icon('arrow', 18)]));
          if (r.snippet) {
            var snip = el('span', { 'class': 'search-option-snippet' });
            snip.appendChild(highlight(r.snippet, q));
            opt.appendChild(snip);
          }
          on(opt, 'mousemove', function () { var i = options.indexOf(opt); if (i !== active) setActive(i); });
          group.appendChild(opt);
          options.push(opt);
        });
        results.appendChild(group);
      });
      if (options.length) {
        input.setAttribute('aria-expanded', 'true');
        /* say how many suggestions arrived (the list itself is not announced while focus stays in the field) */
        setStatus(fill(txt('count') || '{count}', { count: options.length }), false, true);
      } else {
        setStatus(txt('empty'));
      }
      if (allLink) {
        allLink.hidden = false;
        allLink.textContent = (txt('all') || '') + ' "' + q + '"';
        allLink.href = searchUrl + '?q=' + encodeURIComponent(q);
      }
    }
    function skeleton() {
      clearResults();
      var box = el('div', { 'class': 'search-skeleton', 'aria-hidden': 'true' });
      for (var i = 0; i < 3; i += 1) box.appendChild(el('div', { 'class': 'skeleton' }));
      results.appendChild(box);
      setStatus(txt('loading'));
    }
    var lookup = debounce(function () {
      var q = input.value.replace(/\s+/g, ' ').trim();
      if (q === lastQuery) return;
      tries = 0;
      lastQuery = q;
      clearTimeout(retry);
      if (controller) controller.abort();
      if (q.length < 2) {
        clearResults();
        if (allLink) allLink.hidden = true;
        setStatus(txt('hint'));
        return;
      }
      if (cache[q]) { render(cache[q], q); return; }
      if (!win.fetch) { setStatus(txt('error'), true); return; }
      skeleton();
      fetchFor(q);
    }, 170);
    function fetchFor(q) {
      controller = win.AbortController ? new AbortController() : null;
      win.fetch(suggestUrl + '?q=' + encodeURIComponent(q), {
        headers: { Accept: 'application/json' }, credentials: 'same-origin', signal: controller ? controller.signal : undefined
      }).then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      }).then(function (data) {
        var list = Array.isArray(data) ? data : (data && Array.isArray(data.results) ? data.results : []);
        var partial = !!(data && data.partial);
        if (!partial) cache[q] = list;
        if (input.value.replace(/\s+/g, ' ').trim() !== q) return;
        /* an answer that is no fuller than the last one leaves the list, and the reader's place in it, alone */
        if (!(partial && tries && list.length === options.length)) render(list, q);
        if (!partial) return;
        /* the index is being rebuilt: say so, and ask again a few times while the box is open */
        setStatus(txt('updating'));
        if (tries < 6 && overlay.open) {
          tries += 1;
          retry = setTimeout(function () { if (overlay.open && lastQuery === q) fetchFor(q); }, 2000);
        }
      }).catch(function (err) {
        if (err && err.name === 'AbortError') return;
        clearResults();
        setStatus(txt('error'), true);
        if (allLink) { allLink.hidden = false; allLink.textContent = (txt('all') || '') + ' "' + q + '"'; allLink.href = searchUrl + '?q=' + encodeURIComponent(q); }
      });
    }

    /* The example text in the field is a full sentence on wide screens. Where it would be cut off (a 320px phone
       shows "Try CalGames, volunteer," and stops), the short example from data-placeholder-short takes its place.
       Measured, not tied to a breakpoint, so it holds for any wording staff type and any text size. */
    var fullExample = input.getAttribute('placeholder') || '';
    var shortExample = input.getAttribute('data-placeholder-short') || '';
    var ruler = null;
    function fitExample() {
      if (!shortExample || !fullExample || !overlay.open) return;
      var cs = win.getComputedStyle(input);
      var room = input.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      ruler = ruler || doc.createElement('canvas').getContext('2d');
      if (!ruler || !(room > 0)) return;
      ruler.font = cs.fontStyle + ' 400 ' + cs.fontSize + ' ' + cs.fontFamily;
      var want = ruler.measureText(fullExample).width + 2 > room ? shortExample : fullExample;
      if (input.placeholder !== want) input.placeholder = want;
    }
    on(win, 'resize', debounce(fitExample, 150));

    function open(prefill) {
      if (overlay.open) return;
      if (root.classList.contains('nav-open')) { var tg = $('[data-nav-toggle]'); if (tg) { tg.click(); tg.focus(); } }   /* closing search returns focus there */
      overlay.classList.remove('is-closing');
      overlay.showModal();
      fitExample();
      if (typeof prefill === 'string') input.value = prefill;
      input.focus();
      input.select();
      lookup();
    }
    /* the overlay leaves the way it came, like every other dialog on the site (styles.css: .search-overlay.is-closing);
       with reduced motion it closes at once */
    var closing = null;
    function close() {
      if (!overlay.open || closing) return;
      if (calm()) { overlay.close(); return; }
      overlay.classList.add('is-closing');
      closing = setTimeout(function () { closing = null; overlay.classList.remove('is-closing'); if (overlay.open) overlay.close(); }, 170);
    }

    on(doc, 'click', function (e) {
      var opener = e.target.closest && e.target.closest('[data-search-open]');
      if (!opener || e.metaKey || e.ctrlKey || e.shiftKey || e.button > 0) return;
      e.preventDefault();
      open();
    });
    on(overlay, 'click', function (e) {
      if (e.target === overlay || (e.target.closest && e.target.closest('[data-search-close]'))) close();
    });
    on(input, 'input', lookup);
    on(input, 'keydown', function (e) {
      /* a search field spends the first Escape on clearing its text: close at once instead, as the hint says */
      if (e.key === 'Escape' && !e.isComposing) { e.preventDefault(); close(); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); if (options.length) setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); if (options.length) setActive(active < 0 ? options.length - 1 : active - 1); }
      else if (e.key === 'Home' && options.length && active > -1) { e.preventDefault(); setActive(0); }
      else if (e.key === 'End' && options.length && active > -1) { e.preventDefault(); setActive(options.length - 1); }
      else if (e.key === 'Enter' && active > -1 && options[active]) { e.preventDefault(); win.location.href = options[active].href; }
    });
    on(form, 'submit', function (e) {
      if (!input.value.trim()) { e.preventDefault(); input.focus(); }
    });
    /* the Escape key takes the same way out */
    on(overlay, 'cancel', function (e) { e.preventDefault(); close(); });
    on(overlay, 'close', function () { clearTimeout(retry); lastQuery = ''; if (controller) controller.abort(); });
  });

  /* ---------------------------------------------------------------- anchors: open, focus and flash the target */
  feature('anchors', function () {
    function reveal(target, flash) {
      if (!target) return;
      var node = target.parentElement;
      while (node && node !== doc.body) {
        if (node.tagName === 'DETAILS' && !node.open) node.open = true;
        if (node.matches('.tab-panel[hidden]')) {
          var tab = doc.getElementById(node.getAttribute('aria-labelledby'));
          if (tab) tab.click();
        }
        node = node.parentElement;
      }
      if (target.tagName === 'DETAILS' && !target.open) target.open = true;
      if (target.matches('.tab-panel[hidden]')) { var tb = doc.getElementById(target.getAttribute('aria-labelledby')); if (tb) tb.click(); }
      if (flash && !calm()) {
        var box = target.matches('h1, h2, h3, h4, h5, h6, a, span') ? target : target;
        box.classList.remove('target-flash');
        void box.offsetWidth;
        box.classList.add('target-flash');
        setTimeout(function () { box.classList.remove('target-flash'); }, 2000);
      }
    }
    function fromHash(flash) {
      var id = decodeURIComponent((win.location.hash || '').slice(1));
      if (!id) return;
      var target = doc.getElementById(id);
      if (!target) return;
      var wasClosed = !!(target.closest && target.closest('details:not([open]), .tab-panel[hidden]'));
      reveal(target, flash);
      if (wasClosed) win.requestAnimationFrame(function () { target.scrollIntoView({ block: 'start' }); });
    }
    on(win, 'hashchange', function () { fromHash(true); });
    fromHash(true);
  });

  /* ---------------------------------------------------------------- scroll reveals */
  feature('reveal', function () {
    if (calm() || !win.IntersectionObserver) return;
    var auto = [
      '.reveal', '[data-reveal-on-scroll]', '[data-stagger] > *',
      '.band > .container > .section-head', '.grid > *', '.tiles > *', '.card-grid > *', '.stat-strip > *', '.person-grid > *', '.faq-grid > *',
      '.event-list > *', '.timeline > *', '.steps > *', '.gallery > *', '.sponsor-grid > *', '.split > *', '.two-col > *',
      '.band > .container > .callout', '.section > .callout', '.section > h2', '.result-list > *', '.pull-quote', '.with-aside-main > h2'
    ].join(',');
    var fold = win.innerHeight * 0.94;
    var pending = [];
    $$(auto).forEach(function (node) {
      if (node.closest('.admin-shell, dialog, [hidden], .site-header, .site-footer') || node.hasAttribute('data-reveal-state')) return;
      if (node.closest('[data-reveal-state]')) return;
      var rect = node.getBoundingClientRect();
      if (rect.top < fold || (!rect.width && !rect.height)) return;
      node.setAttribute('data-reveal-state', 'pending');
      pending.push(node);
    });
    if (!pending.length) return;
    /* how fast the page is moving, in px per ms, smoothed over the last frames (0 once the scroll has rested) */
    var lastY = win.pageYOffset || 0, lastT = 0, speed = 0;
    var io = new IntersectionObserver(safe('reveal', function (entries) {
      var vh = win.innerHeight;
      var pace = (win.performance.now() - lastT < 160) ? speed : 0;
      /* a page that is being flung past (more than about four screens a second) shows its tiles as they are: a fade
         could not finish before they leave the screen again */
      var rush = pace > vh * 0.004;
      /* the observer hands over each box it measured, so sorting a row costs no layout */
      var batch = entries.filter(function (e) { return e.isIntersecting; });
      batch.sort(function (a, b) {
        var ra = a.boundingClientRect, rb = b.boundingClientRect;
        return (ra.top - rb.top) || (ra.left - rb.left);
      });
      var step = 0;
      batch.forEach(function (entry) {
        var node = entry.target;
        io.unobserve(node);
        if (node.getAttribute('data-reveal-state') !== 'pending') return;
        if (rush) { node.removeAttribute('data-reveal-state'); return; }
        /* a tile that is already well up the screen when it is first seen (a key press, a jump), or that arrives
           while the page moves quickly (about two screens a second), settles at once and briefly: a slow fade there
           would arrive late, over what the reader is looking at. The others follow each other 60 ms apart, six
           steps at most, so a long row never keeps its last tiles back for half a second. */
        var late = entry.boundingClientRect.top < vh * 0.5 || pace > vh * 0.0018;
        var i = late ? 0 : Math.min(step, 5);
        if (!late) step += 1;
        if (late) node.setAttribute('data-reveal-fast', '');
        /* the wait is written as a plain transition-delay on the tile: a custom property would be inherited by
           everything inside it, and each tile's whole subtree would be restyled twice (set, then cleared) */
        if (i) node.style.transitionDelay = (i * 60) + 'ms';
        node.setAttribute('data-reveal-state', 'in');
        setTimeout(function () {
          node.removeAttribute('data-reveal-state');
          node.removeAttribute('data-reveal-fast');
          if (i) node.style.transitionDelay = '';
        }, 760 + i * 60);
      });
    }), { rootMargin: '0px 0px -6% 0px', threshold: 0.06 });
    pending.forEach(function (n) { io.observe(n); });
    /* a jump (anchor link, End key, dragging the scrollbar) shows what it lands on at once: no blank screens */
    function flush(limit) {
      pending.forEach(function (n) {
        if (n.getAttribute('data-reveal-state') !== 'pending') return;
        if (n.getBoundingClientRect().top < limit) { io.unobserve(n); n.removeAttribute('data-reveal-state'); }
      });
    }
    on(win, 'scroll', rafThrottle(function () {
      var y = win.pageYOffset || 0, now = win.performance.now();
      var moved = Math.abs(y - lastY), dt = Math.max(8, now - lastT);
      speed = (lastT && dt < 200) ? speed * 0.5 + (moved / dt) * 0.5 : 0;
      if (moved > win.innerHeight * 0.7) flush(win.innerHeight * 0.6);
      lastY = y; lastT = now;
    }), { passive: true });
    on(win, 'hashchange', function () { win.setTimeout(function () { flush(win.innerHeight * 0.6); }, 60); });
    on(doc, 'focusin', function (e) {
      var hidden = e.target.closest ? e.target.closest('[data-reveal-state="pending"]') : null;
      if (hidden) { io.unobserve(hidden); hidden.removeAttribute('data-reveal-state'); }
    });
    /* never leave anything hidden if the observer is throttled (printing, background tabs) */
    on(win, 'beforeprint', function () { pending.forEach(function (n) { n.removeAttribute('data-reveal-state'); }); });
  });

  /* ---------------------------------------------------------------- count-up statistics */
  feature('count-up', function () {
    var nodes = $$('[data-count-to]');
    if (!nodes.length) return;
    if (calm() || !win.IntersectionObserver) return;
    var io = new IntersectionObserver(safe('count-up', function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var node = entry.target;
        io.unobserve(node);
        var finalText = node.textContent;
        var target = parseFloat(String(node.getAttribute('data-count-to')).replace(/[^0-9.\-]/g, ''));
        if (!isFinite(target)) return;
        /* Years, plain labels and tiny counts never animate: a passing "1995" or "2000" would be a wrong fact.
           Other numbers climb only the last fifth of the way, quickly, so no readable in-between value is false
           by much, and the final text is what assistive technology reads throughout. */
        if (node.hasAttribute('data-count-plain') || /^\D*\d{4}\D*$/.test(finalText.trim()) || (target >= 1900 && target <= 2100) || Math.abs(target) < 10) return;
        var m = finalText.match(/^([^0-9\-]*)[0-9][0-9.,]*(.*)$/);
        var prefix = node.getAttribute('data-count-prefix') !== null ? node.getAttribute('data-count-prefix') : (m ? m[1] : '');
        var suffix = node.getAttribute('data-count-suffix') !== null ? node.getAttribute('data-count-suffix') : (m ? m[2] : '');
        var decimals = (String(node.getAttribute('data-count-to')).split('.')[1] || '').length;
        var from = target * 0.8;
        var start = null, dur = 700;
        /* one formatter for the whole count: building one on every frame (toLocaleString with options) cost several
           milliseconds each time */
        var format = null;
        try { format = new win.Intl.NumberFormat('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }); } catch (err) { format = null; }
        var say = function (n) { return format ? format.format(n) : String(n); };
        /* the final value is what assistive technology reads throughout. Every number of a row arrives in this one
           callback, so their hidden copies go in together (one restyle), and while they count only the text node
           of each number is rewritten (setText): nothing is added or removed on the frames in between */
        var spoken = el('span', { 'class': 'visually-hidden', text: finalText });
        node.setAttribute('aria-hidden', 'true');
        node.parentNode.insertBefore(spoken, node.nextSibling);
        function frame(now) {
          if (start === null) start = now;
          var p = clamp((now - start) / dur, 0, 1);
          var eased = 1 - Math.pow(1 - p, 3);
          var value = from + (target - from) * eased;
          var shown = decimals ? value.toFixed(decimals) : Math.round(value);
          if (p < 1) {
            setText(node, prefix + say(Number(shown)) + suffix);
            win.requestAnimationFrame(frame);
          } else {
            setText(node, finalText);
            node.removeAttribute('aria-hidden');
            if (spoken.parentNode) spoken.parentNode.removeChild(spoken);
          }
        }
        win.requestAnimationFrame(frame);
      });
    }), { threshold: 0.4 });
    nodes.forEach(function (n) { io.observe(n); });
  });

  /* ---------------------------------------------------------------- typography: ")(" in Barlow
     Barlow draws its parentheses with almost no side bearing, so ")(" (as in "501(c)(3)") renders as one
     crossed glyph. This is the font's outline, not kerning, so CSS cannot fix it and letter-spacing is off
     brand. In visible text only, a six-per-em space (bound by word joiners, so the term never breaks across lines)
     separates the pair. Attributes, form fields and code are left alone. */
  feature('paren-pairs', function () {
    if (!doc.createTreeWalker) return;
    var walker = doc.createTreeWalker(doc.body, 4 /* NodeFilter.SHOW_TEXT */, null);
    var hits = [];
    while (walker.nextNode()) {
      var n = walker.currentNode;
      if (n.nodeValue.indexOf(')(') > -1 && n.parentNode && !n.parentNode.closest('script, style, textarea, code, pre, kbd, [contenteditable]')) hits.push(n);
    }
    hits.forEach(function (n) { n.nodeValue = n.nodeValue.replace(/\)\(/g, ')' + '\u2060\u2006\u2060' + '('); });
  });

  /* ---------------------------------------------------------------- pointer feedback: spotlight and ripple */
  feature('pointer', function () {
    var SPOT = '.btn, .btn-gold, .btn-green, .btn-outline, .btn-outline-dark, .btn-danger, .card, .admin-tile';
    /* only controls that clip the ring to their own shape (styles.css): tabs and chips answer a press with :active */
    var RIPPLE = '.btn, .btn-gold, .btn-green, .btn-outline, .btn-outline-dark, .btn-danger, .header-btn';
    var last = null;
    on(doc, 'pointermove', function (e) {
      if (e.pointerType === 'touch') return;
      var target = e.target.closest ? e.target.closest(SPOT) : null;
      if (!target) { last = null; return; }
      var rect = (last === target && target._r) ? target._r : target.getBoundingClientRect();
      target._r = rect; last = target;
      target.style.setProperty('--mx', (e.clientX - rect.left).toFixed(0) + 'px');
      target.style.setProperty('--my', (e.clientY - rect.top).toFixed(0) + 'px');
    }, { passive: true });
    on(doc, 'scroll', function () { if (last) { last._r = null; } }, { passive: true });
    on(doc, 'pointerdown', function (e) {
      if (calm() || e.button > 0) return;
      var target = e.target.closest ? e.target.closest(RIPPLE) : null;
      if (!target || target.disabled || target.getAttribute('aria-disabled') === 'true') return;
      var rect = target.getBoundingClientRect();
      var size = Math.max(rect.width, rect.height) * 2.2;
      var style = win.getComputedStyle(target);
      if (style.position === 'static') return;
      var ripple = el('span', { 'class': 'ripple', 'aria-hidden': 'true' });
      ripple.style.width = ripple.style.height = size + 'px';
      ripple.style.left = (e.clientX - rect.left - size / 2) + 'px';
      ripple.style.top = (e.clientY - rect.top - size / 2) + 'px';
      target.appendChild(ripple);
      setTimeout(function () { if (ripple.parentNode) ripple.parentNode.removeChild(ripple); }, 650);
    }, { passive: true });
  });

  /* ---------------------------------------------------------------- prefetch pages on hover or touch */
  feature('prefetch', function () {
    var conn = win.navigator && win.navigator.connection;
    if (conn && (conn.saveData || /2g/.test(conn.effectiveType || ''))) return;
    var support = doc.createElement('link').relList;
    if (!support || !support.supports || !support.supports('prefetch')) return;
    var done = {}, count = 0, timer = null;
    function eligible(a) {
      if (!a || !a.href || a.target === '_blank' || a.hasAttribute('download') || a.getAttribute('data-prefetch') === 'off') return null;
      var url;
      try { url = new URL(a.href, win.location.href); } catch (err) { return null; }
      if (url.origin !== win.location.origin) return null;
      if (url.pathname === win.location.pathname && url.search === win.location.search) return null;
      if (/^\/(staff|files|media|assets|search)(\/|$)/.test(url.pathname) || /\.(pdf|zip|docx?|xlsx?|png|jpe?g|webp|gif)$/i.test(url.pathname)) return null;
      url.hash = '';
      return url.href;
    }
    function prefetch(href) {
      if (!href || done[href] || count >= 12) return;
      done[href] = true; count += 1;
      doc.head.appendChild(el('link', { rel: 'prefetch', href: href, as: 'document' }));
    }
    on(doc, 'pointerover', function (e) {
      if (e.pointerType === 'touch') return;
      var a = e.target.closest ? e.target.closest('a[href]') : null;
      var href = eligible(a);
      clearTimeout(timer);
      if (href) timer = setTimeout(function () { prefetch(href); }, 90);
    }, { passive: true });
    on(doc, 'touchstart', function (e) {
      var a = e.target.closest ? e.target.closest('a[href]') : null;
      prefetch(eligible(a));
    }, { passive: true });
  });

  /* ---------------------------------------------------------------- forms: validation with live feedback */
  feature('validate', function () {
    var forms = $$('form[data-validate]');
    if (!forms.length) return;
    function fields(form) {
      return Array.prototype.filter.call(form.elements, function (f) {
        return f.willValidate && f.type !== 'hidden' && f.type !== 'submit' && f.type !== 'button' && !f.closest('.hp');
      });
    }
    function labelText(field) {
      var label = field.id ? $('label[for="' + field.id + '"]', field.form) : null;
      if (!label) label = field.closest('label');
      var text = label ? label.textContent : (field.getAttribute('aria-label') || field.name || '');
      return text.replace(/\*/g, '').replace(/\s+/g, ' ').trim();
    }
    function message(field) {
      var v = field.validity;
      if (v.valid) return '';
      if (v.valueMissing && field.getAttribute('data-error-required')) return field.getAttribute('data-error-required');
      if ((v.typeMismatch || v.patternMismatch) && field.getAttribute('data-error-format')) return field.getAttribute('data-error-format');
      if (field.getAttribute('data-error')) return field.getAttribute('data-error');
      /* the site's own wording (editable blocks) for the common cases, so the message does not change from browser
         to browser; anything else falls back to the browser's sentence */
      var choice = field.type === 'checkbox' || field.type === 'radio' || field.tagName === 'SELECT';
      if (v.valueMissing && t(choice ? 'fieldChoice' : 'fieldRequired', '')) return t(choice ? 'fieldChoice' : 'fieldRequired', '');
      if (v.typeMismatch && field.type === 'email' && t('fieldEmail', '')) return t('fieldEmail', '');
      if (v.typeMismatch && field.type === 'url' && t('fieldUrl', '')) return t('fieldUrl', '');
      return field.validationMessage || t('fieldInvalid', '');
    }
    function errorNode(field, create) {
      var id = field.getAttribute('data-error-id');
      var node = id ? doc.getElementById(id) : null;
      if (!node && create) {
        var box = field.closest('.field, .form-row') || field.parentNode;
        node = $('.field-error', box);
        if (!node) {
          node = el('p', { 'class': 'field-error' });
          var after = field.closest('.password-field, .input-group, .check, .switch') || field;
          if (after.parentNode === box || box.contains(after)) after.parentNode.insertBefore(node, after.nextSibling); else box.appendChild(node);
        }
        if (!node.id) node.id = uid('err');
        field.setAttribute('data-error-id', node.id);
      }
      return node;
    }
    function describe(field, id, add) {
      var ids = (field.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
      var i = ids.indexOf(id);
      if (add && i === -1) ids.push(id);
      if (!add && i > -1) ids.splice(i, 1);
      if (ids.length) field.setAttribute('aria-describedby', ids.join(' ')); else field.removeAttribute('aria-describedby');
    }
    function check(field, announce) {
      var msg = message(field);
      var node = errorNode(field, !!msg);
      if (msg) {
        var changed = node.textContent !== msg;
        node.textContent = msg;
        node.hidden = false;
        if (changed && announce) { node.classList.remove('is-new'); void node.offsetWidth; node.classList.add('is-new'); }
        field.setAttribute('aria-invalid', 'true');
        field.classList.remove('is-valid');
        describe(field, node.id, true);
      } else {
        if (node) { node.textContent = ''; node.hidden = true; describe(field, node.id, false); }
        field.removeAttribute('aria-invalid');
        var filled = field.type === 'checkbox' || field.type === 'radio' ? false : !!field.value.trim();
        field.classList.toggle('is-valid', filled && field.hasAttribute('data-touched') && (field.required || field.type === 'email' || field.type === 'url' || field.hasAttribute('pattern') || field.hasAttribute('minlength')));
      }
      return !msg;
    }
    forms.forEach(function (form) {
      form.setAttribute('novalidate', '');
      /* server-rendered errors: wire them to their fields */
      fields(form).forEach(function (f) {
        if (f.getAttribute('aria-invalid') === 'true') {
          var box = f.closest('.field, .form-row');
          var node = box ? $('.field-error', box) : null;
          if (node && node.textContent.trim()) { if (!node.id) node.id = uid('err'); f.setAttribute('data-error-id', node.id); describe(f, node.id, true); f.setAttribute('data-touched', ''); }
        }
      });
      on(form, 'focusout', function (e) {
        var f = e.target;
        if (!f.willValidate || f.closest('.hp')) return;
        /* tabbing through an empty field is not a mistake: "required" is reported after the first submit attempt,
           or once the field has held a value. A wrong format is still reported as soon as the field is left. */
        var empty = f.type === 'checkbox' || f.type === 'radio' ? !f.checked : !f.value;
        if (empty && !f.hasAttribute('data-touched') && !form.hasAttribute('data-submit-tried')) return;
        f.setAttribute('data-touched', '');
        check(f, true);
      });
      on(form, 'input', function (e) {
        var f = e.target;
        if (f.willValidate && f.hasAttribute('data-touched')) check(f, false);
      });
      on(form, 'change', function (e) {
        var f = e.target;
        if (f.willValidate && (f.type === 'checkbox' || f.type === 'radio' || f.tagName === 'SELECT')) { f.setAttribute('data-touched', ''); check(f, true); }
      });
      on(form, 'submit', function (e) {
        var bad = [];
        form.setAttribute('data-submit-tried', '');
        fields(form).forEach(function (f) { f.setAttribute('data-touched', ''); if (!check(f, true)) bad.push(f); });
        var old = $('.error-summary[data-generated]', form);
        if (old) old.parentNode.removeChild(old);
        if (!bad.length) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        var list = el('ul');
        bad.forEach(function (f) {
          if (!f.id) f.id = uid('field');
          /* data-error-plain: the field's own message is a whole sentence (the one the server would send: its
             "required" words, or a sentence set with setCustomValidity such as the date order), so the summary
             lists it alone; otherwise "Label: message" */
          var a = el('a', { href: '#' + f.id, text: (f.hasAttribute('data-error-plain') && (f.validity.valueMissing || f.validity.customError) ? '' : labelText(f) + ': ') + message(f) });
          on(a, 'click', function (ev) { ev.preventDefault(); f.focus(); });
          list.appendChild(el('li', {}, [a]));
        });
        /* a form may word its own title like the server does: {count} is the number of fields, and
           data-error-title-one is the wording for exactly one field */
        var title = (bad.length === 1 && form.getAttribute('data-error-title-one')) || form.getAttribute('data-error-title') || t('formErrorTitle', '');
        title = fill(title, { count: bad.length });
        var summary = el('div', { 'class': 'error-summary', role: 'alert', tabindex: '-1', 'data-generated': '' },
          [title ? el('p', { 'class': 'error-summary-title', text: title }) : null, list]);
        /* the summary goes where the server prints its own: in the slot the form names ([data-error-summary]), at
           the top of a staff panel's body (inside its padding), or under the form's heading; otherwise first */
        var slot = $('[data-error-summary]', form);
        var panelBody = null, first = null;
        Array.prototype.forEach.call(form.children, function (child) {
          if (!panelBody && child.classList.contains('admin-panel-body')) panelBody = child;
          if (!first && !(child.tagName === 'INPUT' && (child.type === 'hidden' || child.classList.contains('visually-hidden'))) && !child.classList.contains('hp')) first = child;
        });
        if (slot) slot.insertBefore(summary, slot.firstChild);
        else if (panelBody) panelBody.insertBefore(summary, panelBody.firstChild);
        else if (first && /^(H[1-6]|LEGEND)$/.test(first.tagName)) form.insertBefore(summary, first.nextSibling);
        else form.insertBefore(summary, form.firstChild);
        summary.focus();
        summary.scrollIntoView({ block: 'center', behavior: calm() ? 'auto' : 'smooth' });
      }, true);
    });
  });

  /* ---------------------------------------------------------------- forms: loading state, double-submit guard */
  feature('submit-state', function () {
    on(doc, 'submit', function (e) {
      var form = e.target;
      if (e.defaultPrevented || !form || form.tagName !== 'FORM' || form.method === 'dialog' || form.getAttribute('method') === 'dialog') return;
      if (form.hasAttribute('data-submitting')) { e.preventDefault(); return; }
      if (form.target === '_blank' || form.hasAttribute('data-no-loading')) return;
      form.setAttribute('data-submitting', '');
      /* html.is-submitting: the hook for a page-wide loading state (a :has(form[data-submitting]) test on <body>
         makes every node added or removed in the page restyle the whole document) */
      root.classList.add('is-submitting');
      var btn = e.submitter || $('button[type="submit"], button:not([type]), input[type="submit"]', form);
      if (btn && btn.classList) {
        win.setTimeout(function () {
          btn.classList.add('is-loading');
          btn.setAttribute('aria-busy', 'true');
        }, 0);
      }
      /* a download or a slow response should not lock the form for ever */
      win.setTimeout(function () { release(form); }, 12000);
    });
    function release(form) {
      form.removeAttribute('data-submitting');
      $$('.is-loading', form).forEach(function (b) { b.classList.remove('is-loading'); b.removeAttribute('aria-busy'); });
      if (!$('form[data-submitting]')) root.classList.remove('is-submitting');
    }
    on(win, 'pageshow', function () { $$('form[data-submitting]').forEach(release); root.classList.remove('is-submitting'); });
  });

  /* ---------------------------------------------------------------- forms: small helpers */
  feature('autogrow', function () {
    var areas = $$('textarea[data-autogrow]');
    if (!areas.length) return;
    var grow = function (ta) { ta.style.height = 'auto'; ta.style.height = (ta.scrollHeight + 2) + 'px'; };
    var width;
    /* all boxes at once: one layout for the page, not one per box (a staff search shows hundreds) */
    var growAll = function () {
      width = win.innerWidth;
      keepPlace(areas.filter(function (ta) { return ta.getBoundingClientRect().bottom > 0; })[0], function () {
        areas.forEach(function (ta) { ta.style.height = 'auto'; });
        var heights = areas.map(function (ta) { return ta.scrollHeight; });
        areas.forEach(function (ta, i) { ta.style.height = (heights[i] + 2) + 'px'; });
      });
    };
    areas.forEach(function (ta) { on(ta, 'input', function () { grow(ta); }); });
    on(win, 'resize', debounce(function () { if (win.innerWidth !== width) growAll(); }, 150));   /* a phone's toolbar changes only the height */
    growAll();
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(safe('autogrow', growAll));   /* the web font wraps the text differently */
  });

  feature('char-count', function () {
    $$('[data-char-count]').forEach(function (field) {
      var max = parseInt(field.getAttribute('maxlength') || field.getAttribute('data-char-count'), 10);
      if (!max) return;
      var counter = el('p', { 'class': 'field-counter', id: uid('count'), 'aria-live': 'off' });
      var holder = field.closest('.password-field, .input-group') || field;
      holder.parentNode.insertBefore(counter, holder.nextSibling);
      var ids = (field.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
      ids.push(counter.id);
      field.setAttribute('aria-describedby', ids.join(' '));
      var template = t('charsLeft', '{n}');
      var update = function () {
        var left = max - field.value.length;
        setText(counter, fill(template, { n: left, max: max }));
        var near = left <= Math.max(10, Math.round(max * 0.1));
        counter.classList.toggle('is-near', near && left > 0);
        counter.classList.toggle('is-over', left <= 0);
        counter.setAttribute('aria-live', near ? 'polite' : 'off');
      };
      on(field, 'input', update);
      update();
    });
  });

  feature('password', function () {
    $$('input[data-password-toggle]').forEach(function (input) {
      var wrap = el('span', { 'class': 'password-field' });
      var had = doc.activeElement === input;   // moving a field drops the focus it holds
      input.parentNode.insertBefore(wrap, input);
      wrap.appendChild(input);
      if (had) input.focus();
      var show = t('passwordShow', ''), hide = t('passwordHide', '');
      var btn = el('button', { type: 'button', 'class': 'password-toggle', 'aria-pressed': 'false', 'aria-label': show || input.getAttribute('data-password-toggle') || 'Show' }, [icon('eye', 20)]);
      on(btn, 'click', function () {
        var reveal = input.type === 'password';
        input.type = reveal ? 'text' : 'password';
        btn.setAttribute('aria-pressed', reveal ? 'true' : 'false');
        if (show && hide) btn.setAttribute('aria-label', reveal ? hide : show);
        btn.textContent = '';
        btn.appendChild(icon(reveal ? 'eyeOff' : 'eye', 20));
      });
      wrap.appendChild(btn);
      if (input.form) on(input.form, 'submit', function () { input.type = 'password'; });
    });
    var TESTS = {
      length: function (v, n) { return v.length >= (parseInt(n, 10) || 12); },
      upper: function (v) { return /[A-Z]/.test(v); },
      lower: function (v) { return /[a-z]/.test(v); },
      digit: function (v) { return /\d/.test(v); },
      symbol: function (v) { return /[^A-Za-z0-9]/.test(v); },
      letters: function (v) { return /[A-Za-z]/.test(v); },
      /* at least n different characters: the server's test for "one repeated character or an easy pattern"
         (app/security.py, password_problems) */
      distinct: function (v, n) {
        var seen = {}, count = 0;
        Array.prototype.forEach.call(v, function (ch) { if (!seen['c' + ch]) { seen['c' + ch] = true; count += 1; } });
        return count >= (parseInt(n, 10) || 4);
      }
    };
    $$('input[data-password-rules]').forEach(function (input) {
      var list = $(input.getAttribute('data-password-rules'));
      if (!list) return;
      var rules = $$('[data-rule]', list);
      var update = function () {
        rules.forEach(function (li) {
          var parts = li.getAttribute('data-rule').split(':');
          var test = TESTS[parts[0]];
          var met = test ? test(input.value, parts[1]) : false;
          li.classList.toggle('is-met', met);
          var sr = $('.visually-hidden', li);
          if (sr) sr.textContent = met ? (li.getAttribute('data-met-text') || '') : (li.getAttribute('data-unmet-text') || '');
        });
      };
      on(input, 'input', update);
      update();
    });
    $$('input[data-match]').forEach(function (input) {
      var other = $(input.getAttribute('data-match'));
      if (!other) return;
      var note = el('p', { 'class': 'match-note', 'aria-live': 'polite' });
      (input.closest('.password-field') || input).parentNode.appendChild(note);
      var update = function () {
        if (!input.value) { note.textContent = ''; note.className = 'match-note'; input.setCustomValidity(''); return; }
        var same = input.value === other.value;
        note.textContent = same ? (input.getAttribute('data-match-ok') || t('matchOk', '')) : (input.getAttribute('data-match-no') || t('matchNo', ''));
        note.className = 'match-note ' + (same ? 'is-match' : 'is-mismatch');
        input.setCustomValidity(same ? '' : (input.getAttribute('data-match-no') || t('matchNo', 'No match')));
      };
      on(input, 'input', update);
      on(other, 'input', update);
    });
  });

  feature('unsaved-guard', function () {
    var forms = $$('form[data-unsaved-guard]');
    if (!forms.length) return;
    var dirty = [];
    function snapshot(form) {
      var out = [];
      Array.prototype.forEach.call(form.elements, function (f) {
        if (!f.name || f.type === 'file' || f.name === '_csrf') return;
        if ((f.type === 'checkbox' || f.type === 'radio') && !f.checked) return;
        out.push(f.name + '=' + f.value);
      });
      return out.join('&');
    }
    forms.forEach(function (form) {
      var initial = snapshot(form);
      var status = $('[data-unsaved-status]', form);
      var cleanText = status ? status.textContent : '';
      var mark = safe('unsaved', function () {
        var isDirty = snapshot(form) !== initial || !!$('input[type="file"]', form) && Array.prototype.some.call($$('input[type="file"]', form), function (f) { return f.files && f.files.length; });
        var i = dirty.indexOf(form);
        if (isDirty && i === -1) dirty.push(form);
        if (!isDirty && i > -1) dirty.splice(i, 1);
        form.classList.toggle('is-dirty', isDirty);
        if (status) {
          status.classList.toggle('is-dirty', isDirty);
          status.classList.toggle('is-saved', !isDirty && status.hasAttribute('data-saved'));
          status.textContent = isDirty ? (status.getAttribute('data-dirty-text') || t('unsaved', cleanText)) : cleanText;
        }
        $$('.admin-block', form).forEach(function (block) {
          var changed = Array.prototype.some.call($$('input, select, textarea', block), function (f) {
            if (f.type === 'checkbox' || f.type === 'radio') return f.checked !== f.defaultChecked;
            if (f.tagName === 'SELECT') return Array.prototype.some.call(f.options, function (o) { return o.selected !== o.defaultSelected; });
            return f.type !== 'hidden' && f.type !== 'file' && f.value !== f.defaultValue;
          });
          block.classList.toggle('is-dirty', changed);
        });
      });
      on(form, 'input', mark);
      on(form, 'change', mark);
      on(form, 'submit', function () { var i = dirty.indexOf(form); if (i > -1) dirty.splice(i, 1); });
      on(form, 'reset', function () { setTimeout(mark, 0); });
    });
    win.addEventListener('beforeunload', function (e) {
      if (!dirty.length) return undefined;
      e.preventDefault();
      e.returnValue = '';
      return '';
    });
  });

  /* the size limit of a file input: data-max-mb on the input, or on its drop zone */
  function fileLimitMb(input) {
    var zone = input.closest('[data-dropzone]');
    return parseFloat(input.getAttribute('data-max-mb') || (zone && zone.getAttribute('data-max-mb')) || '0');
  }
  function fileTooBig(input) {
    var max = fileLimitMb(input) * 1048576;
    return max > 0 && Array.prototype.some.call(input.files || [], function (f) { return f.size > max; });
  }
  feature('file-limit', function () {
    function words(input) {
      var box = input.closest('[data-too-big]');
      return (box && box.getAttribute('data-too-big')) || t('fileTooBig', 'This file is larger than the limit');
    }
    on(doc, 'change', function (e) {
      var input = e.target;
      if (!input || input.type !== 'file' || !fileLimitMb(input)) return;
      var msg = fileTooBig(input) ? words(input) : '';
      input.setCustomValidity(msg);
      if (input.closest('[data-dropzone]')) return;      /* the drop zone's file row says it */
      var note = input.nextElementSibling;
      if (!note || !note.hasAttribute('data-file-error')) {
        note = el('p', { 'class': 'field-error', role: 'alert', 'data-file-error': '' });
        input.parentNode.insertBefore(note, input.nextSibling);
      }
      note.textContent = msg;
      note.hidden = !msg;
      if (msg) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid');
    });
    /* the browser, or the validate feature, stops an invalid form; a novalidate form of its own needs this */
    doc.addEventListener('submit', function (e) {
      var form = e.target;
      if (!form.noValidate || form.hasAttribute('data-validate')) return;
      var bad = $$('input[type="file"]', form).filter(fileTooBig)[0];
      if (!bad) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      bad.focus();
    }, true);
  });

  feature('dropzone', function () {
    function size(bytes) {
      if (bytes < 1024) return bytes + ' B';
      if (bytes < 1048576) return Math.max(1, Math.round(bytes / 1024)) + ' KB';
      return (bytes / 1048576).toFixed(1) + ' MB';
    }
    $$('[data-dropzone]').forEach(function (zone) {
      var input = $('input[type="file"]', zone);
      if (!input) return;
      function clear() {
        var old = $('.dropzone-file', zone);
        if (old) old.parentNode.removeChild(old);
        zone.classList.remove('has-file', 'has-error');
      }
      function show() {
        clear();
        var file = input.files && input.files[0];
        if (!file) return;
        var tooBig = fileTooBig(input);
        var row = el('div', { 'class': 'dropzone-file', role: 'status' });
        if (/^image\/(png|jpeg|webp|gif)$/.test(file.type) && win.FileReader) {
          /* a data: address: the security policy (img-src) blocks blob: */
          var thumb = row.appendChild(el('img', { alt: '' })), reader = new FileReader();
          reader.onload = function () { thumb.src = reader.result; };
          reader.readAsDataURL(file);
        }
        var more = input.files.length > 1 ? ' + ' + (input.files.length - 1) : '';
        row.appendChild(el('span', {}, [
          el('span', { 'class': 'dropzone-file-name', text: file.name + more }),
          el('span', { 'class': 'dropzone-file-meta', text: size(file.size) + (tooBig ? '. ' + (zone.getAttribute('data-too-big') || t('fileTooBig', '')) : '') })
        ]));
        var remove = el('button', { type: 'button', 'class': 'btn btn--ghost btn--sm', text: zone.getAttribute('data-remove-label') || t('fileRemove', 'Remove') });
        on(remove, 'click', function () {
          input.value = '';
          clear();
          input.dispatchEvent(new Event('change', { bubbles: true }));
          input.focus();
        });
        row.appendChild(remove);
        zone.appendChild(row);
        zone.classList.add('has-file');
        zone.classList.toggle('has-error', !!tooBig);
      }
      on(input, 'change', show);
      ['dragenter', 'dragover'].forEach(function (type) {
        on(zone, type, function (e) { e.preventDefault(); zone.classList.add('is-dragover'); });
      });
      ['dragleave', 'dragend', 'drop'].forEach(function (type) {
        on(zone, type, function (e) { if (type !== 'dragleave' || !zone.contains(e.relatedTarget)) zone.classList.remove('is-dragover'); });
      });
      on(zone, 'drop', function (e) {
        if (!e.dataTransfer || !e.dataTransfer.files || !e.dataTransfer.files.length) return;
        e.preventDefault();
        try { input.files = e.dataTransfer.files; } catch (err) { return; }
        input.dispatchEvent(new Event('change', { bubbles: true }));
      });
      show();
    });
  });

  feature('form-helpers', function () {
    $$('[data-toggle-hidden]').forEach(function (box) {
      var hidden = $(box.getAttribute('data-toggle-hidden'));
      if (!hidden) return;
      var sync = function () { hidden.value = box.checked ? (box.getAttribute('data-on') || 'on') : (box.getAttribute('data-off') || 'off'); };
      on(box, 'change', sync);
      sync();
    });
    on(doc, 'change', function (e) {
      var f = e.target;
      if (f && f.hasAttribute && f.hasAttribute('data-submit-on-change') && f.form) {
        if (typeof f.form.requestSubmit === 'function') f.form.requestSubmit(); else f.form.submit();
      }
    });
    /* staff event form: preview the date label as the dates change */
    var MONTHS = t('months', 'January,February,March,April,May,June,July,August,September,October,November,December').split(',');
    $$('form[data-date-preview]').forEach(function (form) {
      var out = $(form.getAttribute('data-date-preview'));
      var start = form.elements.starts_on, end = form.elements.ends_on, custom = form.elements.date_label;
      if (!out || !start) return;
      var parse = function (v) { var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v || ''); return m ? { y: +m[1], m: +m[2], d: +m[3], key: v } : null; };
      var word = form.getAttribute('data-range-word') || t('rangeWord', 'to');
      /* data-date-order: the words for an end date before the start date. The preview then shows the start date
         alone instead of swapping the two, and the end field is invalid until the dates are in order. */
      var orderText = form.getAttribute('data-date-order') || '';
      var checking = false, wasWrong = false;
      var update = function () {
        if (checking) return;      /* the input event sent below, so the form's validation reads the end field again */
        var a = parse(start.value), b = end ? parse(end.value) : null, text;
        if (orderText && end && end.setCustomValidity) {
          var wrong = !!(a && b && b.key < a.key);
          end.setCustomValidity(wrong ? orderText : '');
          if (wrong !== wasWrong) { wasWrong = wrong; if (wrong) end.setAttribute('data-touched', ''); checking = true; end.dispatchEvent(new Event('input', { bubbles: true })); checking = false; }
        }
        if (custom && custom.value.trim()) text = custom.value.trim();
        else if (!a) text = form.getAttribute('data-date-empty') || t('dateEmpty', '');
        else {
          if (b && b.key < a.key) { if (orderText) b = null; else { var s = a; a = b; b = s; } }
          if (!b || b.key === a.key) text = MONTHS[a.m - 1] + ' ' + a.d + ', ' + a.y;
          else if (b.y !== a.y) text = MONTHS[a.m - 1] + ' ' + a.d + ', ' + a.y + ' ' + word + ' ' + MONTHS[b.m - 1] + ' ' + b.d + ', ' + b.y;
          else if (b.m !== a.m) text = MONTHS[a.m - 1] + ' ' + a.d + ' ' + word + ' ' + MONTHS[b.m - 1] + ' ' + b.d + ', ' + a.y;
          else text = MONTHS[a.m - 1] + ' ' + a.d + ' ' + word + ' ' + b.d + ', ' + a.y;
        }
        if (out.textContent !== text) { out.textContent = text; out.classList.remove('target-flash'); void out.offsetWidth; if (!calm()) out.classList.add('target-flash'); }
      };
      [start, end, custom].forEach(function (f) { if (f) { on(f, 'input', update); on(f, 'change', update); } });
      update();
    });
  });

  /* ---------------------------------------------------------------- staff forms: fields that follow a choice
     data-show-when="kind=board,lead" on a field's wrapper: the wrapper shows only while the form field named
     "kind" holds one of the values. The field is hidden, never disabled, so its value is still sent and nothing
     is lost when the choice changes back; without JavaScript every field shows.
     data-placeholder-from="kind" + data-placeholders="board=President|lead=Event Lead" on an input: its
     placeholder follows the same kind of choice. */
  feature('show-when', function () {
    $$('[data-show-when]').forEach(function (box) {
      var m = /^([\w.\-]+)=(.*)$/.exec(box.getAttribute('data-show-when') || '');
      var form = box.closest('form');
      var src = m && form ? form.elements[m[1]] : null;
      if (!src || !src.addEventListener) return;
      var values = m[2].split(',');
      var sync = function () { box.hidden = values.indexOf(src.value) === -1; };
      on(src, 'change', sync);
      sync();
    });
    $$('[data-placeholder-from][data-placeholders]').forEach(function (input) {
      var src = input.form ? input.form.elements[input.getAttribute('data-placeholder-from')] : null;
      if (!src || !src.addEventListener) return;
      var map = {};
      input.getAttribute('data-placeholders').split('|').forEach(function (pair) { var i = pair.indexOf('='); if (i > 0) map[pair.slice(0, i)] = pair.slice(i + 1); });
      var sync = function () { if (map[src.value]) input.placeholder = map[src.value]; };
      on(src, 'change', sync);
      sync();
    });
  });

  /* ---------------------------------------------------------------- staff page text: format buttons and live preview
     data-format-bar="#textarea" on a group of buttons, each with data-format="h2|h3|p|strong|em|ul|a": the button
     wraps the selected text of the text box in that tag (a list turns each selected line into an item; a link
     leaves the cursor on its address). data-html-preview="#target" on the text box: the target shows the text as
     the page will, rebuilt from an allow-list of tags with DOM calls only (never markup written into the page). */
  feature('format-bar', function () {
    var BLOCK = { h2: 1, h3: 1, p: 1, ul: 1 };
    $$('[data-format-bar]').forEach(function (bar) {
      var area = $(bar.getAttribute('data-format-bar'));
      if (!area) return;
      on(bar, 'click', function (e) {
        var btn = e.target.closest ? e.target.closest('[data-format]') : null;
        if (!btn || !bar.contains(btn)) return;
        e.preventDefault();
        var tag = btn.getAttribute('data-format');
        var start = area.selectionStart, end = area.selectionEnd, value = area.value;
        if (BLOCK[tag]) {   /* a block format takes whole lines (a selection that starts on a line's end starts on the next) */
          if (start < end && value.charAt(start) === '\n') start += 1;
          while (start > 0 && value.charAt(start - 1) !== '\n') start -= 1;
          while (end < value.length && value.charAt(end) !== '\n') end += 1;
        }
        var picked = value.slice(start, end), text, caretFrom, caretTo;
        var strip = function (line) { return line.replace(/^\s*<(p|h[2-5]|li)>/i, '').replace(/<\/(p|h[2-5]|li)>\s*$/i, '').trim(); };
        if (tag === 'ul') {
          var items = picked.split('\n').map(strip).filter(Boolean);
          if (!items.length) items = [''];
          text = '<ul>\n' + items.map(function (item) { return '  <li>' + item + '</li>'; }).join('\n') + '\n</ul>';
          caretFrom = caretTo = items[0] ? start + text.length : start + 11;
        } else if (tag === 'a') {
          text = '<a href="/">' + picked + '</a>';
          caretFrom = start + 9; caretTo = start + 10;       /* the "/" of the address, ready to be typed over */
        } else {
          var inner = BLOCK[tag] ? strip(picked) : picked;
          text = '<' + tag + '>' + inner + '</' + tag + '>';
          caretFrom = caretTo = inner ? start + text.length : start + tag.length + 2;
        }
        area.focus();
        area.setRangeText(text, start, end, 'end');
        area.setSelectionRange(caretFrom, caretTo);
        area.dispatchEvent(new Event('input', { bubbles: true }));
      });
    });
    var ALLOWED = { P: 1, BR: 1, HR: 1, STRONG: 1, B: 1, EM: 1, I: 1, U: 1, S: 1, SMALL: 1, SUB: 1, SUP: 1, MARK: 1, ABBR: 1, CITE: 1, Q: 1, A: 1,
      UL: 1, OL: 1, LI: 1, DL: 1, DT: 1, DD: 1, H2: 1, H3: 1, H4: 1, H5: 1, BLOCKQUOTE: 1, SPAN: 1, DIV: 1, CODE: 1, PRE: 1,
      TABLE: 1, THEAD: 1, TBODY: 1, TR: 1, TH: 1, TD: 1, CAPTION: 1, FIGURE: 1, FIGCAPTION: 1 };
    var DROPPED = { SCRIPT: 1, STYLE: 1, IFRAME: 1, OBJECT: 1, EMBED: 1, TEMPLATE: 1, NOSCRIPT: 1, TITLE: 1, HEAD: 1 };
    function copyInto(from, to) {
      Array.prototype.forEach.call(from.childNodes, function (node) {
        if (node.nodeType === 3) { to.appendChild(doc.createTextNode(node.nodeValue)); return; }
        if (node.nodeType !== 1 || DROPPED[node.tagName]) return;
        if (!ALLOWED[node.tagName]) { copyInto(node, to); return; }      /* an unknown tag keeps its words only */
        var out = doc.createElement(node.tagName);
        if (node.tagName === 'A') {
          var href = node.getAttribute('href') || '';
          if (/^(https?:\/\/|mailto:|tel:|\/(?!\/)|#)/i.test(href)) out.setAttribute('href', href);
          out.addEventListener('click', function (ev) { ev.preventDefault(); });      /* a preview, not a link */
        }
        if ((node.tagName === 'TH' || node.tagName === 'TD') && /^\d{1,2}$/.test(node.getAttribute('colspan') || '')) out.setAttribute('colspan', node.getAttribute('colspan'));
        copyInto(node, out);
        to.appendChild(out);
      });
    }
    $$('textarea[data-html-preview]').forEach(function (area) {
      var target = $(area.getAttribute('data-html-preview'));
      if (!target || typeof win.DOMParser === 'undefined') return;
      var render = debounce(safe('html-preview', function () {
        var parsed = new win.DOMParser().parseFromString('<!doctype html><body>' + area.value, 'text/html');
        while (target.firstChild) target.removeChild(target.firstChild);
        if (area.value.trim()) copyInto(parsed.body, target);
      }), 160);
      on(area, 'input', render);
    });
  });

  /* ---------------------------------------------------------------- show or hide a target (data-reveal="#id") */
  function slide(node, show) {
    if (calm() || !node.animate) { node.hidden = !show; return; }
    if (show) {
      node.hidden = false;
      var h = node.offsetHeight;
      node.style.overflow = 'hidden';
      node.animate([{ height: '0px', opacity: 0 }, { height: h + 'px', opacity: 1 }], { duration: 260, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' })
        .onfinish = function () { node.style.overflow = ''; };
    } else {
      var from = node.offsetHeight;
      node.style.overflow = 'hidden';
      node.animate([{ height: from + 'px', opacity: 1 }, { height: '0px', opacity: 0 }], { duration: 200, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' })
        .onfinish = function () { node.hidden = true; node.style.overflow = ''; };
    }
  }
  feature('reveal-toggle', function () {
    $$('[data-reveal]').forEach(function (btn) {
      var target = $(btn.getAttribute('data-reveal'));
      if (!target) return;
      if (!target.id) target.id = uid('reveal');
      btn.setAttribute('aria-controls', target.id);
      btn.setAttribute('aria-expanded', target.hidden ? 'false' : 'true');
      var openLabel = btn.getAttribute('data-reveal-label-open'), closeLabel = btn.getAttribute('data-reveal-label-close');
      on(btn, 'click', function (e) {
        e.preventDefault();
        var show = target.hidden;
        slide(target, show);
        btn.setAttribute('aria-expanded', show ? 'true' : 'false');
        if (openLabel && closeLabel) btn.textContent = show ? closeLabel : openLabel;
        if (show) { var first = $('input:not([type="hidden"]), select, textarea', target); if (first) setTimeout(function () { first.focus(); }, 30); }
      });
    });
  });

  /* ---------------------------------------------------------------- accordions (details) */
  feature('accordion', function () {
    var all = $$('details.accordion, details.doc-folder');
    if (!all.length) return;
    all.forEach(function (details) {
      var summary = $('summary', details);
      var body = summary ? summary.nextElementSibling : null;
      if (!summary || !body) return;
      var anim = null;
      on(summary, 'click', function (e) {
        if (calm() || !body.animate) { closeSiblings(details, !details.open); return; }
        e.preventDefault();
        if (anim) anim.cancel();
        if (details.open) {
          var h = body.offsetHeight;
          body.style.overflow = 'hidden';
          anim = body.animate([{ height: h + 'px', opacity: 1 }, { height: '0px', opacity: 0 }], { duration: 220, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' });
          anim.onfinish = function () { details.open = false; body.style.overflow = ''; anim = null; };
        } else {
          closeSiblings(details, true);
          details.open = true;
          var to = body.offsetHeight;
          body.style.overflow = 'hidden';
          anim = body.animate([{ height: '0px', opacity: 0 }, { height: to + 'px', opacity: 1 }], { duration: 300, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
          anim.onfinish = function () { body.style.overflow = ''; anim = null; };
        }
      });
    });
    function closeSiblings(details, opening) {
      var group = details.closest('[data-accordion-group]');
      if (!group || !opening) return;
      $$('details[open]', group).forEach(function (d) { if (d !== details && d.closest('[data-accordion-group]') === group) d.open = false; });
    }
    on(doc, 'toggle', function (e) {
      var d = e.target;
      if (d && d.tagName === 'DETAILS' && d.open) closeSiblings(d, true);
    }, true);
  });

  /* ---------------------------------------------------------------- tabs */
  feature('tabs', function () {
    $$('[data-tabs]').forEach(function (box) {
      var list = $('[role="tablist"]', box);
      if (!list) return;
      var tabs = $$('[role="tab"]', list);
      if (!tabs.length) return;
      var panel = function (tab) { return doc.getElementById(tab.getAttribute('aria-controls')); };
      function select(tab, focus, animate) {
        tabs.forEach(function (tb) {
          var on_ = tb === tab, p = panel(tb);
          tb.setAttribute('aria-selected', on_ ? 'true' : 'false');
          tb.tabIndex = on_ ? 0 : -1;
          if (p) {
            p.hidden = !on_;
            if (on_ && animate) { p.classList.remove('is-entering'); void p.offsetWidth; p.classList.add('is-entering'); }
          }
        });
        if (focus) tab.focus();
        if (tab.scrollIntoView && list.scrollWidth > list.clientWidth) tab.scrollIntoView({ block: 'nearest', inline: 'center' });
      }
      tabs.forEach(function (tab, i) {
        on(tab, 'click', function () { select(tab, false, true); });
        on(tab, 'keydown', function (e) {
          var next = null;
          if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = tabs[(i + 1) % tabs.length];
          else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = tabs[(i - 1 + tabs.length) % tabs.length];
          else if (e.key === 'Home') next = tabs[0];
          else if (e.key === 'End') next = tabs[tabs.length - 1];
          if (next) { e.preventDefault(); select(next, true, true); }
        });
        var p = panel(tab);
        if (p && !p.hasAttribute('tabindex') && !focusables(p).length) p.tabIndex = 0;
      });
      var hash = decodeURIComponent((win.location.hash || '').slice(1));
      var initial = tabs.filter(function (tb) { return hash && tb.getAttribute('aria-controls') === hash; })[0]
        || tabs.filter(function (tb) { return tb.getAttribute('aria-selected') === 'true'; })[0] || tabs[0];
      select(initial, false, false);
    });
  });

  /* ---------------------------------------------------------------- tooltips */
  feature('tooltip', function () {
    var tip = null, owner = null, timer = null;
    function show(target) {
      var text = target.getAttribute('data-tooltip');
      if (!text) return;
      hide();
      owner = target;
      tip = el('div', { 'class': 'tooltip', role: 'tooltip', id: uid('tip'), text: text });
      doc.body.appendChild(tip);
      var described = (target.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
      described.push(tip.id);
      target.setAttribute('aria-describedby', described.join(' '));
      var r = target.getBoundingClientRect(), tr = tip.getBoundingClientRect();
      var top = r.top - tr.height - 8;
      if (top < 8) top = r.bottom + 8;
      tip.style.top = top + 'px';
      tip.style.left = clamp(r.left + r.width / 2 - tr.width / 2, 8, win.innerWidth - tr.width - 8) + 'px';
      win.requestAnimationFrame(function () { if (tip) tip.classList.add('is-visible'); });
    }
    function hide() {
      clearTimeout(timer);
      if (!tip) return;
      if (owner) {
        var ids = (owner.getAttribute('aria-describedby') || '').split(/\s+/).filter(function (i) { return i && i !== tip.id; });
        if (ids.length) owner.setAttribute('aria-describedby', ids.join(' ')); else owner.removeAttribute('aria-describedby');
      }
      if (tip.parentNode) tip.parentNode.removeChild(tip);
      tip = null; owner = null;
    }
    on(doc, 'pointerover', function (e) {
      var target = e.target.closest ? e.target.closest('[data-tooltip]') : null;
      if (!target || target === owner) return;
      clearTimeout(timer);
      timer = setTimeout(function () { show(target); }, 250);
    }, { passive: true });
    on(doc, 'pointerout', function (e) {
      var target = e.target.closest ? e.target.closest('[data-tooltip]') : null;
      if (target && !target.contains(e.relatedTarget)) hide();
    }, { passive: true });
    on(doc, 'focusin', function (e) { var target = e.target.closest ? e.target.closest('[data-tooltip]') : null; if (target) show(target); });
    on(doc, 'focusout', hide);
    on(doc, 'keydown', function (e) { if (e.key === 'Escape') hide(); });
    on(win, 'scroll', hide, { passive: true });
  });

  /* ---------------------------------------------------------------- live filters and sortable tables */
  feature('filters', function () {
    var lists = {};
    function state(sel) {
      if (!lists[sel]) {
        var list = $(sel);
        if (!list) return null;
        lists[sel] = { list: list, text: '', attrs: {}, counts: $$('[data-filter-count="' + sel + '"]'), empty: null };
      }
      return lists[sel];
    }
    function rows(list) {
      if (list.tagName === 'TABLE') return $$('tbody > tr', list);
      if (list.tagName === 'TBODY') return $$(':scope > tr', list);
      /* a list whose rows sit in groups under headings (the Document Library) names its rows: data-filter-rows=".doc-row" */
      if (list.hasAttribute('data-filter-rows')) return $$(list.getAttribute('data-filter-rows'), list);
      return Array.prototype.slice.call(list.children).filter(function (c) { return !c.hasAttribute('data-filter-empty') && c.tagName !== 'TEMPLATE'; });
    }
    function apply(sel) {
      var s = state(sel);
      if (!s) return;
      var words = s.text.toLowerCase().split(/\s+/).filter(Boolean);
      var all = rows(s.list), shown = 0, visible = 0, total = 0, back = [];
      all.forEach(function (row) {
        var hay = (row.getAttribute('data-filter-text') || row.textContent).toLowerCase();
        var ok = words.every(function (w) { return hay.indexOf(w) > -1; });
        if (ok) {
          Object.keys(s.attrs).forEach(function (attr) {
            var want = s.attrs[attr];
            if (!want) return;
            var have = (row.getAttribute('data-' + attr) || '').split(/\s+/);
            if (have.indexOf(want) === -1) ok = false;
          });
        }
        var was = row.classList.contains('is-filtered-out');
        if (was !== !ok) row.classList.toggle('is-filtered-out', !ok);
        if (ok && was) { row.classList.remove('is-filter-in'); back.push(row); }
        /* a row marked data-count-skip (the lunch Q&A) is filtered like the rest but left out of the count */
        var counted = !row.hasAttribute('data-count-skip');
        if (counted) total += 1;
        if (ok) { visible += 1; if (counted) shown += 1; }
      });
      /* the rows that come back settle in together: the list is laid out once for all of them (a layout for each
         returning row made a long list stall while the visitor typed) */
      if (back.length && !calm()) { void s.list.offsetWidth; back.forEach(function (row) { row.classList.add('is-filter-in'); }); }
      /* a group (data-filter-box: a heading and its rows) shows only while one of its rows does */
      $$('[data-filter-box]', s.list).forEach(function (box) {
        box.classList.toggle('is-filtered-out', !all.some(function (row) { return box.contains(row) && !row.classList.contains('is-filtered-out'); }));
      });
      var active = words.length > 0 || Object.keys(s.attrs).some(function (k) { return !!s.attrs[k]; });
      $$('[data-filter-reset="' + sel + '"]').forEach(function (b) { b.hidden = !active; });
      var template = t('filterCount', '{shown} / {total}');
      /* data-count-all-text: the wording while every row shows (a count badge reads "4", then "1 of 4") */
      s.counts.forEach(function (c) { setText(c, fill((shown === total && c.getAttribute('data-count-all-text')) || c.getAttribute('data-count-text') || template, { shown: shown, total: total })); });
      var emptyText = s.list.getAttribute('data-empty-text');
      if (emptyText) {
        if (!s.empty) {
          s.empty = el('p', { 'class': 'empty empty--compact', role: 'status', 'data-filter-empty': '', text: emptyText });
          var resetText = s.list.getAttribute('data-reset-text');
          if (resetText) {
            var again = el('button', { type: 'button', 'class': 'link-arrow', text: resetText });
            on(again, 'click', function () { reset(sel); });
            s.empty.appendChild(doc.createTextNode(' '));
            s.empty.appendChild(again);
          }
          s.empty.hidden = true;
          var host = s.list.tagName === 'TABLE' || s.list.tagName === 'TBODY' ? (s.list.closest('.table-wrap') || s.list.closest('table') || s.list) : s.list;
          host.parentNode.insertBefore(s.empty, host.nextSibling);
        }
        s.empty.hidden = visible > 0;
      }
    }
    /* one button puts the search word, every chip, and every filter list back to "all" */
    function reset(sel) {
      var s = state(sel);
      if (!s) return;
      s.text = '';
      Object.keys(s.attrs).forEach(function (k) { s.attrs[k] = ''; });
      $$('[data-live-filter="' + sel + '"]').forEach(function (input) { input.value = ''; });
      $$('[data-filter-group="' + sel + '"]').forEach(function (group) {
        $$('[data-filter-value]', group).forEach(function (b) { b.setAttribute('aria-pressed', (b.getAttribute('data-filter-value') || '') === '' ? 'true' : 'false'); });
        /* a filter list (select) goes back to its "every" choice too, or it would still name a filter that is off */
        $$('select[data-filter-select]', group).forEach(function (list) { list.value = ''; });
      });
      apply(sel);
      /* the button that was pressed hides itself: focus moves to the filter box, not to nowhere */
      var box = $('[data-live-filter="' + sel + '"]');
      if (box) box.focus();
    }
    $$('[data-filter-reset]').forEach(function (btn) {
      on(btn, 'click', function () { reset(btn.getAttribute('data-filter-reset')); });
    });
    $$('[data-live-filter]').forEach(function (input) {
      var sel = input.getAttribute('data-live-filter');
      var s = state(sel);
      if (!s) return;
      s.text = input.value || '';
      on(input, 'input', function () { s.text = input.value; apply(sel); });
      on(input, 'keydown', function (e) { if (e.key === 'Escape' && input.value) { e.preventDefault(); e.stopPropagation(); input.value = ''; s.text = ''; apply(sel); } });
      if (input.form && !input.form.getAttribute('action')) on(input.form, 'submit', function (e) { e.preventDefault(); });
      apply(sel);
    });
    $$('[data-filter-group]').forEach(function (group) {
      var sel = group.getAttribute('data-filter-group');
      var attr = group.getAttribute('data-filter-attr') || 'kind';
      var s = state(sel);
      if (!s) return;
      var buttons = $$('[data-filter-value]', group);
      var pressed = buttons.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; })[0];
      s.attrs[attr] = pressed ? pressed.getAttribute('data-filter-value') : '';
      on(group, 'click', function (e) {
        var btn = e.target.closest ? e.target.closest('[data-filter-value]') : null;
        if (!btn || !group.contains(btn)) return;
        e.preventDefault();
        buttons.forEach(function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); });
        s.attrs[attr] = btn.getAttribute('data-filter-value') || '';
        apply(sel);
        // A chip row that scrolls sideways (phones): the pressed chip slides to the middle of the row, so a chip
        // tapped at the faded edge is never left half clipped. Only the row scrolls, never the page.
        if (group.scrollWidth > group.clientWidth + 1 && group.scrollBy) {
          var gr = group.getBoundingClientRect(), br = btn.getBoundingClientRect();
          group.scrollBy({ left: (br.left + br.width / 2) - (gr.left + gr.width / 2), behavior: reduceQuery.matches ? 'auto' : 'smooth' });
        }
      });
      on(group, 'change', function (e) {
        if (e.target.tagName !== 'SELECT' || !e.target.hasAttribute('data-filter-select')) return;
        s.attrs[attr] = e.target.value || '';
        apply(sel);
      });
      apply(sel);
    });
  });

  feature('sort-table', function () {
    $$('table[data-sort-table]').forEach(function (table) {
      var heads = $$('thead th[data-sort]', table);
      var tbody = table.tBodies[0];
      if (!heads.length || !tbody) return;
      var status = el('p', { 'class': 'visually-hidden', role: 'status' });
      table.parentNode.insertBefore(status, table.nextSibling);
      heads.forEach(function (th) {
        var index = Array.prototype.indexOf.call(th.parentNode.children, th);
        var type = th.getAttribute('data-sort') || 'text';
        var btn = el('button', { type: 'button', 'class': 'th-sort' });
        while (th.firstChild) btn.appendChild(th.firstChild);
        th.appendChild(btn);
        if (!th.hasAttribute('aria-sort')) th.setAttribute('aria-sort', 'none');
        on(btn, 'click', function () {
          var dir = th.getAttribute('aria-sort') === 'ascending' ? 'descending' : 'ascending';
          heads.forEach(function (h) { h.setAttribute('aria-sort', h === th ? dir : 'none'); });
          var value = function (row) {
            var cell = row.children[index];
            if (!cell) return null;
            var raw = cell.getAttribute('data-sort-value');
            if (raw === null) raw = cell.textContent.trim();
            if (type === 'number') { var n = parseFloat(String(raw).replace(/[^0-9.\-]/g, '')); return isNaN(n) ? null : n; }
            if (type === 'date') { var d = Date.parse(raw); return isNaN(d) ? null : d; }
            return String(raw).trim() ? String(raw).toLowerCase() : null;
          };
          var sorted = Array.prototype.slice.call(tbody.rows).map(function (row, i) { return { row: row, v: value(row), i: i }; });
          sorted.sort(function (a, b) {
            if (a.v === null || b.v === null) return a.v === b.v ? a.i - b.i : (a.v === null ? 1 : -1);   /* blanks last, in both directions */
            var c = (typeof a.v === 'number' && typeof b.v === 'number') ? a.v - b.v : String(a.v).localeCompare(String(b.v), undefined, { numeric: true });
            return (dir === 'ascending' ? c : -c) || a.i - b.i;
          });
          var frag = doc.createDocumentFragment();
          sorted.forEach(function (s) { frag.appendChild(s.row); });
          tbody.appendChild(frag);
          if (!calm()) { tbody.classList.remove('is-filter-in'); void tbody.offsetWidth; tbody.classList.add('is-filter-in'); }
          status.textContent = fill(t('sorted', '{column}: {direction}'), { column: btn.textContent.trim(), direction: dir === 'ascending' ? t('ascending', 'ascending') : t('descending', 'descending') });
        });
      });
    });
    /* Tables that stack into cards on phones (table[data-stack]) keep their table semantics: CSS display values
       other than table drop the implicit roles in browsers, so the roles are stated explicitly. They are correct
       at every width, so they are set once. */
    $$('table[data-stack]').forEach(function (table) {
      table.setAttribute('role', 'table');
      $$(':scope > thead, :scope > tbody, :scope > tfoot', table).forEach(function (g) { g.setAttribute('role', 'rowgroup'); });
      $$(':scope > thead > tr, :scope > tbody > tr, :scope > tfoot > tr', table).forEach(function (tr) {
        tr.setAttribute('role', 'row');
        Array.prototype.forEach.call(tr.children, function (cell) {
          var inHead = tr.parentNode.tagName === 'THEAD';
          cell.setAttribute('role', cell.tagName === 'TH' ? (inHead || cell.getAttribute('scope') === 'col' ? 'columnheader' : 'rowheader') : 'cell');
        });
      });
    });
    /* wide tables that scroll sideways become keyboard-scrollable regions */
    $$('.table-wrap').forEach(function (wrap) {
      if (wrap.scrollWidth <= wrap.clientWidth + 1 || wrap.hasAttribute('tabindex')) return;
      var caption = $('caption', wrap);
      wrap.tabIndex = 0;
      wrap.setAttribute('role', 'region');
      if (caption && !wrap.hasAttribute('aria-label')) wrap.setAttribute('aria-label', caption.textContent.trim());
    });
  });

  /* ---------------------------------------------------------------- countdown */
  feature('countdown', function () {
    var nodes = $$('[data-countdown]');
    if (!nodes.length) return;
    var labels = t('countdownUnits', 'days,hours,minutes,seconds').split(',');
    var singles = t('countdownUnitsOne', 'day,hour,minute,second').split(',');
    /* "1 day", "1 minute": a value of exactly one takes the singular word, in the tiles and in the spoken summary */
    function unitWord(i, value) { return value === 1 && singles[i] ? singles[i] : labels[i]; }
    var items = [];
    nodes.forEach(function (node) {
      var start = Date.parse(node.getAttribute('data-countdown'));
      if (isNaN(start)) return;
      var end = Date.parse(node.getAttribute('data-countdown-end') || '');
      var item = { node: node, start: start, end: isNaN(end) ? start : end, fallback: node.textContent, units: null, mode: '' };
      items.push(item);
    });
    if (!items.length) return;
    function build(item) {
      item.node.textContent = '';
      item.node.classList.add('is-running');
      item.node.setAttribute('role', 'timer');
      item.sr = el('span', { 'class': 'visually-hidden' });
      item.node.appendChild(item.sr);
      item.words = [];
      item.units = labels.slice(0, 4).map(function (label) {
        var num = el('span', { 'class': 'countdown-num', text: '0' });
        var word = el('span', { 'class': 'countdown-label', text: label });
        item.words.push(word);
        item.node.appendChild(el('span', { 'class': 'countdown-unit', 'aria-hidden': 'true' }, [num, word]));
        return num;
      });
    }
    function setMode(item, mode, text) {
      if (item.mode === mode) return;
      item.mode = mode;
      item.node.classList.remove('is-running', 'is-live', 'is-done');
      item.node.removeAttribute('role');
      item.units = null;
      item.node.textContent = '';
      if (mode === 'live') {
        item.node.classList.add('is-live');
        item.node.appendChild(el('span', { 'class': 'chip chip--live chip--lg', text: text }));
      } else {
        item.node.classList.add('is-done');
        item.node.textContent = text;
      }
    }
    var lastMinute = -1;
    function tick() {
      var now = Date.now();
      items.forEach(function (item) {
        var liveText = item.node.getAttribute('data-countdown-live');
        var doneText = item.node.getAttribute('data-countdown-done');
        if (now >= item.start && now <= item.end && liveText) { setMode(item, 'live', liveText); return; }
        if (now >= item.start) { setMode(item, 'done', now > item.end && doneText ? doneText : (liveText && now <= item.end ? liveText : (doneText || item.fallback))); return; }
        if (!item.units) { item.mode = 'running'; build(item); }
        var s = Math.floor((item.start - now) / 1000);
        var parts = [Math.floor(s / 86400), Math.floor((s % 86400) / 3600), Math.floor((s % 3600) / 60), s % 60];
        parts.forEach(function (value, i) {
          var num = item.units[i];
          if (!num) return;
          var text = i === 0 ? String(value) : (value < 10 ? '0' + value : String(value));
          if (num.textContent !== text) {
            setText(num, text);
            if (!calm()) { num.classList.remove('is-tick'); void num.offsetWidth; num.classList.add('is-tick'); }
          }
          var word = item.words && item.words[i];
          if (word && word.textContent !== unitWord(i, value)) setText(word, unitWord(i, value));
        });
        var minute = Math.floor(s / 60);
        if (minute !== lastMinute || !item.sr.textContent) {
          setText(item.sr, parts[0] + ' ' + unitWord(0, parts[0]) + ', ' + parts[1] + ' ' + unitWord(1, parts[1]) + ', ' + parts[2] + ' ' + unitWord(2, parts[2]));
        }
        lastMinute = minute;
      });
    }
    tick();
    var timer = win.setInterval(safe('countdown', tick), 1000);
    on(doc, 'visibilitychange', function () {
      win.clearInterval(timer);
      if (!doc.hidden) { tick(); timer = win.setInterval(safe('countdown', tick), 1000); }
    });
  });

  /* ---------------------------------------------------------------- photo lightbox */
  feature('lightbox', function () {
    var links = $$('a[data-lightbox]');
    if (!links.length || typeof HTMLDialogElement === 'undefined') return;
    var dialog = null, img, caption, count, group = [], index = 0, prevBtn, nextBtn;
    function build() {
      img = el('img', { alt: '' });
      caption = el('p', { 'class': 'lightbox-caption', id: 'lightbox-caption' });
      count = el('span', { 'class': 'lightbox-count', 'aria-live': 'polite' });
      var close = el('button', { type: 'button', 'class': 'lightbox-btn', 'aria-label': t('close', 'Close') }, [icon('close', 22)]);
      prevBtn = el('button', { type: 'button', 'class': 'lightbox-btn lightbox-prev', 'aria-label': t('previous', 'Previous') }, [icon('arrow', 22)]);
      nextBtn = el('button', { type: 'button', 'class': 'lightbox-btn lightbox-next', 'aria-label': t('next', 'Next') }, [icon('arrow', 22)]);
      dialog = el('dialog', { 'class': 'lightbox', 'aria-label': t('photoViewer', 'Photo'), 'aria-describedby': 'lightbox-caption' }, [
        el('div', { 'class': 'lightbox-bar' }, [count, close]),
        el('div', { 'class': 'lightbox-stage' }, [prevBtn, img, nextBtn]),
        caption
      ]);
      on(close, 'click', function () { dialog.close(); });
      on(prevBtn, 'click', function () { show(index - 1); });
      on(nextBtn, 'click', function () { show(index + 1); });
      on(dialog, 'click', function (e) { if (e.target === dialog || e.target.classList.contains('lightbox-stage')) dialog.close(); });
      on(dialog, 'keydown', function (e) {
        if (e.key === 'ArrowRight') { e.preventDefault(); show(index + 1); }
        else if (e.key === 'ArrowLeft') { e.preventDefault(); show(index - 1); }
      });
      on(dialog, 'close', function () { img.removeAttribute('src'); });
      doc.body.appendChild(dialog);
    }
    function show(i) {
      index = (i + group.length) % group.length;
      var link = group[index];
      var thumb = $('img', link);
      var fresh = img.cloneNode(false);
      fresh.src = link.href;
      fresh.alt = thumb ? thumb.alt : '';
      img.parentNode.replaceChild(fresh, img);
      img = fresh;
      var capEl = $('.gallery-caption', link);
      caption.textContent = link.getAttribute('data-caption') || (capEl ? capEl.textContent.trim() : '') || (thumb ? thumb.alt : '');
      count.textContent = group.length > 1 ? (index + 1) + ' / ' + group.length : '';
      prevBtn.hidden = nextBtn.hidden = group.length < 2;
      if (group.length > 1) { var pre = new Image(); pre.src = group[(index + 1) % group.length].href; }
    }
    on(doc, 'click', function (e) {
      var link = e.target.closest ? e.target.closest('a[data-lightbox]') : null;
      if (!link || e.metaKey || e.ctrlKey || e.shiftKey || e.button > 0) return;
      e.preventDefault();
      if (!dialog) build();
      var name = link.getAttribute('data-lightbox');
      group = name ? $$('a[data-lightbox="' + name.replace(/"/g, '') + '"]') : [link];
      if (group.indexOf(link) === -1) group = [link];
      dialog.showModal();
      show(group.indexOf(link));
    });
  });

  /* ---------------------------------------------------------------- toast on demand (data-toast-message) */
  feature('toast-trigger', function () {
    on(doc, 'click', function (e) {
      var target = e.target.closest ? e.target.closest('[data-toast-message]') : null;
      if (!target) return;
      toast(target.getAttribute('data-toast-message'), target.getAttribute('data-toast-kind') || 'info');
    });
  });

  /* ---------------------------------------------------------------- copy to clipboard */
  feature('copy', function () {
    function copy(text) {
      if (win.navigator.clipboard && win.isSecureContext) return win.navigator.clipboard.writeText(text);
      return new Promise(function (resolve, reject) {
        var ta = el('textarea', { 'class': 'visually-hidden', readonly: '' });
        ta.value = text;
        doc.body.appendChild(ta);
        ta.select();
        var ok = false;
        try { ok = doc.execCommand('copy'); } catch (err) { ok = false; }
        doc.body.removeChild(ta);
        if (ok) resolve(); else reject(new Error('copy failed'));
      });
    }
    function run(target) {
      var text = target.getAttribute('data-copy');
      if (!text) return;
      copy(text).then(function () {
        toast(target.getAttribute('data-copy-label') || fill(t('copied', '{text}'), { text: text }), 'success', { duration: 3200 });
      }).catch(function () { /* the link still works as a normal link */ });
    }
    on(doc, 'click', function (e) {
      var target = e.target.closest ? e.target.closest('[data-copy]') : null;
      if (!target || target.getAttribute('data-copy-mode') === 'context') return;
      if (target.tagName === 'A' && (e.metaKey || e.ctrlKey || e.shiftKey)) return;
      e.preventDefault();
      run(target);
    });
    /* links in "context" mode keep their normal click (mailto) and copy on right-click or Shift+C */
    on(doc, 'keydown', function (e) {
      if ((e.key !== 'c' && e.key !== 'C') || !e.shiftKey || e.ctrlKey || e.metaKey) return;
      var a = doc.activeElement;
      if (a && a.hasAttribute && a.hasAttribute('data-copy') && a.tagName === 'A') { e.preventDefault(); run(a); }
    });
  });

  /* ---------------------------------------------------------------- scroll-spy for in-page link lists */
  /* Link strips that scroll sideways on small screens (sub-brand bar, staff section tabs, any [data-scroll-current]):
     the current item is centred in the strip on load, on resize and whenever it changes, so visitors always see
     where they are. Only the strip scrolls, never the page. A strip that would rest part-way along is then moved
     to the nearest position that starts on a whole item (an item's start on the strip's scroll-padding line) and
     still shows the whole current item, so the first visible label is never cut mid-letter at the edge. */
  function stripOf(link) {
    var node = link.parentElement;
    while (node && node !== doc.body) {
      if (node.scrollWidth > node.clientWidth + 1 && /(auto|scroll)/.test(win.getComputedStyle(node).overflowX)) return node;
      node = node.parentElement;
    }
    return null;
  }
  function centreInStrip(link, smooth) {
    var strip = link ? stripOf(link) : null;
    if (!strip) return;
    var lr = link.getBoundingClientRect(), sr = strip.getBoundingClientRect();
    var max = strip.scrollWidth - strip.clientWidth;
    var left = clamp(strip.scrollLeft + lr.left - sr.left - (sr.width - lr.width) / 2, 0, max);
    if (left > 0) {
      var cs = win.getComputedStyle(strip);
      var pad = parseFloat(cs.scrollPaddingLeft) || parseFloat(cs.paddingLeft) || 0;
      var linkStart = strip.scrollLeft + lr.left - sr.left, linkEnd = linkStart + lr.width;
      var end = Math.max(parseFloat(cs.paddingRight) || 0, 40);             /* the widest end fade (styles.css) */
      var best = null;
      Array.prototype.forEach.call(strip.children, function (item) {
        var pos = strip.scrollLeft + item.getBoundingClientRect().left - sr.left - pad;
        if (pos <= 0 || pos > max) return;                                  /* the two ends are whole already */
        if (linkStart < pos + pad - 1 || linkEnd > pos + sr.width - end) return;   /* would hide or fade part of the current item */
        if (best === null || Math.abs(pos - left) < Math.abs(best - left)) best = pos;
      });
      if (best !== null) left = best;
    }
    if (smooth && !calm() && strip.scrollTo) strip.scrollTo({ left: left, behavior: 'smooth' });
    else strip.scrollLeft = left;
  }
  feature('strip-current', function () {
    var SEL = '[data-scrollspy] [aria-current], .admin-nav [aria-current], .admin-nav .is-active, [data-scroll-current] [aria-current]';
    function run() { $$(SEL).forEach(function (link) { centreInStrip(link, false); }); }
    run();
    on(win, 'resize', debounce(run, 150));
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(safe('strip-current', run));
  });

  /* The season strip (CalGames archive, a sideways strip on phones): a tile reached with the keyboard is always whole.
     The browser brings a focused tile just inside the edge, then scroll snapping pulls the strip back to the nearest
     whole tile, which left the focused tile and its focus ring cut at the screen edge. Once the browser has settled,
     a focused tile that is not clear of the start line and of the end fade moves to the start line, which is a snap
     position, so nothing pulls it back. A tile that is already whole does not move. */
  feature('strip-focus', function () {
    $$('.calgames-seasons').forEach(function (strip) {
      function settle(item) {
        if (strip.scrollWidth <= strip.clientWidth + 1 || !item.contains(doc.activeElement)) return;
        var cs = win.getComputedStyle(strip), sr = strip.getBoundingClientRect(), ir = item.getBoundingClientRect();
        var start = parseFloat(cs.scrollPaddingLeft) || parseFloat(cs.paddingLeft) || 0;
        var end = parseFloat(cs.paddingRight) || start;                     /* the end padding is wider than the fade */
        if (ir.left >= sr.left + start - 1 && ir.right <= sr.right - end + 1) return;
        var left = clamp(strip.scrollLeft + ir.left - sr.left - start, 0, strip.scrollWidth - strip.clientWidth);
        if (!calm() && strip.scrollTo) strip.scrollTo({ left: left, behavior: 'smooth' });
        else strip.scrollLeft = left;
      }
      on(strip, 'focusin', function (e) {
        var item = e.target.closest ? e.target.closest('.calgames-season') : null;
        var keyboard = true;                                                /* a tap or click follows the link: nothing to move */
        try { keyboard = e.target.matches(':focus-visible'); } catch (err) { /* older browsers: treat as keyboard */ }
        if (!item || !keyboard) return;
        win.requestAnimationFrame(function () { win.requestAnimationFrame(safe('strip-focus', function () { settle(item); })); });
      });
    });
  });

  /* Scroll edges: a strip or list that scrolls (sideways or down) fades out on a side only while there is more to
     see on that side. Each one carries data-at-start / data-at-end while it rests against that edge (styles.css and
     the page sheets drop the matching fade), so the first and last items, often the current one, are never washed
     out. Opt in with [data-scroll-fade]; the shared strips are listed here. */
  feature('scroll-edges', function () {
    var SEL = '[data-scroll-fade], .subbrand-nav ul, .admin-sidebar .admin-nav, .search-results, .tab-list, .about-subnav ul, .chip-group, .calgames-seasons';
    var nodes = $$(SEL);
    if (!nodes.length) return;
    function flag(node, name, onOff) { if (onOff) node.setAttribute(name, ''); else node.removeAttribute(name); }
    function check(node) {
      var cs = win.getComputedStyle(node);
      /* a sideways strip is judged on its width only (its overflow-y computes to auto too, and a tab's -2px seam
         margin must not count as vertical scrolling); a list that scrolls down is judged on its height */
      var sideways = /(auto|scroll)/.test(cs.overflowX);
      var scrollsX = sideways && node.scrollWidth > node.clientWidth + 1;
      var scrollsY = !sideways && /(auto|scroll)/.test(cs.overflowY) && node.scrollHeight > node.clientHeight + 1;
      var pos = scrollsX ? Math.abs(node.scrollLeft) : scrollsY ? node.scrollTop : 0;
      var max = scrollsX ? node.scrollWidth - node.clientWidth : scrollsY ? node.scrollHeight - node.clientHeight : 0;
      flag(node, 'data-overflow', scrollsX || scrollsY);
      flag(node, 'data-at-start', pos <= 1);
      flag(node, 'data-at-end', pos >= max - 1);
    }
    function owner(n) { return n.matches(SEL) ? n : (n.parentElement ? n.parentElement.closest(SEL) : null); }
    /* the strip and each of its items are watched: an item that grows when the web font arrives changes the overflow
       without changing the strip's own size */
    var ro = win.ResizeObserver ? new ResizeObserver(safe('scroll-edges', function (entries) { entries.forEach(function (e) { var n = owner(e.target); if (n) check(n); }); })) : null;
    var mo = win.MutationObserver ? new MutationObserver(safe('scroll-edges', function (records) {
      records.forEach(function (r) { var n = r.target.closest ? r.target.closest(SEL) : null; if (n) check(n); });
    })) : null;
    nodes.forEach(function (node) {
      on(node, 'scroll', rafThrottle(function () { check(node); }), { passive: true });
      if (ro) { ro.observe(node); Array.prototype.forEach.call(node.children, function (c) { ro.observe(c); }); }
      if (mo) mo.observe(node, { childList: true, subtree: true });
      check(node);
    });
    on(win, 'resize', debounce(function () { nodes.forEach(check); }, 150));
    on(win, 'load', function () { nodes.forEach(check); });
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(safe('scroll-edges', function () { nodes.forEach(check); }));
  });

  /* Scroll-spy for in-page link lists. The current item is the tracked section that holds the reading line
     (just under the sticky chrome), chosen by DOCUMENT position, not by link order. Sections side by side (equal
     tops) resolve to the first in the document; a clicked link stays current until the reader scrolls on. Between
     or after tracked sections nothing is marked; above the first one the page's own item (Overview) is. */
  feature('scrollspy', function () {
    var navs = $$('[data-scrollspy]');
    if (!navs.length) return;
    var here = win.location.pathname.replace(/\/+$/, '') || '/';
    var pairs = [];
    navs.forEach(function (nav) {
      $$('a[href*="#"]', nav).forEach(function (link) {
        var url;
        try { url = new URL(link.href, win.location.href); } catch (err) { return; }
        if (url.origin !== win.location.origin || (url.pathname.replace(/\/+$/, '') || '/') !== here || !url.hash) return;
        var target = doc.getElementById(decodeURIComponent(url.hash.slice(1)));
        if (!target) return;
        /* the region a target stands for: itself when it is a band or section, otherwise the band it sits in */
        var region = target.matches('section, .band, .page-head') ? target : (target.closest('section, .band') || target);
        pairs.push({ nav: nav, link: link, target: target, region: region });
      });
    });
    if (!pairs.length) return;
    var overview = {};
    navs.forEach(function (nav, i) {
      nav._spy = i;
      overview[i] = $('a[aria-current="page"]', nav);
      /* document order decides, whatever order the staff put the links in */
      var mine = pairs.filter(function (p) { return p.nav === nav; });
      mine.sort(function (a, b) {
        if (a.target === b.target) return 0;
        return a.target.compareDocumentPosition(b.target) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1;
      });
      nav._pairs = mine;
    });
    var hold = null, settle = null;
    /* layout position, not the painted one: cards that are still settling in (scroll reveal) are drawn a little
       lower than where they sit, which must not change which side-by-side section wins */
    function docTop(node) { var y = 0; while (node) { y += node.offsetTop; node = node.offsetParent; } return y; }
    function pick(mine, line) {
      var current = null, best = -Infinity, sy = win.pageYOffset || 0;
      mine.forEach(function (p) {
        var top = docTop(p.target) - sy;
        var bottom = Math.max(docTop(p.region) + p.region.offsetHeight, docTop(p.target) + p.target.offsetHeight) - sy;
        if (top > line || bottom <= line) return;
        if (top > best + 2) { best = top; current = p; }
      });
      if (!current) {
        var atEnd = (win.pageYOffset || 0) > 4 && win.innerHeight + win.pageYOffset >= root.scrollHeight - 4;
        var last = mine[mine.length - 1];
        var lt = docTop(last.target) - sy;
        if (atEnd && lt > line && lt < win.innerHeight * 0.75) current = last;
      }
      return current;
    }
    function mark(nav, current, before) {
      var changed = false;
      nav._pairs.forEach(function (p) {
        var is = p === current;
        if (is && p.link.getAttribute('aria-current') !== 'true') { p.link.setAttribute('aria-current', 'true'); changed = true; }
        if (!is && p.link.getAttribute('aria-current') === 'true') p.link.removeAttribute('aria-current');
      });
      var base = overview[nav._spy];
      if (base) {
        var wasOn = base.getAttribute('aria-current') === 'page';
        if (!current && before) { base.setAttribute('aria-current', 'page'); if (!wasOn) changed = true; }
        else base.removeAttribute('aria-current');
      }
      var atTop = !current && before;
      if (changed) centreInStrip(current ? current.link : base, true);
      else if (atTop && !base && nav._atTop === false) centreInStrip(nav._pairs[0].link, true);   /* back above the first section: the strip returns to its start */
      nav._atTop = atTop;
    }
    var update = rafThrottle(function () {
      var line = (chromeLine || 120) + 48;
      if (hold && hold.y !== null && Math.abs((win.pageYOffset || 0) - hold.y) > win.innerHeight * 0.3) hold = null;
      navs.forEach(function (nav) {
        var mine = nav._pairs;
        if (!mine.length) return;
        if (hold && hold.pair.nav === nav) { mark(nav, hold.pair, false); return; }
        var current = pick(mine, line);
        var before = docTop(mine[0].target) - (win.pageYOffset || 0) > line;
        mark(nav, current, before);
      });
    });
    /* a click marks its link at once and keeps it while the page glides there */
    pairs.forEach(function (p) {
      on(p.link, 'click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button > 0) return;
        hold = { pair: p, y: null };
        mark(p.nav, p, false);
        clearTimeout(settle);
        settle = setTimeout(function () { if (hold) hold.y = win.pageYOffset || 0; }, 700);
      });
    });
    on(win, 'scroll', function () {
      if (hold && hold.y === null) {
        clearTimeout(settle);
        settle = setTimeout(function () { if (hold) hold.y = win.pageYOffset || 0; }, 400);
      }
      update();
    }, { passive: true });
    /* the visitor takes over (wheel, touch, a scrolling key): the held link lets go at once and the position decides
       again. A long glide to the target, however slow, can no longer drop the mark halfway. */
    function release() { if (hold) { hold = null; clearTimeout(settle); update(); } }
    on(win, 'wheel', release, { passive: true });
    on(win, 'touchmove', release, { passive: true });
    on(win, 'keydown', function (e) {
      if (/^(ArrowUp|ArrowDown|PageUp|PageDown|Home|End| |Spacebar)$/.test(e.key) && !(e.target && e.target.closest && e.target.closest('input, textarea, select, [contenteditable]'))) release();
    });
    /* an address that already names a section (a link from another page, the header menu, a reload) marks that
       link the way a click does: the landing spot sits a little above the reading line, so position alone marked
       the section before it, or nothing */
    function holdHash() {
      var id = '';
      try { id = decodeURIComponent((win.location.hash || '').slice(1)); } catch (err) { return; }
      if (!id) return;
      var found = pairs.filter(function (p) { return p.target.id === id; });
      if (!found.length) return;
      hold = { pair: found[0], y: null };
      found.forEach(function (p) { mark(p.nav, p, false); });
      clearTimeout(settle);
      settle = setTimeout(function () { if (hold) hold.y = win.pageYOffset || 0; }, 700);
    }
    on(win, 'hashchange', holdHash);
    on(win, 'resize', debounce(update, 150));
    holdHash();
    update();
  });

  /* ---------------------------------------------------------------- social feeds load only on request */
  feature('feeds', function () {
    on(doc, 'click', function (e) {
      var btn = e.target.closest ? e.target.closest('.feed-load') : null;
      if (!btn) return;
      var facade = btn.closest('[data-feed-src]');
      if (!facade) return;
      var src;
      try { src = new URL(facade.getAttribute('data-feed-src')); } catch (err) { return; }
      if (src.protocol !== 'https:') return;
      var box = facade.parentElement;
      if (src.hostname === 'www.facebook.com' && src.pathname === '/plugins/page.php') {
        var w = clamp(Math.floor(box.getBoundingClientRect().width), 180, 500);
        src.searchParams.set('width', String(w));
      }
      var frame = el('iframe', {
        src: src.href, title: facade.getAttribute('data-feed-title') || '', loading: 'lazy', tabindex: '0',
        referrerpolicy: 'strict-origin-when-cross-origin', allow: 'clipboard-write; encrypted-media; picture-in-picture; web-share', allowfullscreen: ''
      });
      if (src.hostname !== 'www.facebook.com' && src.hostname !== 'www.youtube-nocookie.com') {
        frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-popups');
      }
      var loading = el('div', { 'class': 'skeleton', role: 'status' }, [el('span', { 'class': 'visually-hidden', text: facade.getAttribute('data-text-loading') || '' })]);
      loading.style.height = '220px';
      box.classList.add('is-loading');
      frame.hidden = true;
      var settled = false;
      var done = function (ok) {
        if (settled) return;
        settled = true;
        box.classList.remove('is-loading');
        if (loading.parentNode) loading.parentNode.removeChild(loading);
        frame.hidden = false;
        if (!ok) {
          var note = facade.getAttribute('data-text-blocked');
          if (note) box.appendChild(el('p', { 'class': 'feed-note feed-empty', role: 'status', text: note }));
        }
        frame.focus({ preventScroll: true });
      };
      on(frame, 'load', function () { done(true); });
      setTimeout(function () { done(false); }, 9000);
      facade.hidden = true;
      box.appendChild(loading);
      box.appendChild(frame);
    });
  });

  /* ---------------------------------------------------------------- details used as a menu
     <details data-close-on-pick>: closes when a link inside is picked, on Escape (focus goes back to its summary),
     and on a click or focus anywhere outside it. Without JavaScript it is a plain disclosure. */
  feature('details-menu', function () {
    var menus = $$('details[data-close-on-pick]');
    if (!menus.length) return;
    function closeOthers(e) { menus.forEach(function (d) { if (d.open && !d.contains(e.target)) d.open = false; }); }
    menus.forEach(function (d) {
      on(d, 'click', function (e) { if (e.target.closest && e.target.closest('a[href]')) d.open = false; });
      on(d, 'keydown', function (e) {
        if (e.key !== 'Escape' || !d.open) return;
        d.open = false;
        var summary = $('summary', d);
        if (summary) summary.focus();
      });
    });
    on(doc, 'click', closeOthers);
    on(doc, 'focusin', closeOthers);
  });

  /* ---------------------------------------------------------------- staff list editor (list blocks) */
  feature('list-editor', function () {
    $$('[data-list-editor]').forEach(function (editor) {
      var rowsBox = $('[data-list-rows]', editor);
      var template = $('template[data-list-template]', editor);
      var addBtn = $('[data-list-add]', editor);
      var countNode = $('[data-list-count]', editor);
      if (!rowsBox) return;
      var min = parseInt(editor.getAttribute('data-list-min') || '0', 10) || 0;
      var max = parseInt(editor.getAttribute('data-list-max') || '0', 10) || 0;
      var serial = Date.now() % 100000;
      function rows() { return $$(':scope > [data-list-row]', rowsBox); }
      function changed() {
        var all = rows();
        all.forEach(function (row, i) {
          $$('[data-list-position]', row).forEach(function (f) { f.value = String(i + 1); });
          row.setAttribute('data-index', String(i));
          /* the first row cannot move up and the last cannot move down: the buttons say so to everyone */
          var up = $('[data-list-up]', row), down = $('[data-list-down]', row);
          if (up) up.disabled = i === 0;
          if (down) down.disabled = i === all.length - 1;
          /* row controls name their position: data-aria-template="Move X up, item {n} of {total}" */
          $$('[data-aria-template]', row).forEach(function (b) { b.setAttribute('aria-label', fill(b.getAttribute('data-aria-template'), { n: i + 1, total: all.length })); });
        });
        if (addBtn && max) addBtn.disabled = all.length >= max;
        $$('[data-list-remove]', rowsBox).forEach(function (b) { b.disabled = all.length <= min; });
        if (countNode) countNode.textContent = fill(countNode.getAttribute('data-count-text') || t('listCount', '{n}'), { n: all.length, max: max || '' });
        editor.dispatchEvent(new Event('input', { bubbles: true }));
      }
      function flash(row, cls) {
        row.classList.remove(cls); void row.offsetWidth; row.classList.add(cls);
        setTimeout(function () { row.classList.remove(cls); }, 1300);
      }
      function move(row, dir, keepFocus) {
        var all = rows(), i = all.indexOf(row), j = i + dir;
        if (j < 0 || j >= all.length) return;
        if (dir < 0) rowsBox.insertBefore(row, all[j]); else rowsBox.insertBefore(all[j], row);
        flash(row, 'is-moved');
        changed();
        var status = $('[data-list-status]', editor);
        if (status && editor.getAttribute('data-moved-text')) status.textContent = fill(editor.getAttribute('data-moved-text'), { n: j + 1, total: all.length });
        /* a button that just became unavailable (the row reached an end) hands focus to its neighbour */
        if (keepFocus && keepFocus.disabled) keepFocus = $(dir < 0 ? '[data-list-down]' : '[data-list-up]', row) || keepFocus;
        if (keepFocus && keepFocus.focus) keepFocus.focus();
      }
      on(addBtn, 'click', function (e) {
        if (e && e.preventDefault) e.preventDefault(); /* the button is a real submit for the no-JavaScript path */
        if (!template || (max && rows().length >= max)) return;
        serial += 1;
        var holder = doc.createElement('div');
        holder.appendChild(template.content.cloneNode(true));
        $$('[id], [for], [name], [aria-describedby], [aria-labelledby], [data-reveal], [data-toggle-hidden]', holder).forEach(function (n) {
          ['id', 'for', 'name', 'aria-describedby', 'aria-labelledby', 'data-reveal', 'data-toggle-hidden'].forEach(function (a) {
            var v = n.getAttribute(a);
            if (v && v.indexOf('__INDEX__') > -1) n.setAttribute(a, v.replace(/__INDEX__/g, 'n' + serial));
          });
        });
        var row = $('[data-list-row]', holder);
        if (!row) return;
        rowsBox.appendChild(row);
        flash(row, 'is-new');
        changed();
        var first = $('input:not([type="hidden"]), textarea, select', row);
        if (first) first.focus();
      });
      on(rowsBox, 'click', function (e) {
        var btn = e.target.closest ? e.target.closest('[data-list-remove], [data-list-up], [data-list-down]') : null;
        if (!btn) return;
        var row = btn.closest('[data-list-row]');
        if (!row || row.parentNode !== rowsBox) return;
        e.preventDefault();
        if (btn.hasAttribute('data-list-up')) { move(row, -1, btn); return; }
        if (btn.hasAttribute('data-list-down')) { move(row, 1, btn); return; }
        if (rows().length <= min) return;
        var next = row.nextElementSibling, parent = rowsBox;
        parent.removeChild(row);
        changed();
        var focusTo = (next && $('[data-list-remove]', next)) || addBtn;
        if (focusTo) focusTo.focus();
        var removed = toast(editor.getAttribute('data-removed-text') || t('rowRemoved', ''), 'info', {
          duration: 7000,
          returnFocus: focusTo,
          action: { label: editor.getAttribute('data-undo-text') || t('undo', 'Undo'), run: function () {
            parent.insertBefore(row, next && next.parentNode === parent ? next : null); flash(row, 'is-moved'); changed();
            var back = $('[data-list-remove]', row);
            if (back) back.focus();
          } }
        });
        /* a click with no pointer (detail 0) came from the keyboard: Undo is out of Tab's reach, so go to it */
        var undo = e.detail === 0 && removed && $('.linklike', removed.node);
        if (undo) undo.focus();
      });
      /* keyboard reorder on the handle, pointer drag to reorder */
      on(rowsBox, 'keydown', function (e) {
        var handle = e.target.closest ? e.target.closest('[data-list-handle]') : null;
        if (!handle || (e.key !== 'ArrowUp' && e.key !== 'ArrowDown')) return;
        e.preventDefault();
        move(handle.closest('[data-list-row]'), e.key === 'ArrowUp' ? -1 : 1, handle);
      });
      var drag = null;
      on(rowsBox, 'pointerdown', function (e) {
        var handle = e.target.closest ? e.target.closest('[data-list-handle]') : null;
        if (!handle || e.button > 0) return;
        var row = handle.closest('[data-list-row]');
        if (!row || row.parentNode !== rowsBox) return;
        drag = { row: row, handle: handle, id: e.pointerId, moved: false };
        try { handle.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      });
      on(rowsBox, 'pointermove', function (e) {
        if (!drag || e.pointerId !== drag.id) return;
        drag.moved = true;
        drag.row.classList.add('is-dragging');
        var over = null;
        rows().forEach(function (r) {
          r.classList.remove('is-drop-target');
          if (r === drag.row) return;
          var rect = r.getBoundingClientRect();
          if (e.clientY >= rect.top && e.clientY <= rect.bottom) over = { row: r, before: e.clientY < rect.top + rect.height / 2 };
        });
        drag.over = over;
        if (over) over.row.classList.add('is-drop-target');
      });
      var endDrag = function (e) {
        if (!drag || (e && e.pointerId !== drag.id)) return;
        var d = drag; drag = null;
        d.row.classList.remove('is-dragging');
        rows().forEach(function (r) { r.classList.remove('is-drop-target'); });
        if (d.moved && d.over && e.type !== 'pointercancel') {
          rowsBox.insertBefore(d.row, d.over.before ? d.over.row : d.over.row.nextSibling);
          flash(d.row, 'is-moved');
          changed();
        }
      };
      on(rowsBox, 'pointerup', endDrag);
      on(rowsBox, 'pointercancel', endDrag);
      var all0 = rows();
      all0.forEach(function (row, i) { row.setAttribute('data-index', String(i)); });
      if (addBtn && max) addBtn.disabled = all0.length >= max;
      if (countNode) countNode.textContent = fill(countNode.getAttribute('data-count-text') || t('listCount', '{n}'), { n: all0.length, max: max || '' });
    });
  });

  /* ---------------------------------------------------------------- hero brand artwork
     A field of gold nodes joined by faceted lines on Night Purple. It follows the pointer and the
     scroll position, pauses when off screen or in a background tab, and is one still frame when the
     visitor prefers reduced motion. Colours are read from the stylesheet tokens. */
  feature('hero-art', function () {
    var canvas = $('canvas[data-hero-art]');
    if (!canvas || !canvas.getContext) return;
    var ctx = canvas.getContext('2d');
    if (!ctx) return;
    var gold = token('--gold-rgb') || '255 184 28';
    var white = token('--white-rgb') || '255 255 255';
    var host = canvas.parentElement;
    var W = 0, H = 0, dpr = 1, nodes = [], running = false, visible = true, raf = 0;
    var pointer = { x: -9999, y: -9999, active: false };
    var scrollShift = 0, last = 0;
    var seed = 20030;
    function rand() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }
    function setup() {
      var rect = host.getBoundingClientRect();
      W = Math.max(1, Math.round(rect.width)); H = Math.max(1, Math.round(rect.height));
      dpr = Math.min(win.devicePixelRatio || 1, 2);
      canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      seed = 20030;
      var count = clamp(Math.round((W * H) / 21000), 18, 110);
      nodes = [];
      for (var i = 0; i < count; i += 1) {
        var depth = 0.35 + rand() * 0.65;
        nodes.push({
          x: rand() * W, y: rand() * H, ox: 0, oy: 0,
          vx: (rand() - 0.5) * 0.16 * depth, vy: (rand() - 0.5) * 0.16 * depth,
          r: 1.4 + depth * 3.2, depth: depth, gold: rand() < 0.62, phase: rand() * Math.PI * 2
        });
      }
    }
    function draw(time) {
      ctx.clearRect(0, 0, W, H);
      var link = clamp(Math.sqrt(W * H) / 6.2, 96, 210);
      var i, j, a, b, dx, dy, d;
      for (i = 0; i < nodes.length; i += 1) {
        a = nodes[i];
        a.px = a.x + a.ox;
        a.py = a.y + a.oy - scrollShift * a.depth;
      }
      /* faceted lines, with a faint fill on the tightest triangles */
      for (i = 0; i < nodes.length; i += 1) {
        a = nodes[i];
        var near = [];
        for (j = i + 1; j < nodes.length; j += 1) {
          b = nodes[j];
          dx = a.px - b.px; dy = a.py - b.py; d = Math.sqrt(dx * dx + dy * dy);
          if (d > link) continue;
          var alpha = (1 - d / link) * 0.34 * Math.min(a.depth, b.depth);
          ctx.strokeStyle = 'rgb(' + ((a.gold && b.gold) ? gold : white) + ' / ' + alpha.toFixed(3) + ')';
          ctx.lineWidth = 1;
          ctx.beginPath(); ctx.moveTo(a.px, a.py); ctx.lineTo(b.px, b.py); ctx.stroke();
          if (d < link * 0.62) near.push(b);
        }
        if (near.length >= 2) {
          ctx.fillStyle = 'rgb(' + (a.gold ? gold : white) + ' / ' + (0.035 * a.depth).toFixed(3) + ')';
          ctx.beginPath(); ctx.moveTo(a.px, a.py); ctx.lineTo(near[0].px, near[0].py); ctx.lineTo(near[1].px, near[1].py); ctx.closePath(); ctx.fill();
        }
      }
      /* lines reach for the pointer */
      if (pointer.active) {
        for (i = 0; i < nodes.length; i += 1) {
          a = nodes[i];
          dx = a.px - pointer.x; dy = a.py - pointer.y; d = Math.sqrt(dx * dx + dy * dy);
          if (d < link * 1.25) {
            ctx.strokeStyle = 'rgb(' + gold + ' / ' + ((1 - d / (link * 1.25)) * 0.5).toFixed(3) + ')';
            ctx.lineWidth = 1.2;
            ctx.beginPath(); ctx.moveTo(a.px, a.py); ctx.lineTo(pointer.x, pointer.y); ctx.stroke();
          }
        }
      }
      for (i = 0; i < nodes.length; i += 1) {
        a = nodes[i];
        var pulse = 0.82 + 0.18 * Math.sin((time || 0) / 1400 + a.phase);
        var o = (a.gold ? 0.92 : 0.5) * a.depth * pulse;
        if (a.gold) {
          ctx.fillStyle = 'rgb(' + gold + ' / ' + (o * 0.16).toFixed(3) + ')';
          ctx.beginPath(); ctx.arc(a.px, a.py, a.r * 2.6, 0, Math.PI * 2); ctx.fill();
        }
        ctx.fillStyle = 'rgb(' + (a.gold ? gold : white) + ' / ' + o.toFixed(3) + ')';
        ctx.beginPath(); ctx.arc(a.px, a.py, a.r, 0, Math.PI * 2); ctx.fill();
      }
    }
    function step(time) {
      raf = 0;
      if (!running) return;
      var dt = clamp((time - last) / 16.7, 0.2, 3); last = time;
      scrollShift = clamp((win.pageYOffset || 0) * 0.22, 0, 260);
      for (var i = 0; i < nodes.length; i += 1) {
        var n = nodes[i];
        n.x += n.vx * dt; n.y += n.vy * dt;
        if (n.x < -20) n.x = W + 20; else if (n.x > W + 20) n.x = -20;
        if (n.y < -20) n.y = H + 20; else if (n.y > H + 20) n.y = -20;
        var tx = 0, ty = 0;
        if (pointer.active) {
          var dx = (n.x + n.ox) - pointer.x, dy = (n.y + n.oy) - pointer.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
          var reach = 190;
          if (d < reach) { var f = (1 - d / reach) * 26 * n.depth; tx = (dx / d) * f; ty = (dy / d) * f; }
        }
        n.ox += (tx - n.ox) * 0.08 * dt; n.oy += (ty - n.oy) * 0.08 * dt;
      }
      draw(time);
      raf = win.requestAnimationFrame(safe('hero-art', step));
    }
    function start() {
      if (running || calm() || !visible || doc.hidden) return;
      running = true; last = win.performance.now();
      raf = win.requestAnimationFrame(safe('hero-art', step));
    }
    function stop() { running = false; if (raf) win.cancelAnimationFrame(raf); raf = 0; }
    setup();
    draw(0);
    on(win, 'resize', debounce(function () { setup(); draw(0); }, 160));
    on(host, 'pointermove', function (e) {
      if (e.pointerType === 'touch') return;
      var rect = canvas.getBoundingClientRect();
      pointer.x = e.clientX - rect.left; pointer.y = e.clientY - rect.top; pointer.active = true;
    }, { passive: true });
    on(host, 'pointerleave', function () { pointer.active = false; }, { passive: true });
    /* the scroll position is taken in the frame that draws it (step), where the browser has it ready: read in the
       scroll event it forced the pending style work of the page to run there and then */
    if (win.IntersectionObserver) {
      new IntersectionObserver(safe('hero-art', function (entries) {
        visible = entries[0].isIntersecting;
        if (visible) start(); else stop();
      }), { threshold: 0.02 }).observe(canvas);
    }
    on(doc, 'visibilitychange', function () { if (doc.hidden) stop(); else start(); });
    var onMotion = safe('hero-art', function () { if (calm()) { stop(); scrollShift = 0; draw(0); } else start(); });
    if (reduceQuery.addEventListener) reduceQuery.addEventListener('change', onMotion);
    start();
  });

  /* ---------------------------------------------------------------- start */
  function start() {
    features.forEach(function (f) {
      try { f[1](); } catch (err) { report(f[0], err); }
    });
    root.classList.add('js-ready');
  }
  win.WRRF = { toast: toast, confirm: confirmDialog };
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', start); else start();
})();
