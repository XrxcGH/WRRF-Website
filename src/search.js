'use strict';

const fs = require('fs');
const path = require('path');
const { all } = require('./db');

const PAGES_DIR = path.join(__dirname, '..', 'views', 'pages');

/* Public pages we want searchable, with friendly titles + routes. */
const PAGE_META = {
  home: { url: '/', title: 'Home' },
  calendar: { url: '/calendar', title: 'Event Calendar' },
  calgames: { url: '/calgames', title: 'CalGames 2026' },
  'calgames-2025': { url: '/calgames-2025', title: 'CalGames 2025' },
  'calgames-archive': { url: '/calgames-archive', title: 'CalGames Archive' },
  conference: { url: '/conference', title: 'WRRF Conference 2026' },
  'conference-2025': { url: '/conference-2025', title: 'Conference 2025' },
  'conference-archive': { url: '/conference-archive', title: 'Past Conferences' },
  about: { url: '/about', title: 'About WRRF' },
  board: { url: '/board', title: 'Board of Directors' },
  interns: { url: '/interns', title: 'Interns' },
  resources: { url: '/resources', title: 'Team Resources' },
  volunteer: { url: '/volunteer', title: 'Volunteer' },
  store: { url: '/store', title: 'Merch Store' },
  contact: { url: '/contact', title: 'Contact' },
};

function stripToText(src) {
  return src
    .replace(/<%[^%]*%>/g, ' ')     // EJS tags
    .replace(/<[^>]+>/g, ' ')       // HTML tags
    .replace(/&[a-z]+;/gi, ' ')     // entities
    .replace(/\s+/g, ' ')
    .trim();
}

let _pageIndex = null;
function pageIndex() {
  if (_pageIndex) return _pageIndex;
  _pageIndex = [];
  for (const [name, meta] of Object.entries(PAGE_META)) {
    const file = path.join(PAGES_DIR, `${name}.ejs`);
    if (!fs.existsSync(file)) continue;
    const text = stripToText(fs.readFileSync(file, 'utf8'));
    _pageIndex.push({ url: meta.url, title: meta.title, text });
  }
  return _pageIndex;
}

function snippet(text, q) {
  const i = text.toLowerCase().indexOf(q.toLowerCase());
  if (i === -1) return text.slice(0, 160) + (text.length > 160 ? '…' : '');
  const start = Math.max(0, i - 70);
  const end = Math.min(text.length, i + q.length + 90);
  return (start > 0 ? '…' : '') + text.slice(start, end).trim() + (end < text.length ? '…' : '');
}

/*
 * search(query, { includeStaffDocs })
 * Returns an array of { type, title, url, snippet }.
 */
function search(query, opts = {}) {
  const q = (query || '').trim();
  if (q.length < 2) return [];
  const ql = q.toLowerCase();
  const results = [];

  // Pages
  for (const page of pageIndex()) {
    const inTitle = page.title.toLowerCase().includes(ql);
    const idx = page.text.toLowerCase().indexOf(ql);
    if (inTitle || idx !== -1) {
      results.push({
        type: 'Page',
        title: page.title,
        url: page.url,
        snippet: snippet(page.text, q),
        score: (inTitle ? 100 : 0) + (idx !== -1 ? 10 : 0),
      });
    }
  }

  // Events
  for (const ev of all('SELECT * FROM events')) {
    const hay = [ev.title, ev.description, ev.location, ev.date_label].filter(Boolean).join(' ');
    if (hay.toLowerCase().includes(ql)) {
      results.push({
        type: 'Event',
        title: ev.title,
        url: ev.url || '/calendar',
        snippet: [ev.date_label, ev.location, ev.description].filter(Boolean).join(' · '),
        score: 60,
      });
    }
  }

  // People
  for (const p of all("SELECT * FROM people WHERE active = 1")) {
    const hay = [p.name, p.role, p.bio].filter(Boolean).join(' ');
    if (hay.toLowerCase().includes(ql)) {
      results.push({
        type: p.kind === 'board' ? 'Board member' : 'Intern',
        title: p.name,
        url: p.kind === 'board' ? '/board' : '/interns',
        snippet: [p.role, p.bio].filter(Boolean).join(' — '),
        score: 50,
      });
    }
  }

  // Documents (respect visibility)
  const docSql = opts.includeStaffDocs
    ? 'SELECT * FROM documents'
    : "SELECT * FROM documents WHERE visibility = 'public'";
  for (const d of all(docSql)) {
    const hay = [d.title, d.description, d.original_name].filter(Boolean).join(' ');
    if (hay.toLowerCase().includes(ql)) {
      results.push({
        type: 'Document',
        title: d.title,
        url: `/files/${d.id}`,
        snippet: [d.description, d.original_name].filter(Boolean).join(' · '),
        score: 40,
      });
    }
  }

  results.sort((a, b) => b.score - a.score);
  return results;
}

module.exports = { search, invalidatePageIndex: () => { _pageIndex = null; } };
