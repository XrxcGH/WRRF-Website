# Deploying the WRRF Website

How to put the Python site on a server, update it, back it up, restore it, and watch it. Written for WRRF's web
maintainers (grp-web-editors). It replaces the Node-era steps in the Drive copy of the **Website Deploy and Backup
Runbook** and section 7 of the **Security Baseline** (both in `06 Technology / 01 Procedures`), which still
describe `npm`, `server.js`, and Node: the runbook owner should update those two documents to point here.

The host is not yet chosen: the Board decides it from the **Website Hosting Options** brief
(`06 Technology / 03 Website`). Everything below is host-neutral; the short [Host Notes](#host-notes) section covers
the options in that brief.

All rights reserved, Western Region Robotics Forum.

## What the Site Needs

| Need | Why |
|---|---|
| Python 3.12 or newer | The app and its pinned packages (`requirements.txt`). No compiler, Node, or build step. |
| A persistent disk of 1 GB or more, mounted at `DATA_DIR` | The database (`wrrf.db` with its `-wal` and `-shm` files), uploaded documents, media, logs, and backups live there. A host whose files vanish on restart would erase them. |
| One always-on process | `python -m app run` (waitress, 8 threads). Rate limits and lockouts live in that process: never run several worker processes. |
| HTTPS on wrrf.org and www.wrrf.org | Staff sign-in and forms must be encrypted. HSTS and the Secure cookie switch on in production over HTTPS. |
| Outgoing email (SMTP) | Contact and volunteer messages are stored either way; email tells staff they arrived. |
| A backup routine and an off-server copy | See [Backups](#backups). |

## Environment

Set these in the host's environment settings (or `.env` beside the code on a plain server). Values live in the
password manager, never in Drive or the repository. `.env.example` documents every variable.

| Variable | Value |
|---|---|
| `WRRF_ENV` | `production` |
| `SESSION_SECRET` | 64 random characters: `python -c "import secrets; print(secrets.token_hex(32))"`. Changing it signs everyone out. |
| `SITE_URL` | `https://wrrf.org` |
| `DATA_DIR` | The persistent disk's mount path. |
| `HOST`, `PORT` | `127.0.0.1` and a port when a proxy runs on the same machine; `0.0.0.0` and the platform's port on a managed host. |
| `TRUSTED_PROXIES` | The real number of proxies in front of the app (0 when none). Never more: a higher number lets visitors forge their address and dodge rate limits. When above 0, the app must be reachable only through those proxies. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | The first admin, used once by `seed`. Remove `ADMIN_PASSWORD` from the environment afterwards. |
| `CONTACT_TO`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` | Where form messages are emailed. See [Email](#email). |
| `MAX_UPLOAD_MB` | Largest document upload (default 25). Any proxy in front must accept bodies of at least `MAX_UPLOAD_MB + 1` MB (for example nginx `client_max_body_size 30m;`), or large uploads fail before reaching the site. |
| `GOOGLE_GROUPS_SERVICE_ACCOUNT_FILE`, `GOOGLE_GROUPS_ADMIN_EMAIL` | Optional; only for the automated mailing-list sign-up. See [Mailing Lists](#mailing-lists). |
| `BACKUP_STALE_DAYS` | Optional; the staff dashboard flags a backup older than this (default 35). |

## First Deploy

1. Copy the repository to the server (or connect the platform to the GitHub repository).
2. `python -m venv .venv` then `.venv/bin/python -m pip install -r requirements.txt`.
3. Set the environment above, with `DATA_DIR` on the persistent disk.
4. `python -m app seed` (first deploy only; it creates the tables, content, and the first admin).
5. `python -m app check`: fix every PROBLEM line and read every WARNING line.
6. Start `python -m app run` under the platform runner or a process manager (systemd, a Windows service), or point
   any WSGI server at `wsgi:app` with **one** process.
7. Put it behind HTTPS (the platform's certificate, or nginx or Caddy).
8. `python -m app smoke https://wrrf.org` from any computer.
9. Sign in, change the first admin password, and create one account per staff member in **Staff > Staff Accounts**.
10. `python -m app mail-test --send <your address>`, then a test message through the contact form.
11. `python -m app backup` and copy the folder off the server (see [Backups](#backups)).

`seed` on an existing database only fills in what is missing; it never wipes anything. `reset-db` wipes everything
and is refused in production.

## Routine Deploy

Deploy on a weekday, never in the week before an event, and not during the change freeze from September 1 to
October 25 (Workspace Admin Runbooks, section 4).

1. **Back up first:** `python -m app backup`. Non-negotiable. It must end with "written and verified".
2. Update the code (`git pull`, or let the platform pull the new commit).
3. `python -m pip install -r requirements.txt` (add `-r requirements-optional.txt` only where the automated
   mailing-list sign-up is on; see [Mailing Lists](#mailing-lists)).
4. Restart the site (the platform does this on deploy). Migrations run at start-up and keep staff edits.
5. `python -m app check` on the server, then `python -m app smoke https://wrrf.org` from anywhere.
6. Verify by hand, in this order: the home page loads; `/documents` lists documents; a staff sign-in works; a test
   contact message is stored under Staff > Messages and arrives by email; `/search` returns results; a staff-only
   document still refuses a signed-out visitor.
7. Check who can open the general contact mailbox: safety messages arrive there until the safety address is live. If
   anyone but administrators can, limit the mailbox to them or set up the safety address (see
   [Launch Checklist](#launch-checklist)).

### Texts an Upgrade Set Aside

An upgrade can keep a copy of a text that staff saved, so somebody can check it. The Activity Log then says "saved text
set aside to be checked" and names the text. The copy is only in the database, so checking it takes access to the
server. If `DATA_DIR` is not set in your terminal, write the folder's full path in place of `$DATA_DIR`.

1. Read the kept texts. An empty result means there is nothing to check.

   ```bash
   python -c "import sqlite3, sys; [print(*row, sep='\n', end='\n\n') for row in sqlite3.connect(sys.argv[1]).execute('SELECT key, value FROM wrrf_meta WHERE key LIKE ?', ['set-aside:%'])]" "$DATA_DIR/wrrf.db"
   ```

2. Check each text as its note says. Then check the other fields of the same list under Staff > Website Content in the
   same way, such as session titles and summaries. Save there whatever should be on the site.
3. Run `python -m app backup`, then delete the copy. Put the key from step 1 at the end. It must print 1. The text
   stays in backups made before this.

   ```bash
   python -c "import sqlite3, sys; db = sqlite3.connect(sys.argv[1]); print(db.execute('DELETE FROM wrrf_meta WHERE key = ? AND key LIKE ?', [sys.argv[2], 'set-aside:%']).rowcount); db.commit()" "$DATA_DIR/wrrf.db" "set-aside:conference_2025_thanks"
   ```

## Rollback

1. Redeploy the previous commit (the platform's "rollback" button, or `git checkout <previous commit>` on a server)
   and reinstall `requirements.txt`.
2. Restart and run `python -m app smoke`.
3. Migrations only add tables, columns, and content, so the older code runs against the newer database. If a
   release changed data in a way the older code cannot read, restore the backup taken before the deploy (below).

## Backups

The data folder is not in Google Drive. If it is lost, every event, person, document, message, and content edit
is lost with it; backing up the repository backs up none of it.

| When | What |
|---|---|
| Before every deploy | `python -m app backup` |
| Weekly | `python -m app backup` (a scheduled job where the host allows it; otherwise by hand) |
| Monthly | Copy the newest backup folder off the server to a WRRF-owned location that two officers can reach (the 06 Technology shared drive or an encrypted drive held by an officer). Never a personal account. |
| After any bulk document upload | `python -m app backup` |
| Each June (annual review) | Restore test with `python -m app verify-backup <folder>` and a trial start (below); include the data folder in the annual offline snapshot (Records and Retention, section 5). |

`backup` uses SQLite's online backup API, so it is safe while the site runs. Each copy goes to
`DATA_DIR/backups/wrrf-<date>_<time>/` with `wrrf.db`, `uploads/`, `media/`, and a `manifest.json` recording the
row count of every table, the database checksum, every uploaded file, the check results, and the restore steps.
A copy that fails its checks is renamed `...-FAILED`, gets a `FAILED.txt`, and the command exits 1. The newest
12 verified copies are kept (`--keep N` to change). The staff dashboard shows the age of the newest backup and
flags it after 35 days.

Never copy `wrrf.db` alone while the site runs: recent changes sit in `wrrf.db-wal` until SQLite folds them in.

Log every backup in `06 Technology / 01 Procedures / Backup & Restore Procedure/`: date, what, where, and the
verification result. `python -m app verify-backup <folder>` prints a ready-made log line.

Backups hold every password hash and contact message. Keep them out of any folder the web server serves, and out
of personal storage. `python -m app backup --dest DIR` enforces the first part: it refuses, with exit code 2 and
nothing written, any folder that resolves (after `..` and symbolic links) to or under the repository's `public/`
folder, the static folder (`public/assets`), or the media folder (`DATA_DIR/media`).

### June Restore Test

1. Copy a recent backup folder to a scratch location.
2. `python -m app verify-backup <folder>` must end "verified OK".
3. Start a private copy against it: set `DATA_DIR` to a new scratch folder holding that `wrrf.db`, `uploads/`, and
   `media/`, then `python -m app run --port 4000`.
4. Sign in and open one public and one staff-only document. Record the result in the backup log.

## Restore

1. Stop the site.
2. Move the current data folder aside (rename it). Do not delete it until the restore is verified: it may hold the
   only copy of something the backup predates.
3. Create the data folder again and copy `wrrf.db`, `uploads/`, and `media/` from the backup folder into it.
4. Make sure no `wrrf.db-wal` or `wrrf.db-shm` file sits beside the restored `wrrf.db`; delete any that are there
   (left over from the old database, they would corrupt the restored one).
5. Start the site, then `python -m app check` and `python -m app smoke https://wrrf.org`.
6. Verify by hand: staff sign-in, `/documents`, and a file download.

## Health Check and Uptime Monitoring

`GET /healthz` answers `200 {"status": "ok"}` when the database answers and the upload folder is writable, and
`503 {"status": "error"}` otherwise. It is never cached (`Cache-Control: no-store`), never indexed
(`X-Robots-Tag: noindex`), sets no cookie, and names no version, host, or cause.

- Set it as the host's health-check path, so a broken instance is restarted or a bad deploy is not switched in.
- Add one external uptime monitor (any free monitoring service) that requests `https://wrrf.org/healthz` every
  5 minutes and alerts a WRRF role address that reaches at least two people, never one person's inbox. Name the
  person who acknowledges alerts, as the Security Baseline asks for Workspace alerts.
- A 503 means: check the disk is mounted and not full, then `python -m app check` on the server and the log at
  `DATA_DIR/logs/wrrf.log`.

## Email

Every address on the site is a proposal until WRRF's Google Workspace is live; addresses are edited in Staff >
Website Content (Global group), not here. The toggle "Email addresses: WRRF email addresses are live" (`emails_live`,
off by default) shows addresses as plain text and sends every email button to the contact form until the Google
Workspace mailboxes exist and a test message reaches each one; turn it on at cutover. For outgoing mail the Hosting Options brief recommends a dedicated
Workspace account with 2-Step Verification and an app password on `smtp.gmail.com` port 587
(`SMTP_SECURITY=starttls`).

`python -m app mail-test` prints the settings with the password hidden, connects, secures the connection, signs in,
and names the failure class (auth, tls, timeout, refused, dns, sender, recipient, protocol) with a hint.
`--send <address>` also sends one test message, synchronously, to the address you type. Run it at cutover and after
any change to the mail account. An app password stops working when its account's password changes.

## Mailing Lists

WRRF's mailing lists run on Google Groups. One list block, "Mailing lists (Google Groups)" in Staff > Website
Content (Global group), holds one row per group: name, one-line description, group address, join page link,
audience, and "Show on" (home, volunteer, footer, calendar, CalGames). Every join button and group
link on the site comes from this block and from nowhere else: the Home join band, the footer button, the Volunteer
card, the Calendar button beside Subscribe, and the line in CalGames Team Registration. Every one of those buttons
carries the same words, "Join the mailing list", from one block in the same group ("Mailing lists: join button
text"), so staff change the wording once. A row shows only when it
has a name and either a join page link or a group address, so a group that does not exist yet never appears, and
while no row is usable those places print no join button, heading, or line at all (Home then closes on its contact
band, which links to the contact form). Staff > Mailing Lists
(`/staff/lists`) is the status page: it lists what is set up and what is missing, and shows recent sign-up
events. The code is `app/routes/lists.py` and `app/groups.py`.

### Two Modes

1. **Join links (the default; nothing to configure).** The button opens the group's own page on Google Groups,
   or, when a row has only a group address, starts an email to `group+subscribe@domain`. Google handles
   confirmation and unsubscribing. The site stores nothing, and Home and Volunteer stay cookie-free.
2. **Automated (off by default).** Switched on by the toggle "Mailing lists: sign up on this site through the
   Google Groups API" (`maillists_api_enabled`, Global group). The buttons go to `/lists/join`; the person enters
   an email and picks a list; the site emails a signed link that works for 3 days; on the confirmation page the
   person presses "Confirm and join", and only then does the site add them through the Google Admin SDK Directory
   API (`members.insert`). Nobody is added before that press.

While the toggle is off, `/lists/join` and `/lists/confirm` answer 404 for visitors (signed-in staff can preview
them). While the toggle is on but anything below is missing, the buttons quietly stay in join-link mode, and
Staff > Mailing Lists names what is missing.

### Where Things Stand

WRRF's new Workspace groups do not exist yet, and every WRRF address is a proposal until Google Workspace is live.
Leave each row's group address blank until its group really exists: a row with neither an address nor a join page
link stays hidden, and a row without an address cannot use the automated mode. The shipped list has one row,
"WRRF Community Group", as an example with no join page link and no group address, so the site shows no join
button anywhere until staff add a real group (the dashboard says "Mailing lists: hidden until a group is added").
The link to the Google Group the previous site used is retired: at boot, a database that still holds it loses the
link and keeps every word staff wrote (`app/migrations/190_retire_old_group_link.py`). The public list WRRF plans
to create is a proposal (for example `community@wrrf.org`, not live). When it exists, put its address in the
row's group address and its Google Groups page in the join page link, and the buttons appear on Home, the footer,
Volunteer, Calendar, and CalGames. Clear both fields to hide them again.

### Group Settings (Google Side)

Recommended for every list group, in the Admin console (Directory > Groups > the group > Settings):

- Who can join: "Anyone on the web can ask" or "Anyone can join" (join-link mode needs this; the automated mode
  does not, because the API adds members directly).
- Who can view members: group managers only. Members' addresses must never be public.
- Who can post, and message moderation: as the Communications Lead decides (an announcement list is typical).
- Allow members outside your organization: on, because people sign up with their own email.
- Keep Google's default email footer, which carries the leave link the site promises.
- Organization-wide (Apps > Google Workspace > Groups for Business > Sharing settings): group owners can allow
  external members.

### Automated Mode: One-Time Setup

A Workspace super admin does steps 1 to 4. Nothing in these steps is committed to the repository.

1. **Google Cloud project** owned by the WRRF Workspace: APIs & Services > Library > enable "Admin SDK API". Nothing
   else is needed (the site does not use the Groups Settings API).
2. **Service account** in that project (IAM & Admin > Service accounts), with no project roles. Keys > Add key >
   JSON. Store the file on the server outside the repository and outside any backup that leaves the server,
   readable only by the site's user (for example mode 0400). Never commit it, email it, or put it in Drive.
3. **Domain-wide delegation** (Admin console > Security > Access and data control > API controls > Domain-wide
   delegation > Add new): the client ID is the service account's numeric Client ID, and the scopes are exactly
   these two, comma separated:
   `https://www.googleapis.com/auth/admin.directory.group.member` (add members) and
   `https://www.googleapis.com/auth/admin.directory.group.readonly` (the staff "Check the Google connection"
   button reads the group).
4. **A Workspace user for the service account to act as.** A dedicated account, or an officer, that holds the
   "Groups Admin" admin role (Admin console > Account > Admin roles). Not a super admin. If that account is
   suspended or loses the role, sign-ups fail with a clear message on the confirmation page and a "failed" event in
   the audit log.
5. **Server settings** (`.env` or the host's environment settings), then restart:

   | Variable | Value |
   |---|---|
   | `GOOGLE_GROUPS_SERVICE_ACCOUNT_FILE` | Path to the JSON key from step 2, outside the repository. |
   | `GOOGLE_GROUPS_ADMIN_EMAIL` | The Workspace user from step 4. |

   Working SMTP is also required (`SMTP_HOST` and `SMTP_FROM`, see [Email](#email)), because the confirmation link
   goes out by email. `SMTP_FROM` should be a wrrf.org address that passes SPF, DKIM, and DMARC. `.env.example`
   shows both Google variables, commented out, with placeholder values only.
6. **Optional packages.** The Google client libraries are not needed by the rest of the site, so they live in
   `requirements-optional.txt` (`google-auth` and `requests`, pinned, with their dependencies). Install them on
   the server: `python -m pip install -r requirements.txt -r requirements-optional.txt`. Without them the site runs
   normally and the status page names the missing packages.
7. In Staff > Website Content (Global group), fill in each row's group address, then switch on the toggle.
8. In Staff > Mailing Lists, every check should be green. An admin presses "Check the Google connection" (it asks
   Google for each group with `groups.get` and adds nobody). Then sign up once with an address of your own and
   confirm it.

### Testing Without Google

The site talks to Google through one small provider interface (`app/groups.py`). `FakeProvider` is an in-memory
stand-in that records members and can be told to fail; the automated tests use it (`tests/test_lists_api.py` and
`tests/test_lists_groups.py`), so the suite never calls Google. To try the whole flow on your own computer, set
`SMTP_HOST` and `SMTP_FROM` (a local mail catcher is enough), add a row with a group address (for example
`news@example.org`), switch on the toggle, and start the site with the fake provider:

```python
from app import create_app
from app.groups import FakeProvider
app = create_app()
app.config['GROUPS_PROVIDER'] = FakeProvider()
app.run(port=3001)   # any free port
```

With the fake provider injected, the Google settings and optional packages are not required, and no member is
added anywhere real.

### Double Opt-In, Limits, and What Is Stored

- **Double opt-in.** Requesting a link changes nothing. The site adds a person only after they open the emailed
  link and press the confirmation button. Every request ends on the same "Check your inbox" page whatever
  happened, so the page never reveals whether an address is already on a list.
- **Limits.** Per connection: 10 sign-up requests and 30 confirmations an hour (then "Too many requests"). Per
  address: 2 confirmation emails a day, and 200 a day for the whole site (extra requests are skipped silently).
  Links expire after 3 days. Both forms have a honeypot field and the site-wide CSRF check.
- **The link is sealed and signed** with `SESSION_SECRET`: the address cannot be read from it, so it never appears
  in server logs. Changing `SESSION_SECRET` makes links already sent stop working. The site's own log leaves
  query strings out, but a web server or proxy in front may log them, including this token (`/lists/confirm?t=...`)
  and search terms. Opening the link only shows the button (the join is a POST), but turn query strings off in those
  logs, or keep the logs private and short-lived.
- **Stored by the site: nothing about the person.** The site keeps no member list. The audit log records the event
  and the list name (confirmed, already a member, failed with Google's error text, connection checked), and the
  site never writes the person's address there. The
  confirmed address goes to Google, which keeps the membership and handles leaving. The sign-up and confirmation
  pages set the same small signed form cookie as Contact and Volunteer; the buttons on Home and Volunteer stay
  cookie-free.

### Turning It Off

Switch the toggle off: `/lists/join` and `/lists/confirm` answer 404 for visitors at once, and the buttons go back
to each group's own page. Clearing a row's group address also stops sign-ups for that list (links already sent
then show "This Link Has Expired"). To retire the automated mode, also remove the domain-wide delegation entry and
delete the service account key.

## Retention

`python -m app retention` counts what is past its period; `--apply --by "Name"` deletes it in one transaction,
records who ran it in the audit log, and compacts the database. Periods (one table, `RETENTION` in
`app/retention.py`): contact form messages 3 years, volunteer form sign-ups 3 years, the staff audit log 3 years.
Confirmation email records need no command: the running site deletes them after 90 days.

- **Cadence:** a dry run monthly; `--apply` quarterly, by a named admin, after a backup.
- **Never** while a legal hold is in place or being considered (Document Retention and Destruction Policy,
  section 5).
- **Gap to close:** the policy (a draft for Board adoption) has no row for web form messages; its nearest row is
  general email, 3 years as a practice. The Privacy page states 3 years. The Secretary should add a row for
  website form messages and the website audit log before anyone relies on `--apply`.
- Waivers, consents, media releases, incident reports, and student records are Drive, Gmail, or paper records:
  their owners handle them at the June review. The command says so every time.

## Link Checks and Share Cards

- `python -m app check-links` crawls every public page in-process against the configured database and reports
  broken internal links, missing `#targets`, empty sections, and placeholder text, with the page each was found
  on. Run it after large content edits. `--external` also checks outbound links (slow, polite, advisory): run it
  by hand before each season.
- Share cards (`public/assets/img/og/og-wrrf.png`, `og-calgames.png`, `og-conference.png`) are committed files.
  Regenerate one with `python -m app card <wrrf|calgames|conference> --headline "..." --kicker "..."` after
  installing `requirements-dev.txt`; the recipe is at the top of `app/cards.py`.

## Security

- HTTPS only; `TRUSTED_PROXIES` equal to the real hop count; the app port unreachable except through the proxy.
- `robots.txt` blocks everything outside production, so a staging copy is never indexed. `smoke --staging` expects
  that.
- Reports: [SECURITY.md](SECURITY.md). `/.well-known/security.txt` appears once the Security contact email block
  in Staff > Website Content holds a group address; it stays 404 until then.
- Preserve the posture: per-person staff accounts, staff-only documents served only through the access-checked
  route, `.env` never committed, and the pre-commit hook on (`git config core.hooksPath .githooks`).

## Handover

When a web maintainer's role ends: deactivate their staff account, remove them from grp-web-editors and the host
account, rotate the SMTP app password (the credential most likely to sit in an old local `.env`), and rotate
`SESSION_SECRET` if they held it (everyone signs in again once).

## Launch Checklist

- [ ] `WRRF_ENV=production`, `SESSION_SECRET`, `SITE_URL`, `TRUSTED_PROXIES`, `DATA_DIR` on a persistent disk.
- [ ] `python -m app check` shows no PROBLEM lines.
- [ ] `python -m app smoke https://wrrf.org` passes, including "sets no cookie" on every reading page.
- [ ] Staff sign-in, password change, and sign-out work; one account per person; no shared login.
- [ ] A Website Content edit shows on the public page at once.
- [ ] Contact and volunteer forms: message stored under Staff > Messages and received by email (`mail-test --send`).
- [ ] Safety messages: the safety address is set up and a test message reached every member, or only administrators can
      open the contact mailbox.
- [ ] Document upload, public download, and a staff-only document refused when signed out.
- [ ] calgames.org, www.calgames.org, and three old WordPress CalGames links land on the right wrrf.org pages.
- [ ] `python -m app backup` verified, a copy off the server, and a restore test done.
- [ ] `/healthz` set as the host health check, and an external uptime monitor alerting a role address.
- [ ] `python -m app check-links` reports no problems.
- [ ] Mailing lists: each list row's group address stays blank until its Workspace group exists. If the automated
      mode is on, Staff > Mailing Lists shows every check green and one real sign-up has been confirmed.

## Symptoms and Fixes

| Symptom | Fix |
|---|---|
| The site runs in development mode on the server | `WRRF_ENV` is not `production` in the environment the process manager uses. `python -m app check` prints what it sees. |
| "Refusing to start in production" | Set `SESSION_SECRET` (32 characters or more). |
| "Port ... is already in use" | Another copy is running: stop it, or use `--port`. |
| Seed used the wrong admin email | `.env` was not read. Fix the variables, then `python -m app add-user <email> <password> --role admin`. |
| Form messages are stored but no email arrives | `python -m app mail-test` names the failure. Until SMTP is set this is expected. |
| Large uploads fail with a bare error page | The proxy's body limit is below `MAX_UPLOAD_MB + 1` MB. |
| Every visitor shares one rate limit, or sign-in locks unexpectedly | `TRUSTED_PROXIES` is 0 behind a proxy (all requests look like the proxy). Set the real hop count. |
| Secure cookie or HSTS missing behind a proxy | The proxy must send `X-Forwarded-Proto`, and `TRUSTED_PROXIES` must count it. |
| Documents 404 after a restore | `uploads/` was not restored beside the database. |
| `/healthz` answers 503 | The disk is missing or full, or the database is locked or damaged: `python -m app check`, then the log. |
| The smoke check says a page "sets no cookie: Set-Cookie ..." | A host, CDN, or proxy feature is adding a cookie. Turn it off; reading the site must set none. |
| The staff dashboard flags an old backup | Run `python -m app backup`, and check the weekly job. |

## Host Notes

From the Website Hosting Options brief; nothing here is approved until the Board chooses.

- **Managed platform with a persistent disk** (the brief recommends Render, Starter web service with a 1 GB disk):
  build command `pip install -r requirements.txt`; start command `python -m app run`; health-check path
  `/healthz`; disk mounted at `DATA_DIR`; `HOST=0.0.0.0` and the platform's `PORT`; `TRUSTED_PROXIES` set to the
  number of proxies the platform documents. A site with a disk runs as one instance and restarts briefly on each
  deploy. Create the account under a WRRF role address, never a personal email.
- **A small Linux virtual machine** (the Azure nonprofit grant, a Lightsail instance, or a Droplet): run the app as
  its own service account under systemd with `HOST=127.0.0.1`, nginx or Caddy in front for HTTPS
  (`TRUSTED_PROXIES=1`), a cron job for the weekly `python -m app backup`, and operating-system updates by a
  named volunteer. On Linux the app keeps the data folder private to its account (mode 700).
- **Not suitable:** free tiers and serverless hosts whose files last only until the next restart or deploy.

Record the costs WRRF actually commits to in `ops/costs.yml`.
