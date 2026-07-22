'use strict';

const express = require('express');
const path = require('path');
const fs = require('fs');
const rateLimit = require('express-rate-limit');
const { all, get, run, audit, paths } = require('../db');
const { verifyCsrf } = require('../middleware');
const { search } = require('../search');
const { sendContactNotification } = require('../mailer');
const { getBlocks } = require('../helpers');

const router = express.Router();

/* Friendly <title>/description per static route. */
const META = {
  '/': ['Home', 'Western Region Robotics Forum — STEM education through off-season robotics competitions, conferences, and workshops.'],
  '/calgames': ['CalGames 2026', 'CalGames 2026 runs October 16–18 at Woodside High School — a FIRST Robotics off-season event presented by WRRF.'],
  '/calgames-2025': ['CalGames 2025', 'Recap of CalGames 2025 at Woodside High School.'],
  '/calgames-archive': ['CalGames Archive', 'Every CalGames off-season competition hosted by WRRF since 2008.'],
  '/conference': ['WRRF Conference', 'A learning and networking event for middle and high school robotics students and mentors across Northern California.'],
  '/conference-2025': ['Conference 2025', 'Session archive for the 2025 WRRF Conference at Notre Dame High School, San Jose.'],
  '/conference-archive': ['Past Conferences', 'An archive of past WRRF Conferences and Workshops.'],
  '/about': ['About', 'WRRF is a California 501(c)(3) nonprofit formed in 2003 to improve STEM education for K–16 students.'],
  '/resources': ['Resources', 'References, guides, and links for robotics teams.'],
  '/volunteer': ['Volunteer', 'Volunteer with WRRF at CalGames, the Conference, and year-round.'],
  '/store': ['Merch Store', 'WRRF and CalGames merchandise. Proceeds support our programs.'],
};

function title(t) { return `${t} | Western Region Robotics Forum`; }

/* Render a mostly-static page. */
function renderStatic(route, view) {
  return (req, res) => {
    const [t, desc] = META[route] || ['Western Region Robotics Forum', undefined];
    res.render(`pages/${view}`, { pageTitle: title(t), metaDesc: desc });
  };
}

/* ------------------------------------------------------------------ pages -- */
router.get('/', (req, res) => {
  const upcomingEvents = all(
    "SELECT * FROM events WHERE status = 'upcoming' ORDER BY (starts_on IS NULL), starts_on ASC, sort ASC LIMIT 2"
  );
  const [t, desc] = META['/'];
  res.render('pages/home', { pageTitle: title(t), metaDesc: desc, upcomingEvents });
});

router.get('/calendar', (req, res) => {
  const upcomingEvents = all(
    "SELECT * FROM events WHERE status = 'upcoming' ORDER BY (starts_on IS NULL), starts_on ASC, sort ASC"
  );
  const pastEvents = all(
    "SELECT * FROM events WHERE status = 'past' ORDER BY starts_on DESC, sort ASC"
  );
  res.render('pages/calendar', {
    pageTitle: title('Calendar'),
    metaDesc: 'Upcoming and recent WRRF events, including CalGames and the WRRF Conference.',
    upcomingEvents, pastEvents,
  });
});

router.get('/board', (req, res) => {
  const people = all("SELECT * FROM people WHERE kind = 'board' AND active = 1 ORDER BY sort ASC, id ASC");
  res.render('pages/board', {
    pageTitle: title('Board of Directors'),
    metaDesc: 'Meet the volunteer Board of Directors of the Western Region Robotics Forum.',
    people,
  });
});

router.get('/interns', (req, res) => {
  const people = all("SELECT * FROM people WHERE kind = 'intern' AND active = 1 ORDER BY sort ASC, id ASC");
  res.render('pages/interns', {
    pageTitle: title('Interns'),
    metaDesc: 'Meet the interns who help WRRF run its events and programs.',
    people,
  });
});

router.get('/calgames', renderStatic('/calgames', 'calgames'));
router.get('/calgames-2025', renderStatic('/calgames-2025', 'calgames-2025'));
router.get('/calgames-archive', renderStatic('/calgames-archive', 'calgames-archive'));
router.get('/conference', renderStatic('/conference', 'conference'));
router.get('/conference-2025', renderStatic('/conference-2025', 'conference-2025'));
router.get('/conference-archive', renderStatic('/conference-archive', 'conference-archive'));
router.get('/about', renderStatic('/about', 'about'));
router.get('/resources', renderStatic('/resources', 'resources'));
router.get('/volunteer', (req, res) =>
  res.render('pages/volunteer', { pageTitle: title('Volunteer'), metaDesc: META['/volunteer'][1] }));
