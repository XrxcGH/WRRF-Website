'use strict';

const crypto = require('crypto');
const { get } = require('./db');
const { getBlocks, initials, eventDateParts, fileSize } = require('./helpers');

/* Simple flash messages stored on the session. */
function flash(req, type, message) {
  if (!req.session) return;
  req.session.flash = req.session.flash || [];
  req.session.flash.push({ type, message });
}

/* Inject everything templates rely on. */
function attachLocals(req, res, next) {
  // Refresh the logged-in user from DB each request (so deactivation takes effect).
  let user = null;
  if (req.session && req.session.userId) {
    user = get('SELECT id, email, name, role, active, must_change_password FROM users WHERE id = ?', [req.session.userId]);
    if (!user || !user.active) {
      req.session.destroy(() => {});
      user = null;
    }
  }

  // CSRF token (per session).
  if (req.session && !req.session.csrf) {
    req.session.csrf = crypto.randomBytes(24).toString('hex');
  }

  res.locals.user = user;
  res.locals.blocks = getBlocks();
  res.locals.currentYear = new Date().getFullYear();
  res.locals.path = req.path;
  res.locals.csrfToken = req.session ? req.session.csrf : '';
  res.locals.flash = req.session ? (req.session.flash || []) : [];
  if (req.session) req.session.flash = [];

  // template helpers
  res.locals.initials = initials;
  res.locals.eventDateParts = eventDateParts;
  res.locals.fileSize = fileSize;

  // defaults so pages can be rendered without passing everything
  res.locals.pageTitle = 'Western Region Robotics Forum';
  res.locals.metaDesc = undefined;
  res.locals.searchQuery = undefined;

  req.flash = (type, message) => flash(req, type, message);
  req.currentUser = user;
  next();
}

/* CSRF verification for state-changing requests. */
function verifyCsrf(req, res, next) {
  if (['GET', 'HEAD', 'OPTIONS'].includes(req.method)) return next();
  const token = (req.body && req.body._csrf) || req.headers['x-csrf-token'];
  if (!req.session || !req.session.csrf || token !== req.session.csrf) {
    return res.status(403).send('Invalid or missing form security token. Please go back and try again.');
  }
  next();
}

function requireAuth(req, res, next) {
  if (req.currentUser) return next();
  req.session.returnTo = req.originalUrl;
  req.flash('error', 'Please sign in to continue.');
  return res.redirect('/staff/login');
}

function requireAdmin(req, res, next) {
  if (req.currentUser && req.currentUser.role === 'admin') return next();
  return res.status(403).render('pages/simple', {
    pageTitle: 'Not allowed',
    heading: 'Administrators only',
    message: 'That area is limited to WRRF administrators.',
  });
}

module.exports = { attachLocals, verifyCsrf, requireAuth, requireAdmin, flash };
