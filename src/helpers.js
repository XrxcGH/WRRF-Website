'use strict';

const { all } = require('./db');
const sanitizeHtml = require('sanitize-html');
const { marked } = require('marked');

/* -------------------------------------------------- content-block cache ---- */
let _cache = null;

function getBlocks() {
  if (_cache) return _cache;
  const rows = all('SELECT key, value, type FROM content_blocks');
  const map = {};
  for (const r of rows) {
    map[r.key] = r.type === 'markdown' ? renderMarkdown(r.value) : r.value;
  }
  _cache = map;
  return map;
}

function invalidateBlocks() {
  _cache = null;
}

/* ------------------------------------------------------------- sanitizing -- */
const SANITIZE_OPTS = {
  allowedTags: sanitizeHtml.defaults.allowedTags.concat(['img', 'h1', 'h2', 'h3', 'span', 'em', 'strong', 'br']),
  allowedAttributes: {
    a: ['href', 'name', 'target', 'rel', 'title'],
    img: ['src', 'alt', 'title', 'width', 'height'],
    span: ['class'],
    div: ['class'],
    p: ['class'],
  },
  allowedSchemes: ['http', 'https', 'mailto', 'tel'],
};

function cleanHtml(html) {
  return sanitizeHtml(html || '', SANITIZE_OPTS);
}

function renderMarkdown(md) {
  return cleanHtml(marked.parse(md || ''));
}

/* --------------------------------------------------------------- utility --- */
function initials(name) {
  if (!name) return '?';
  const parts = name.replace(/,.*$/, '').replace(/Ph\.?D\.?/gi, '').trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function eventDateParts(ev) {
  if (!ev.starts_on) {
    // fall back to a year pulled from date_label, if any
    const yr = (ev.date_label || '').match(/\b(20\d{2})\b/);
    return { month: 'TBA', day: '&mdash;', year: yr ? yr[1] : '' };
  }
  const s = new Date(ev.starts_on + 'T00:00:00');
  const month = MONTHS[s.getMonth()];
  const year = String(s.getFullYear());
  let day = String(s.getDate());
  if (ev.ends_on && ev.ends_on !== ev.starts_on) {
    const e = new Date(ev.ends_on + 'T00:00:00');
    day = e.getMonth() === s.getMonth()
      ? `${s.getDate()}&ndash;${e.getDate()}`
      : `${s.getDate()} ${MONTHS[s.getMonth()]}&ndash;${e.getDate()} ${MONTHS[e.getMonth()]}`;
  }
  return { month, day, year };
}

function fileSize(bytes) {
  if (bytes == null) return '';
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

module.exports = {
  getBlocks,
  invalidateBlocks,
  cleanHtml,
  renderMarkdown,
  initials,
  eventDateParts,
  fileSize,
};