router.get('/store', renderStatic('/store', 'store'));

router.get('/contact', (req, res) =>
  res.render('pages/contact', {
    pageTitle: title('Contact'),
    metaDesc: 'Get in touch with the Western Region Robotics Forum.',
    form: {}, formError: null,
  }));

/* ------------------------------------------------------- public documents -- */
router.get('/documents', (req, res) => {
  const categories = all('SELECT * FROM doc_categories ORDER BY sort ASC, name ASC');
  const staff = !!req.currentUser;
  const docSql = staff
    ? 'SELECT * FROM documents ORDER BY uploaded_at DESC'
    : "SELECT * FROM documents WHERE visibility = 'public' ORDER BY uploaded_at DESC";
  const docs = all(docSql);
  const byCat = {};
  for (const d of docs) {
    const key = d.category_id || 0;
    (byCat[key] = byCat[key] || []).push(d);
  }
  res.render('pages/documents', {
    pageTitle: title('Documents'),
    metaDesc: 'Public documents and resources from the Western Region Robotics Forum.',
    categories, byCat, staff,
  });
});

/* Download / view a stored file, respecting visibility. */
router.get('/files/:id', (req, res) => {
  const doc = get('SELECT * FROM documents WHERE id = ?', [req.params.id]);
  if (!doc) return res.status(404).render('pages/simple', { pageTitle: title('Not found'), heading: 'File not found', message: 'That document is no longer available.' });
  if (doc.visibility === 'staff' && !req.currentUser) {
    req.session.returnTo = '/documents';
    req.flash('error', 'That document is for WRRF staff. Please sign in.');
    return res.redirect('/staff/login');
  }
  const filePath = path.join(paths.UPLOAD_DIR, doc.stored_name);
  if (!fs.existsSync(filePath)) {
    return res.status(404).render('pages/simple', { pageTitle: title('Not found'), heading: 'File missing', message: 'The stored file could not be found on disk.' });
  }
  res.download(filePath, doc.original_name);
});

/* ------------------------------------------------------------------ search - */
router.get('/search', (req, res) => {
  const q = (req.query.q || '').trim();
  const results = q ? search(q, { includeStaffDocs: !!req.currentUser }) : [];
  res.render('pages/search', {
    pageTitle: title(q ? `Search: ${q}` : 'Search'),
    metaDesc: 'Search the WRRF website.',
    searchQuery: q, results,
  });
});

/* ------------------------------------------------------- contact submission */
const contactLimiter = rateLimit({
  windowMs: 10 * 60 * 1000,
  max: 8,
  standardHeaders: true,
  legacyHeaders: false,
  message: 'Too many messages sent. Please wait a few minutes and try again.',
});

router.post('/contact', contactLimiter, verifyCsrf, async (req, res) => {
  const b = req.body || {};
  const back = req.get('Referer') && req.get('Referer').includes('/volunteer') ? '/volunteer' : '/contact';

  // Honeypot — silently accept, store nothing.
  if (b.website && b.website.trim() !== '') {
    req.flash('success', 'Thanks — your message has been sent.');
    return res.redirect(back);
  }

  const form = {
    name: (b.name || '').trim(),
    email: (b.email || '').trim(),
    team: (b.team || '').trim(),
    topic: (b.topic || '').trim(),
    subject: (b.subject || '').trim() || 'Website message',
    message: (b.message || '').trim(),
  };
  const emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(form.email);
  if (!form.name || !form.email || !form.message || !emailOk) {
    req.flash('error', 'Please provide your name, a valid email, and a message.');
    if (back === '/contact') {
      return res.status(400).render('pages/contact', {
        pageTitle: title('Contact'), metaDesc: 'Contact WRRF.',
        form, formError: 'Please provide your name, a valid email, and a message.',
      });
    }
    return res.redirect(back);
  }

  run(
    `INSERT INTO contact_messages (name, email, team, topic, subject, message, ip, user_agent, created_at)
     VALUES (?,?,?,?,?,?,?,?,?)`,
    [form.name, form.email, form.team, form.topic, form.subject, form.message,
     req.ip, (req.get('User-Agent') || '').slice(0, 300), new Date().toISOString()]
  );

  const to = getBlocks().contact_email || 'wrrf.info@wrrf.org';
  try { await sendContactNotification(form, to); } catch (_) { /* stored regardless */ }

  req.flash('success', 'Thank you — your message has been sent. We’ll be in touch soon.');
  res.redirect(back);
});

module.exports = router;
