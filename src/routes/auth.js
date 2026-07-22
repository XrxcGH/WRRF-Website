'use strict';

const express = require('express');
const bcrypt = require('bcryptjs');
const rateLimit = require('express-rate-limit');
const { get, run, audit } = require('../db');
const { verifyCsrf, requireAuth } = require('../middleware');

const router = express.Router();

const loginLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  max: 20,
  standardHeaders: true,
  legacyHeaders: false,
  message: 'Too many sign-in attempts. Please wait a few minutes and try again.',
});

router.get('/login', (req, res) => {
  if (req.currentUser) return res.redirect('/staff');
  res.render('auth/login', { pageTitle: 'Staff Login | WRRF', metaDesc: 'WRRF staff sign in.', values: {} });
});

router.post('/login', loginLimiter, verifyCsrf, (req, res) => {
  const email = (req.body.email || '').trim().toLowerCase();
  const password = req.body.password || '';
  const user = get('SELECT * FROM users WHERE email = ?', [email]);

  const ok = user && user.active && bcrypt.compareSync(password, user.password_hash);
  if (!ok) {
    audit(user ? user.id : null, 'login_failed', email);
    req.flash('error', 'Incorrect email or password.');
    return res.status(401).render('auth/login', {
      pageTitle: 'Staff Login | WRRF', values: { email },
    });
  }

  run('UPDATE users SET last_login_at = ? WHERE id = ?', [new Date().toISOString(), user.id]);
  audit(user.id, 'login', null);

  req.session.regenerate((err) => {
    if (err) { req.flash('error', 'Could not start your session. Try again.'); return res.redirect('/staff/login'); }
    req.session.userId = user.id;
    const dest = user.must_change_password ? '/staff/account' : (req.session.returnTo || '/staff');
    delete req.session.returnTo;
    if (user.must_change_password) req.flash('info', 'Please choose a new password before continuing.');
    res.redirect(dest);
  });
});

router.post('/logout', verifyCsrf, (req, res) => {
  const id = req.session.userId;
  req.session.destroy(() => {
    res.redirect('/');
  });
  if (id) { try { audit(id, 'logout', null); } catch (_) {} }
});

/* Account: change own password. */
router.get('/account', requireAuth, (req, res) => {
  res.render('admin/account', { pageTitle: 'My Account | WRRF', section: 'account' });
});

router.post('/account/password', requireAuth, verifyCsrf, (req, res) => {
  const { current_password, new_password, confirm_password } = req.body;
  const user = get('SELECT * FROM users WHERE id = ?', [req.currentUser.id]);

  if (!bcrypt.compareSync(current_password || '', user.password_hash)) {
    req.flash('error', 'Your current password is incorrect.');
    return res.redirect('/staff/account');
  }
  if (!new_password || new_password.length < 8) {
    req.flash('error', 'New password must be at least 8 characters.');
    return res.redirect('/staff/account');
  }
  if (new_password !== confirm_password) {
    req.flash('error', 'New password and confirmation do not match.');
    return res.redirect('/staff/account');
  }
  run('UPDATE users SET password_hash = ?, must_change_password = 0 WHERE id = ?',
    [bcrypt.hashSync(new_password, 12), user.id]);
  audit(user.id, 'password_changed', null);
  req.flash('success', 'Your password has been updated.');
  res.redirect('/staff');
});

module.exports = router;
