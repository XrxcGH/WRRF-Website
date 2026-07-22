'use strict';

const express = require('express');
const path = require('path');
const fs = require('fs');
const crypto = require('crypto');
const bcrypt = require('bcryptjs');
const multer = require('multer');
const { all, get, run, audit, paths } = require('../db');
const { verifyCsrf, requireAdmin } = require('../middleware');
const { cleanHtml, invalidateBlocks } = require('../helpers');
const { invalidatePageIndex } = require('../search');

const router = express.Router();
const now = () => new Date().toISOString();

/* ---------------------------------------------------------------- uploads -- */
const PHOTO_DIR = path.join(__dirname, '..', '..', 'public', 'assets', 'img', 'people');
fs.mkdirSync(PHOTO_DIR, { recursive: true });

function randomName(original) {
  const ext = path.extname(original || '').toLowerCase().replace(/[^.a-z0-9]/g, '');
  return crypto.randomBytes(16).toString('hex') + ext;
}

const uploadDoc = multer({
  storage: multer.diskStorage({
    destination: (req, file, cb) => cb(null, paths.UPLOAD_DIR),
    filename: (req, file, cb) => cb(null, randomName(file.originalname)),
  }),
  limits: { fileSize: 30 * 1024 * 1024 },
});

const uploadPhoto = multer({
  storage: multer.diskStorage({
    destination: (req, file, cb) => cb(null, PHOTO_DIR),
    filename: (req, file, cb) => cb(null, randomName(file.originalname)),
  }),
  limits: { fileSize: 6 * 1024 * 1024 },
  fileFilter: (req, file, cb) => cb(null, /^image\//.test(file.mimetype)),
});

/* --------------------------------------------------------------- dashboard - */
router.get('/', (req, res) => {
  const stats = {
    events: get('SELECT COUNT(*) c FROM events').c,
    people: get('SELECT COUNT(*) c FROM people').c,
    documents: get('SELECT COUNT(*) c FROM documents').c,
    unread: get('SELECT COUNT(*) c FROM contact_messages WHERE is_read = 0 AND is_archived = 0').c,
    users: get('SELECT COUNT(*) c FROM users').c,
  };
  const recent = all('SELECT * FROM contact_messages WHERE is_archived = 0 ORDER BY created_at DESC LIMIT 5');
  res.render('admin/dashboard', { pageTitle: 'Staff Dashboard | WRRF', section: 'dashboard', stats, recent });
});

/* ----------------------------------------------------------- content (CMS) - */
router.get('/content', (req, res) => {
  const blocks = all('SELECT * FROM content_blocks ORDER BY page ASC, sort ASC, label ASC');
  const groups = {};
  for (const b of blocks) (groups[b.page] = groups[b.page] || []).push(b);
  res.render('admin/content', { pageTitle: 'Website Content | WRRF', section: 'content', groups });
});

router.post('/content/:key', verifyCsrf, (req, res) => {
  const block = get('SELECT * FROM content_blocks WHERE key = ?', [req.params.key]);
  if (!block) return res.status(404).send('Unknown content block.');
  let value = req.body.value || '';
  if (block.type === 'html') value = cleanHtml(value);
  run('UPDATE content_blocks SET value = ?, updated_at = ?, updated_by = ? WHERE key = ?',
    [value, now(), req.currentUser.id, block.key]);
  invalidateBlocks();
  audit(req.currentUser.id, 'content_updated', block.key);
  req.flash('success', `Saved “${block.label}”.`);
  res.redirect('/staff/content#' + block.key);
});

/* -------------------------------------------------------------------- events */
router.get('/events', (req, res) => {
  const events = all('SELECT * FROM events ORDER BY status ASC, (starts_on IS NULL), starts_on DESC, sort ASC');
  res.render('admin/events', { pageTitle: 'Events | WRRF', section: 'events', events });
});

router.get('/events/new', (req, res) => {
  res.render('admin/event-form', { pageTitle: 'New Event | WRRF', section: 'events', event: {}, isNew: true });
});

router.get('/events/:id', (req, res) => {
  const event = get('SELECT * FROM events WHERE id = ?', [req.params.id]);
  if (!event) return res.redirect('/staff/events');
  res.render('admin/event-form', { pageTitle: 'Edit Event | WRRF', section: 'events', event, isNew: false });
});

function eventParams(b) {
  return [
    (b.title || '').trim(),
    b.starts_on || null,
    b.ends_on || null,
    (b.date_label || '').trim(),
    (b.location || '').trim(),
    (b.description || '').trim(),
    (b.url || '').trim(),
    b.status === 'past' ? 'past' : 'upcoming',
    b.featured ? 1 : 0,
    Number(b.sort) || 0,
  ];
}

router.post('/events', verifyCsrf, (req, res) => {
  const p = eventParams(req.body);
  if (!p[0]) { req.flash('error', 'Title is required.'); return res.redirect('/staff/events/new'); }
  run(`INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, featured, sort)
       VALUES (?,?,?,?,?,?,?,?,?,?)`, p);
  audit(req.currentUser.id, 'event_created', p[0]);
  req.flash('success', 'Event created.');
  res.redirect('/staff/events');
});

router.post('/events/:id', verifyCsrf, (req, res) => {
  const event = get('SELECT * FROM events WHERE id = ?', [req.params.id]);
  if (!event) return res.redirect('/staff/events');
  const p = eventParams(req.body);
  run(`UPDATE events SET title=?, starts_on=?, ends_on=?, date_label=?, location=?, description=?, url=?, status=?, featured=?, sort=? WHERE id=?`,
    [...p, event.id]);
  audit(req.currentUser.id, 'event_updated', event.title);
  req.flash('success', 'Event saved.');
  res.redirect('/staff/events');
});

router.post('/events/:id/delete', verifyCsrf, (req, res) => {
  run('DELETE FROM events WHERE id = ?', [req.params.id]);
  audit(req.currentUser.id, 'event_deleted', req.params.id);
  req.flash('success', 'Event deleted.');
  res.redirect('/staff/events');
});

/* -------------------------------------------------------------------- people */
router.get('/people', (req, res) => {
  const board = all("SELECT * FROM people WHERE kind='board' ORDER BY sort ASC, id ASC");
  const interns = all("SELECT * FROM people WHERE kind='intern' ORDER BY sort ASC, id ASC");
  res.render('admin/people', { pageTitle: 'People | WRRF', section: 'people', board, interns });
});

router.get('/people/new', (req, res) => {
  res.render('admin/person-form', {
    pageTitle: 'Add Person | WRRF', section: 'people',
    person: { kind: req.query.kind === 'intern' ? 'intern' : 'board' }, isNew: true,
  });
});

router.get('/people/:id', (req, res) => {
  const person = get('SELECT * FROM people WHERE id = ?', [req.params.id]);
  if (!person) return res.redirect('/staff/people');
  res.render('admin/person-form', { pageTitle: 'Edit Person | WRRF', section: 'people', person, isNew: false });
});

router.post('/people', uploadPhoto.single('photo_file'), verifyCsrf, (req, res) => {
  const b = req.body;
  if (!(b.name || '').trim()) { req.flash('error', 'Name is required.'); return res.redirect('/staff/people/new'); }
  const photo = req.file ? `/assets/img/people/${req.file.filename}` : ((b.photo || '').trim() || null);
  run(`INSERT INTO people (kind, name, role, bio, email, photo, is_lead, sort, active)
       VALUES (?,?,?,?,?,?,?,?,1)`,
    [b.kind === 'intern' ? 'intern' : 'board', b.name.trim(), (b.role || '').trim(), (b.bio || '').trim(),
     (b.email || '').trim(), photo, b.is_lead ? 1 : 0, Number(b.sort) || 0]);
  audit(req.currentUser.id, 'person_created', b.name);
  req.flash('success', 'Person added.');
  res.redirect('/staff/people');
});

router.post('/people/:id', uploadPhoto.single('photo_file'), verifyCsrf, (req, res) => {
  const person = get('SELECT * FROM people WHERE id = ?', [req.params.id]);
  if (!person) return res.redirect('/staff/people');
  const b = req.body;
  const photo = req.file ? `/assets/img/people/${req.file.filename}` : ((b.photo || '').trim() || null);
  run(`UPDATE people SET kind=?, name=?, role=?, bio=?, email=?, photo=?, is_lead=?, sort=?, active=? WHERE id=?`,
    [b.kind === 'intern' ? 'intern' : 'board', (b.name || '').trim(), (b.role || '').trim(), (b.bio || '').trim(),
     (b.email || '').trim(), photo, b.is_lead ? 1 : 0, Number(b.sort) || 0, b.active ? 1 : 0, person.id]);
  audit(req.currentUser.id, 'person_updated', b.name);
  req.flash('success', 'Person saved.');
  res.redirect('/staff/people');
});

router.post('/people/:id/delete', verifyCsrf, (req, res) => {
  run('DELETE FROM people WHERE id = ?', [req.params.id]);
  audit(req.currentUser.id, 'person_deleted', req.params.id);
  req.flash('success', 'Person removed.');
  res.redirect('/staff/people');
});

/* ----------------------------------------------------------------- documents */
router.get('/documents', (req, res) => {
  const categories = all('SELECT * FROM doc_categories ORDER BY sort ASC, name ASC');
  const documents = all(`SELECT d.*, c.name AS category_name FROM documents d
                         LEFT JOIN doc_categories c ON c.id = d.category_id
                         ORDER BY d.uploaded_at DESC`);
  res.render('admin/documents', { pageTitle: 'Documents | WRRF', section: 'documents', categories, documents });
});

router.post('/documents', uploadDoc.single('file'), verifyCsrf, (req, res) => {
  if (!req.file) { req.flash('error', 'Please choose a file to upload.'); return res.redirect('/staff/documents'); }
  const b = req.body;
  run(`INSERT INTO documents (category_id, title, description, stored_name, original_name, mime, size, visibility, uploaded_by, uploaded_at)
       VALUES (?,?,?,?,?,?,?,?,?,?)`,
    [Number(b.category_id) || null, (b.title || req.file.originalname).trim(), (b.description || '').trim(),
     req.file.filename, req.file.originalname, req.file.mimetype, req.file.size,
     b.visibility === 'public' ? 'public' : 'staff', req.currentUser.id, now()]);
  audit(req.currentUser.id, 'document_uploaded', req.file.originalname);
  req.flash('success', `Uploaded “${req.file.originalname}”.`);
  res.redirect('/staff/documents');
});

router.post('/documents/:id', uploadDoc.single('file'), verifyCsrf, (req, res) => {
  const doc = get('SELECT * FROM documents WHERE id = ?', [req.params.id]);
  if (!doc) return res.redirect('/staff/documents');
  const b = req.body;
  let stored = doc.stored_name, original = doc.original_name, mime = doc.mime, size = doc.size;
  if (req.file) {
    // replace file; delete old
    try { fs.unlinkSync(path.join(paths.UPLOAD_DIR, doc.stored_name)); } catch (_) {}
    stored = req.file.filename; original = req.file.originalname; mime = req.file.mimetype; size = req.file.size;
  }
  run(`UPDATE documents SET category_id=?, title=?, description=?, visibility=?, stored_name=?, original_name=?, mime=?, size=?, updated_at=? WHERE id=?`,
    [Number(b.category_id) || null, (b.title || original).trim(), (b.description || '').trim(),
     b.visibility === 'public' ? 'public' : 'staff', stored, original, mime, size, now(), doc.id]);
  audit(req.currentUser.id, 'document_updated', original);
  req.flash('success', 'Document updated.');
  res.redirect('/staff/documents');
});

router.post('/documents/:id/delete', verifyCsrf, (req, res) => {
  const doc = get('SELECT * FROM documents WHERE id = ?', [req.params.id]);
  if (doc) {
    try { fs.unlinkSync(path.join(paths.UPLOAD_DIR, doc.stored_name)); } catch (_) {}
    run('DELETE FROM documents WHERE id = ?', [doc.id]);
    audit(req.currentUser.id, 'document_deleted', doc.original_name);
  }
  req.flash('success', 'Document deleted.');
  res.redirect('/staff/documents');
});

router.post('/documents/categories', verifyCsrf, (req, res) => {
  const name = (req.body.name || '').trim();
  if (name) {
    const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
    try {
      run('INSERT INTO doc_categories (name, slug, description, sort) VALUES (?,?,?,?)',
        [name, slug, (req.body.description || '').trim(), 99]);
      req.flash('success', 'Folder added.');
    } catch (e) { req.flash('error', 'A folder with that name already exists.'); }
  }
  res.redirect('/staff/documents');
});

/* ------------------------------------------------------------------ messages */
router.get('/messages', (req, res) => {
  const showArchived = req.query.archived === '1';
  const messages = all(
    showArchived
      ? 'SELECT * FROM contact_messages ORDER BY created_at DESC'
      : 'SELECT * FROM contact_messages WHERE is_archived = 0 ORDER BY created_at DESC'
  );
  res.render('admin/messages', { pageTitle: 'Messages | WRRF', section: 'messages', messages, showArchived });
});

router.post('/messages/:id/read', verifyCsrf, (req, res) => {
  run('UPDATE contact_messages SET is_read = 1 WHERE id = ?', [req.params.id]);
  res.redirect('/staff/messages');
});
router.post('/messages/:id/archive', verifyCsrf, (req, res) => {
  run('UPDATE contact_messages SET is_archived = 1, is_read = 1 WHERE id = ?', [req.params.id]);
  req.flash('success', 'Message archived.');
  res.redirect('/staff/messages');
});
router.post('/messages/:id/delete', verifyCsrf, (req, res) => {
  run('DELETE FROM contact_messages WHERE id = ?', [req.params.id]);
  req.flash('success', 'Message deleted.');
  res.redirect('/staff/messages');
});

/* --------------------------------------------------------------- users (admin) */
router.get('/users', requireAdmin, (req, res) => {
  const users = all('SELECT id, email, name, role, active, last_login_at, created_at FROM users ORDER BY created_at ASC');
  res.render('admin/users', { pageTitle: 'Staff Accounts | WRRF', section: 'users', users });
});

router.post('/users', requireAdmin, verifyCsrf, (req, res) => {
  const email = (req.body.email || '').trim().toLowerCase();
  const name = (req.body.name || '').trim();
  const role = req.body.role === 'admin' ? 'admin' : 'editor';
  if (!email || !name) { req.flash('error', 'Name and email are required.'); return res.redirect('/staff/users'); }
  if (get('SELECT id FROM users WHERE email = ?', [email])) {
    req.flash('error', 'A user with that email already exists.'); return res.redirect('/staff/users');
  }
  const tempPw = crypto.randomBytes(6).toString('base64url');
  run(`INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at)
       VALUES (?,?,?,?,1,1,?)`, [email, name, bcrypt.hashSync(tempPw, 12), role, now()]);
  audit(req.currentUser.id, 'user_created', email);
  req.flash('success', `Created ${name}. Temporary password: ${tempPw} — share it securely; they’ll be asked to change it at first login.`);
  res.redirect('/staff/users');
});

router.post('/users/:id', requireAdmin, verifyCsrf, (req, res) => {
  const u = get('SELECT * FROM users WHERE id = ?', [req.params.id]);
  if (!u) return res.redirect('/staff/users');
  const role = req.body.role === 'admin' ? 'admin' : 'editor';
  let active = req.body.active ? 1 : 0;
  // Never let the last active admin be demoted/deactivated.
  if (u.role === 'admin' && (role !== 'admin' || !active)) {
    const admins = get("SELECT COUNT(*) c FROM users WHERE role='admin' AND active=1").c;
    if (admins <= 1) { req.flash('error', 'You cannot remove the last active administrator.'); return res.redirect('/staff/users'); }
  }
  run('UPDATE users SET name=?, role=?, active=? WHERE id=?',
    [(req.body.name || u.name).trim(), role, active, u.id]);
  audit(req.currentUser.id, 'user_updated', u.email);
  req.flash('success', 'Account updated.');
  res.redirect('/staff/users');
});

router.post('/users/:id/reset', requireAdmin, verifyCsrf, (req, res) => {
  const u = get('SELECT * FROM users WHERE id = ?', [req.params.id]);
  if (!u) return res.redirect('/staff/users');
  const tempPw = crypto.randomBytes(6).toString('base64url');
  run('UPDATE users SET password_hash = ?, must_change_password = 1 WHERE id = ?', [bcrypt.hashSync(tempPw, 12), u.id]);
  audit(req.currentUser.id, 'user_password_reset', u.email);
  req.flash('success', `New temporary password for ${u.name}: ${tempPw}`);
  res.redirect('/staff/users');
});

module.exports = router;
