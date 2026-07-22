/* ==========================================================================
   WRRF — shared site behavior
   Vanilla JS, no dependencies. Loaded with `defer` on every page.
   ========================================================================== */

(function () {
    'use strict';

    /* ----------------------------------------------------------------------
       1. Mobile hamburger menu
       ---------------------------------------------------------------------- */
    function initNavToggle() {
        var toggle = document.querySelector('.nav-toggle');
        var nav = document.querySelector('.main-nav');
        if (!toggle || !nav) return;

        toggle.addEventListener('click', function () {
            var isOpen = nav.classList.toggle('is-open');
            toggle.setAttribute('aria-expanded', String(isOpen));
        });

        // Close the menu when a real link is followed
        nav.addEventListener('click', function (e) {
            var link = e.target.closest('a');
            if (link && link.getAttribute('href') !== '#') {
                nav.classList.remove('is-open');
                toggle.setAttribute('aria-expanded', 'false');
            }
        });

        // Reset state when resizing back up to desktop
        var lastWide = window.innerWidth > 1300;
        window.addEventListener('resize', function () {
            var wide = window.innerWidth > 1300;
            if (wide !== lastWide) {
                lastWide = wide;
                nav.classList.remove('is-open');
                toggle.setAttribute('aria-expanded', 'false');
                closeAllDropdowns();
            }
        });
    }

    /* ----------------------------------------------------------------------
       2. Dropdowns
       Desktop: CSS :hover handles it.
       Mobile:  tapping the button toggles .is-open on the .dropdown.
       ---------------------------------------------------------------------- */
    function closeAllDropdowns() {
        document.querySelectorAll('.dropdown.is-open').forEach(function (d) {
            d.classList.remove('is-open');
            var btn = d.querySelector('.dropbtn');
            if (btn) btn.setAttribute('aria-expanded', 'false');
        });
    }

    function initDropdowns() {
        document.querySelectorAll('.dropdown').forEach(function (drop) {
            var btn = drop.querySelector('.dropbtn');
            if (!btn) return;

            btn.setAttribute('aria-expanded', 'false');

            btn.addEventListener('click', function (e) {
                e.preventDefault();
                e.stopPropagation();
                var wasOpen = drop.classList.contains('is-open');
                closeAllDropdowns();
                if (!wasOpen) {
                    drop.classList.add('is-open');
                    btn.setAttribute('aria-expanded', 'true');
                }
            });
        });

        // Click outside closes any open dropdown
        document.addEventListener('click', function (e) {
            if (!e.target.closest('.dropdown')) closeAllDropdowns();
        });

        // Escape closes dropdowns and the lightbox
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') {
                closeAllDropdowns();
                closeLightbox();
            }
        });
    }

    /* ----------------------------------------------------------------------
       3. Active nav highlighting
       Marks the nav link matching the current file name.
       ---------------------------------------------------------------------- */
    function initActiveNav() {
        var path = window.location.pathname.split('/').pop() || 'index.html';
        document.querySelectorAll('.main-nav a').forEach(function (a) {
            var href = a.getAttribute('href');
            if (!href || href === '#' || href.indexOf('http') === 0) return;
            if (href.split('/').pop() === path) {
                a.classList.add('is-active');
                a.setAttribute('aria-current', 'page');
            }
        });
    }

    /* ----------------------------------------------------------------------
       4. Site search
       No backend, so this hands the query off to a Google site: search.
       Swap the handler here if a real search service is added later.
       ---------------------------------------------------------------------- */
    function initSearch() {
        // The search box is now a real form that GETs /search on the server.
        // Nothing to intercept — let the browser submit it normally.
    }

    /* ----------------------------------------------------------------------
       5. Photo gallery lightbox
       Any .gallery-item that wraps an <img> opens full size on click.
       Placeholder tiles are skipped.
       ---------------------------------------------------------------------- */
    var lightboxEl = null;

    function ensureLightbox() {
        if (lightboxEl) return lightboxEl;

        lightboxEl = document.createElement('div');
        lightboxEl.className = 'lightbox';
        lightboxEl.setAttribute('role', 'dialog');
        lightboxEl.setAttribute('aria-modal', 'true');
        lightboxEl.setAttribute('aria-label', 'Photo viewer');
        lightboxEl.innerHTML =
            '<button class="lightbox-close" type="button" aria-label="Close photo viewer">&times;</button>' +
            '<img alt="">' +
            '<p class="lightbox-caption"></p>';

        lightboxEl.addEventListener('click', function (e) {
            if (e.target === lightboxEl || e.target.closest('.lightbox-close')) {
                closeLightbox();
            }
        });

        document.body.appendChild(lightboxEl);
        return lightboxEl;
    }

    function openLightbox(src, caption, alt) {
        var lb = ensureLightbox();
        var img = lb.querySelector('img');
        img.src = src;
        img.alt = alt || caption || '';
        lb.querySelector('.lightbox-caption').textContent = caption || '';
        lb.classList.add('is-open');
        document.body.style.overflow = 'hidden';
        lb.querySelector('.lightbox-close').focus();
    }

    function closeLightbox() {
        if (!lightboxEl) return;
        lightboxEl.classList.remove('is-open');
        document.body.style.overflow = '';
    }

    function initGallery() {
        var galleries = document.querySelectorAll('.gallery');
        if (!galleries.length) return;

        galleries.forEach(function (gallery) {
            gallery.addEventListener('click', function (e) {
                var item = e.target.closest('.gallery-item');
                if (!item || item.classList.contains('is-placeholder')) return;

                var img = item.querySelector('img');
                if (!img) return;

                var full = item.dataset.full || img.currentSrc || img.src;
                var capEl = item.querySelector('.gallery-caption');
                openLightbox(full, capEl ? capEl.textContent.trim() : '', img.alt);
            });
        });
    }

    /* ----------------------------------------------------------------------
       6. Contact / volunteer form
       Client-side validation only. There is no backend on a static host, so
       on success this builds a mailto: draft. To wire up a real submission
       endpoint (Formspree, Netlify Forms, Google Apps Script, etc.), replace
       the body of sendForm() below.
       ---------------------------------------------------------------------- */
    function sendForm(form, data) {
        var to = form.dataset.mailto || 'wrrf.info@wrrf.org';
        var subject = '[' + (data.topic || 'Website') + '] ' + (data.subject || 'Message from wrrf.org');
        var lines = [
            'Name: ' + (data.name || ''),
            'Email: ' + (data.email || ''),
            data.team ? 'Team / Organization: ' + data.team : null,
            data.topic ? 'Topic: ' + data.topic : null,
            '',
            data.message || ''
        ].filter(Boolean);

        window.location.href = 'mailto:' + to +
            '?subject=' + encodeURIComponent(subject) +
            '&body=' + encodeURIComponent(lines.join('\n'));
    }

    function initForms() {
        document.querySelectorAll('form[data-wrrf-form]').forEach(function (form) {
            var status = form.querySelector('.form-status');

            function setStatus(message, type) {
                if (!status) return;
                status.textContent = message;
                status.className = 'form-status is-visible is-' + type;
            }

            form.addEventListener('submit', function (e) {
                e.preventDefault();

                var data = {};
                var missing = [];

                Array.prototype.forEach.call(form.elements, function (el) {
                    if (!el.name) return;
                    data[el.name] = (el.value || '').trim();
                    if (el.required && !data[el.name]) {
                        missing.push(el.dataset.label || el.name);
                    }
                });

                if (missing.length) {
                    setStatus('Please fill in: ' + missing.join(', ') + '.', 'error');
                    return;
                }

                if (data.email && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(data.email)) {
                    setStatus('Please enter a valid email address.', 'error');
                    return;
                }

                // Honeypot — bots fill hidden fields, humans do not
                if (data.website) return;

                setStatus('Opening your email client with this message ready to send…', 'success');
                sendForm(form, data);
            });
        });
    }

    /* ----------------------------------------------------------------------
       7. Footer year
       ---------------------------------------------------------------------- */
    function initYear() {
        var year = String(new Date().getFullYear());
        document.querySelectorAll('[data-current-year]').forEach(function (el) {
            el.textContent = year;
        });
    }

    /* ---------------------------------------------------------------------- */
    function init() {
        initNavToggle();
        initDropdowns();
        initActiveNav();
        initSearch();
        initGallery();
        initForms();
        initYear();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
