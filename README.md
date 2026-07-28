# WRRF Website — dynamic app

A full Node.js web application for the Western Region Robotics Forum: the public
site plus working **contact forms**, a **site-wide search**, and a password-protected
**staff area** for editing website content, managing events and people, and running a
**document library** (upload / download / replace / delete, public or staff-only).

No build step and **no native dependencies** — it uses Node's built-in SQLite, so
there's nothing to compile.

## Requirements

- **Node.js 22.5 or newer** (the app uses Node's built-in `node:sqlite`). Check with
  `node --version`. Node 18/20 will not work.

## Quick start

```bash
npm install

# create your config from the template, then open .env and fill it in
#   Windows (CMD):          copy .env.example .env
#   macOS/Linux/PowerShell: cp .env.example .env

npm run seed        # creates the database + your admin account (reads .env)
npm start           # http://localhost:3000
```

Then open http://localhost:3000 and sign in with the **Staff Login** button in the
top-right, using the `ADMIN_EMAIL` / `ADMIN_PASSWORD` from your `.env`.

Other scripts: `npm run dev` (auto-restart on file changes), `npm run reset-db`
(wipe the database and re-seed from scratch — handy while setting up).

> `.env` is read by both `npm run seed` and `npm start`. If you change your admin
> email or password in `.env` after the first seed, run `npm run reset-db` to apply it.

## What's dynamic

| Feature | Where | Notes |
|---|---|---|
| Contact form | `/contact`, `/volunteer` | Stored in the DB **and** emailed (if SMTP configured). Honeypot + rate-limited + CSRF-protected. |
| Search | `/search` | Searches page text, events, people, and documents (staff-only files only show to staff). |
| Staff login | `/staff/login` (button top-right) | Email + bcrypt-hashed password, sessions in SQLite. New accounts are forced to change their password on first login. |
| Website content (CMS) | `/staff/content` | Edit headings, announcements, mission text, contact details — changes go live instantly. |
| Events | `/staff/events` | Create/edit/delete; drive the calendar and home-page cards. |
| People | `/staff/people` | Board + interns with photo upload; drive `/board` and `/interns`. |
| Document library | `/staff/documents` | Upload/replace/delete files into folders, mark **public** or **staff-only**. Public ones appear at `/documents`. |
| Messages | `/staff/messages` | Read/reply/archive/delete contact submissions. |
| Staff accounts | `/staff/users` | Admins add editors/admins, reset passwords, deactivate. |

Two roles: **editor** (everything except managing accounts) and **admin** (everything).

## Navigation

Top-bar order: **Home · CalGames▾ · Conference▾ · Calendar · Volunteer · Resources▾
· About▾ · Merch · Contact**. Documents live under the **Resources** dropdown; the
board and interns live under **About**. Search and the **Staff Login** button sit at
the far right. On narrower screens (below ~1300px) the nav collapses into a hamburger
menu so it never wraps.

## How it's built

```
server.js              Express app: security headers, sessions, routes, error handling
src/db.js              node:sqlite wrapper + schema (better-sqlite3-style API)
src/seed.js            Creates tables + seeds current content and the admin user (reads .env)
src/session-store.js   SQLite-backed express-session store
src/middleware.js      Auth guards, CSRF, per-request locals
src/helpers.js         Content-block cache, sanitizing, date/format helpers
src/search.js          Search index over pages + DB records
src/mailer.js          nodemailer (falls back to console log if no SMTP)
src/routes/            public.js · auth.js · admin.js
views/                 layout.ejs · pages/*.ejs · admin/*.ejs · partials/*.ejs
public/assets/         css / js / images  (served at /assets)
data/                  SQLite DB + uploaded files  (git-ignored; created at runtime)
```

Security: passwords hashed with bcrypt; sessions are httpOnly cookies; every form
is CSRF-protected; login and contact endpoints are rate-limited; staff-supplied HTML
is sanitized; helmet sets a content-security policy; staff-only documents are served
through an access-checked route (never a public static path). `npm audit` is clean;
`package.json` includes an `overrides` entry pinning `brace-expansion` to a patched
version (a transitive dependency of ejs) — leave it in place.

## Content

Public copy is drawn from the organization's live sites — [wrrf.org](https://wrrf.org),
[calgames.org](https://www.calgames.org), and the [WRRF Conference minisite](https://wrrf.org/conference).
CalGames is now run from calgames.org, so the CalGames page links out there for the
registration link, official rules, and schedule (published closer to the event), and to
[The Blue Alliance](https://www.thebluealliance.com/event/2026cacg) for teams and results.

Some copy lives in the database (events, the CalGames announcement, contact details, the
store URL) and is seeded by `src/seed.js`. Editing `seed.js` only affects a fresh seed — to
apply seed changes to an existing database, run `npm run reset-db` or edit the values live
under **Staff → Website Content / Events**. Static page text updates take effect on restart.

## Configuration (.env)

Copy `.env.example` to `.env` and fill it in. Key values:

- `SESSION_SECRET` — a long random string that signs session cookies. Generate one with
  `node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"`.
- `ADMIN_EMAIL` / `ADMIN_PASSWORD` — your first admin account, created by `npm run seed`.
  If you leave `ADMIN_PASSWORD` blank, a temporary password is printed and you'll be
  asked to change it at first login.
- `CONTACT_TO` and the `SMTP_*` values — where contact-form messages are emailed. Without
  SMTP, submissions are still saved and visible under Staff → Messages.

## Deploying

Runs anywhere Node 22.5+ is available — Render, Railway, Fly.io, or a plain VPS.

1. Set env vars (`NODE_ENV=production`, a strong `SESSION_SECRET`, admin + SMTP).
2. `npm install --omit=dev`, then `npm run seed` (first deploy only).
3. Start with `npm start` behind a process manager (pm2/systemd) or the platform runner.
4. Put it behind HTTPS (a reverse proxy or the platform's TLS). `trust proxy` is on so
   secure cookies and real client IPs work behind a proxy.
5. **Back up the `data/` folder** — it holds the database and every uploaded file.

Because the database is a single file and there's no compile step, you can also just
copy the folder (minus `node_modules`) to a server and run `npm install && npm start`.

### If you'd rather use better-sqlite3 in production
`src/db.js` deliberately exposes a better-sqlite3-style API. To switch, `npm i
better-sqlite3` and change the two `require`/`new` lines at the top of `src/db.js`;
nothing else needs to change.

## Troubleshooting

- **`Cannot find module './node.js'` or any missing-module error on `npm start`** — the
  `node_modules` folder is in a bad state. Delete it and reinstall:
  `rmdir /s /q node_modules && del package-lock.json && npm install` (Windows CMD), or
  `rm -rf node_modules package-lock.json && npm install` (macOS/Linux). This does not
  touch your database.
- **Seed used the wrong email / asked to change password** — that means `.env` wasn't
  read. Confirm `.env` exists in the project root with `ADMIN_EMAIL`/`ADMIN_PASSWORD`
  filled in, then run `npm run reset-db`.
- **`node --version` is below 22.5** — install a newer Node; the built-in SQLite isn't
  available on older versions.
- Don't commit `node_modules` or `data/` — both are git-ignored. `node_modules` is
  machine-specific and should be rebuilt with `npm install` on each machine.

## Still to finish before launch

Public copy is current as of the latest pass over the live sites. Remaining items are
mostly assets and details that aren't public yet:

- **Create individual staff accounts** under Staff → Staff Accounts rather than sharing one.
- **Set SMTP** in `.env` if you want contact messages emailed (they're saved either way).
- **Confirm the board roster** and add real intern details, or hide the interns you don't
  need (uncheck "show on public page").
- **Add real sponsor logos and event photos.** Sponsor logos and the home-page/CalGames
  photo galleries are still markup placeholders in the templates.
- **Publish CalGames 2026 registration, rules, and schedule** and the **2026 Conference
  dates** once announced — the pages currently link out to calgames.org / the mailing list
  for these, and the dates are editable under Events / Website Content.
