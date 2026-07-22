'use strict';

require('dotenv').config();

const path = require('path');
const express = require('express');
const helmet = require('helmet');
const session = require('express-session');
const expressLayouts = require('express-ejs-layouts');

const createStore = require('./src/session-store');
const { attachLocals, requireAuth } = require('./src/middleware');

const app = express();
const PORT = Number(process.env.PORT || 3000);
const PROD = process.env.NODE_ENV === 'production';

app.set('trust proxy', 1);

/* views */
app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'views'));
app.use(expressLayouts);
app.set('layout', 'layout');

/* security headers + CSP tuned for our assets and Google Fonts */
app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      styleSrc: ["'self'", "'unsafe-inline'", 'https://fonts.googleapis.com'],
      fontSrc: ["'self'", 'https://fonts.gstatic.com'],
      imgSrc: ["'self'", 'data:'],
      scriptSrc: ["'self'"],
      formAction: ["'self'"],
      objectSrc: ["'none'"],
      frameAncestors: ["'self'"],
    },
  },
  crossOriginEmbedderPolicy: false,
}));

/* static assets */
app.use('/assets', express.static(path.join(__dirname, 'public', 'assets'), { maxAge: PROD ? '7d' : 0 }));

/* body + sessions */
app.use(express.urlencoded({ extended: false }));
app.use(session({
  name: 'wrrf.sid',
  secret: process.env.SESSION_SECRET || 'change-me-in-production-please',
  store: createStore(),
  resave: false,
  saveUninitialized: false,
  rolling: true,
  cookie: {
    httpOnly: true,
    sameSite: 'lax',
    secure: PROD,
    maxAge: 1000 * 60 * 60 * 24 * 14,
  },
}));

if (!process.env.SESSION_SECRET) {
  console.warn('[warn] SESSION_SECRET is not set — using an insecure default. Set it in .env for production.');
}

/* shared locals for every view */
app.use(attachLocals);

/* routes */
app.use('/', require('./src/routes/public'));
app.use('/staff', require('./src/routes/auth'));
app.use('/staff', requireAuth, require('./src/routes/admin'));

/* 404 */
app.use((req, res) => {
  res.status(404).render('pages/simple', {
    pageTitle: 'Page not found | WRRF',
    heading: 'Page not found',
    message: 'We couldn’t find that page. Try the navigation above, or head back to the home page.',
  });
});

/* error handler */
app.use((err, req, res, next) => {
  console.error(err);
  if (err && err.code === 'LIMIT_FILE_SIZE') {
    if (req.session) req.session.flash = [{ type: 'error', message: 'That file is too large.' }];
    return res.redirect('back');
  }
  res.status(500).render('pages/simple', {
    pageTitle: 'Something went wrong | WRRF',
    heading: 'Something went wrong',
    message: 'An unexpected error occurred. Please try again.',
  });
});

app.listen(PORT, () => {
  console.log(`WRRF site running at http://localhost:${PORT}`);
});

module.exports = app;
