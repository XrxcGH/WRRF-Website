# WRRF Website

The website of the Western Region Robotics Forum (WRRF): one site for WRRF, CalGames, and the WRRF Conference, with
working contact and volunteer forms, site-wide search, and a password-protected staff area where staff edit every
piece of visitor-facing content, plus events, people, photos, sponsors, custom pages, and a document library
(public or staff-only).

Python (Flask, Jinja2, and the standard library's sqlite3). No Node, npm, build step, or CDN. The browser gets
server-rendered HTML, one small vanilla script (`public/assets/js/main.js`), and CSS; everything works with
JavaScript off.

All rights reserved, Western Region Robotics Forum. There is no open-source license,
and the WRRF, CalGames, and Conference logos, marks, and any photographs of students are never licensed for reuse.

Deploying or restoring the live site: see [DEPLOYMENT.md](DEPLOYMENT.md). Reporting a security problem: see
[SECURITY.md](SECURITY.md).

## Requirements

- **Python 3.12 or newer** (developed on 3.14). Check with `python --version`.
- `requirements.txt` pins the runtime packages (Flask, bcrypt, nh3, Markdown, Pillow, segno, waitress). segno
  is the newest addition: it draws the QR codes on the printable flyers as inline SVG, in pure Python.
  `requirements-dev.txt` adds pytest, plus fontTools and Brotli for the share-card command only.
  `requirements-optional.txt` (google-auth and requests) is needed only for the automated mailing-list sign-up;
  the site runs without it. See [Mailing Lists](DEPLOYMENT.md#mailing-lists) in DEPLOYMENT.md.
- About 1 GB of persistent disk for the data folder (database, uploaded documents, media, logs, backups).

## First Run (Your Own Computer)

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt       # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pip install -r requirements-dev.txt   # tests and development tools (optional)
copy .env.example .env                                         # macOS/Linux: cp .env.example .env
.venv/Scripts/python -m app seed                               # tables, content, starting data, first admin
.venv/Scripts/python -m app run                                # http://localhost:3000
```

Open http://localhost:3000. The staff area is at `/staff/login` (the **Staff Sign-In** link in the footer).

## Accounts

Staff accounts are rows in the database, never files in this repository: no staff email address or password
belongs in source code, tests, or documentation.

- **First admin:** set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` before `python -m app seed`, or create one
  any time with `python -m app add-user <email> <password> --role admin` (or `add-admin`, which also resets and
  reactivates an existing admin). In development a blank `ADMIN_PASSWORD` makes `seed` print a temporary
  password that must be changed at first sign-in.
- **Everyone else:** an admin creates and removes accounts in **Staff > Staff Accounts** (`/staff/users`):
  one account per person, never a shared login. Two roles: **editor** (editing content, events, people, photos,
  sponsors, documents, and messages) and **admin** (everything, including accounts, document folders, the activity
  log, safety messages, the contact and safety settings, and the Google connection check). Deactivating an account, resetting its password, or changing its role
  signs that person out everywhere at once.
- When a maintainer leaves: deactivate their account, and rotate the SMTP app password they may hold in a local
  `.env` (see DEPLOYMENT.md, Handover).

## Commands

Every command is `python -m app <command>` (use the virtual environment's Python).

| Command | What it does |
|---|---|
| `run [--port N] [--host H] [--debug]` | Serve the site with waitress (`--debug`: Flask's auto-reloader, development only). |
| `seed` | Create tables, content blocks, the first admin, and starting data. Safe to repeat. |
| `check` | Configuration and database checks, deployment warnings, and the age of the newest backup. Exit 1 on problems. |
| `routes` | List every URL. |
| `add-admin <email> <password> [--name N]` | Create an admin, or reset and reactivate one. |
| `add-user <email> <password> [--role admin\|editor] [--name N] [--temporary]` | Create or update any staff account. |
| `backup [--dest DIR] [--keep N]` | Consistent online copy of the database, uploads, and media with a verified `manifest.json`; keeps the newest 12 in `DATA_DIR/backups/`. Refuses (exit 2) a `--dest` under `public/`, the static folder, or `DATA_DIR/media`, which the web server can serve. |
| `verify-backup <folder>` | Re-check a backup: checksum, integrity, row counts, files, an active admin. Prints a log line. |
| `smoke <base_url> [--staging] [-v]` | Read-only check of a running site after a deploy, including the no-cookie promise. |
| `mail-test [--send ADDRESS]` | Show the SMTP settings (password masked), sign in to the mail server, and optionally send one test. |
| `retention [--apply --by NAME]` | Count (or, with `--apply`, delete) form messages and audit rows past their retention period. |
| `check-links [--external]` | Crawl the public site for broken links, missing `#targets`, empty sections, and placeholder text. |
| `card <section> --headline TEXT [--kicker TEXT]` | Render a 1200 x 630 share card into `public/assets/img/og/` (development packages needed). |
| `reset-db [--yes]` | Delete the database and uploads, then seed. Refused in production. |

## Tests

```bash
.venv/Scripts/python -m pytest -q                     # whole suite (a few minutes); each test uses its own temp data folder
.venv/Scripts/python -m pytest -q tests/test_cli_smoke.py   # one file
```

GitHub runs the whole suite and the site checks on every push and pull request (`.github/workflows/build.yml`, made-up
settings only), so locally it is enough to run the files a change touches.

Before the first commit of a clone, turn on the repository's pre-commit hook. It runs
`tests/test_repo_hygiene.py`, which refuses a commit that would add a `.env`, a database, a backup, an export,
a key, or anything that looks like a credential:

```bash
git config core.hooksPath .githooks
```

On Windows, mark the hook executable when it is first committed: `git add --chmod=+x .githooks/pre-commit`.

## Project Layout

```
app/__init__.py      create_app(): settings, security, logging, error pages, routes, migrations, /healthz
app/__main__.py      python -m app; app/cli.py holds the commands
app/config.py        settings from the environment and .env
app/db.py            sqlite3 wrapper (dict rows, WAL, busy timeout, transactions, audit log)
app/migrations/      run at every boot: schema, new columns, content sync, one-time data fixes
app/content/         every editable block, one module per page group (defaults, labels, hints)
app/content_store.py read side of the content (cached); app/cms_store.py write side (validation, saves)
app/groups.py        Google Groups provider for the optional automated mailing-list sign-up (app/routes/lists.py)
app/features.py      hidden-until-ready features (toggle blocks, the gated() route decorator)
app/security.py      CSRF, security headers and CSP, rate limits, passwords, sessions, lockout, guards
app/routes/          one Blueprint per page group, the staff area (admin*.py), auth.py, wellknown.py
app/templates/       Jinja2: layout, partials, pages, admin, auth, errors
app/verify.py        verified backups; app/retention.py, app/smoke.py, app/linkcheck.py, app/cards.py: ops commands
public/assets/       CSS, main.js, fonts, images, share cards (served at /assets)
ops/costs.yml        running-costs ledger (empty template until the Board approves a host)
tests/               pytest suite; .githooks/ the pre-commit hook
wsgi.py              `app` for any WSGI server
DATA_DIR (data/)     wrrf.db (+ -wal, -shm), uploads/, media/, logs/, backups/  (never committed)
```

## Content Editing Model

No visitor-facing sentence, heading, label, link, list item, image, or statistic lives only in a template.

- **Blocks.** Each page group has a module in `app/content/` that declares its blocks: key, staff group, label,
  type, default value, and a hint. Types: `text`, `textarea`, `html` (sanitized), `url` (validated), `image`
  (with an `_alt` partner), `list` (rows with a schema, for cards, FAQs, steps, and schedules), and `toggle`.
  Staff edit them in **Staff > Website Content**; changes go live at once.
- **Defaults and edits.** The boot migration inserts new blocks and moves never-edited ones to the current
  default. Anything staff edited is never overwritten.
- **Collections.** Events, people, documents and folders, photos, sponsors and partners, custom pages (`/p/<slug>`),
  messages, and accounts have their own staff screens.
- **Single source.** Each fact lives in one block (dates, addresses, links) and other pages reuse it. Email
  addresses are proposals until WRRF's Google Workspace is live and are edited only in the Global group.

## Hidden-Until-Ready Features

Some pages and features are built ahead of real content or a Board decision (for example donations, the
financials shelf, the FAQ, the newsletter sign-up, sponsor levels, and the automated mailing-list sign-up). Each is switched by a `toggle` block that defaults to
**off** and is labelled in Staff > Website Content (most start with "Publish ..."). While it is off:

- visitors get a 404, and the page is absent from the sitemap, search, menus, the footer, and every link on other
  pages (templates link to it only inside `{% if feature_on('key') %}`);
- signed-in staff can open it as a preview, sent with `noindex` and a preview notice.

Routes use `@gated('key')` from `app/features.py`; templates use `feature_on('key')`; a gated page includes
`partials/preview-notice.html`. Policies shown on the site are drafts for Board adoption and say so until a toggle
records adoption.

## Privacy and Security Posture

- **Readers get no cookie.** Only pages with a form (Contact, Volunteer, the mailing-list sign-up and confirmation
  pages once the automated mode is on) and the staff sign-in set one small signed cookie, `wrrf_session` (HttpOnly, SameSite=Lax, Secure in production). Confirmation tokens are signed and travel
  in URLs, never in cookies. `python -m app smoke` checks this against the live site, where a host or CDN could
  add one.
- bcrypt passwords; sessions expire 12 hours after sign-in and are revoked on sign-out, password change, admin
  reset, or deactivation; signed, expiring CSRF tokens and an Origin check on every form; a strict Content Security
  Policy with no inline script; sign-in rate limits and lockout; staff HTML sanitized with nh3; uploaded images
  decoded and re-encoded; documents served only through an access-checked route.
- Form messages are always stored (Staff > Messages) and emailed only when SMTP is configured.
- Retention: contact and volunteer messages and the audit log are kept 3 years (`python -m app retention`).
- `/.well-known/security.txt` is published only once the **Security contact email** block holds a group address.
- Nothing secret is committed: `.env`, databases, backups, exports, and keys are ignored and the hygiene test
  enforces it.

## Configuration

Copy `.env.example` to `.env`; every variable is documented there, and real environment variables win over the
file. For a live site set at least `WRRF_ENV=production`, `SESSION_SECRET`, `SITE_URL`, `TRUSTED_PROXIES`,
`DATA_DIR`, and the `SMTP_*` values. DEPLOYMENT.md explains each, including the two optional
`GOOGLE_GROUPS_*` values for the mailing-list sign-up.

## Brand

The site follows the WRRF Brand and Document Standards (`05 Branding / 01 Standards and Procedures`): the palette
tokens at the top of `public/assets/css/styles.css`, Barlow self-hosted from `public/assets/fonts/` (SIL Open Font
License), the official logos in `public/assets/img/` (never redrawn or recolored), no letter-spacing, no en or em
dashes in copy, and *FIRST* always in italics. CalGames and the WRRF Conference are sub-brands of this one site,
not separate websites.

Navigation order everywhere: Home, About, CalGames, Conference, Resources, Volunteer, Calendar, Merch, Contact,
with sub-pages in dropdowns. The footer is one slim band that repeats nothing from the menu.

Old addresses keep working through permanent (301) redirects in `app/redirects.py`: calgames.org and
www.calgames.org (by Host header), the old WordPress year pages, the old conference minisite, and `/store` to
`/merch`.

## Still to Finish Before Launch

- Choose the host and name the website owner and a backup (Board decision; see DEPLOYMENT.md).
- Create individual staff accounts and retire any shared login.
- Set SMTP and run `python -m app mail-test --send <your address>`.
- Create the security group address, then fill in the Security contact email block.
- Create the Google Groups for the mailing lists and fill in each list row's group address; switch on the
  automated sign-up only after the setup in [DEPLOYMENT.md](DEPLOYMENT.md#mailing-lists).
- Upload the public documents to the document library, confirm the Board roster and intern details, and add photos.
- Redirect calgames.org only after this site is live at wrrf.org, and keep the domain registered.
