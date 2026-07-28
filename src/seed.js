'use strict';

/*
 * Seed / migrate the database with the site's current content.
 *
 *   node src/seed.js           → create tables + insert any missing seed rows
 *   node src/seed.js --reset   → delete the database first, then seed fresh
 *
 * Safe to run repeatedly: content blocks upsert by key; people/events/
 * categories only seed when their table is empty, so your later edits are
 * never overwritten.
 */

require('dotenv').config();

const fs = require('fs');
const path = require('path');
const bcrypt = require('bcryptjs');

const reset = process.argv.includes('--reset');
const DATA_DIR = process.env.DATA_DIR
  ? path.resolve(process.env.DATA_DIR)
  : path.join(__dirname, '..', 'data');

if (reset) {
  for (const f of ['wrrf.db', 'wrrf.db-wal', 'wrrf.db-shm']) {
    const p = path.join(DATA_DIR, f);
    if (fs.existsSync(p)) fs.unlinkSync(p);
  }
  console.log('• database reset');
}

const { db, run, get, all } = require('./db');
const now = () => new Date().toISOString();

/* ---------------------------------------------------------------- admin user */
const adminEmail = (process.env.ADMIN_EMAIL || 'admin@wrrf.org').toLowerCase();
const adminPass = process.env.ADMIN_PASSWORD || 'wrrf-admin-2026';
let admin = get('SELECT * FROM users WHERE email = ?', [adminEmail]);
if (!admin) {
  run(
    `INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at)
     VALUES (?,?,?,?,1,?,?)`,
    [
      adminEmail,
      'WRRF Administrator',
      bcrypt.hashSync(adminPass, 12),
      'admin',
      process.env.ADMIN_PASSWORD ? 0 : 1,
      now(),
    ]
  );
  console.log(`• created admin account: ${adminEmail}`);
  if (!process.env.ADMIN_PASSWORD) {
    console.log(`  temporary password: ${adminPass}  (you'll be asked to change it on first login)`);
  }
} else {
  console.log(`• admin account already exists: ${adminEmail}`);
}

/* ------------------------------------------------------------- content blocks */
const blocks = [
  ['home_hero_title', 'Home', 'Hero heading', 'text', 'Building the Future Together'],
  ['home_hero_text', 'Home', 'Hero subtitle', 'html',
    'The <em>Western Region Robotics Forum</em> connects students, mentors, and educators to elevate competitive robotics across California and the West.'],
  ['home_intro_html', 'Home', 'Who We Are intro', 'html',
    '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California nonprofit corporation with IRS 501(c)(3) status.</p>' +
    '<p>Our goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K&ndash;16 students. We do that by hosting <span class="highlight-purple">off-season robotics competitions</span>, running <span class="highlight-purple">educational conferences and workshops</span>, and connecting teams with the mentors, resources, and corporate partners they need to thrive.</p>' +
    '<p>Though we are based in the San Francisco Bay Area, we support activities across the entire state of California.</p>'],
  ['calgames_announcement', 'CalGames', 'Save-the-date callout', 'html',
    'CalGames 2026 is confirmed for <strong>October 16&ndash;18, 2026 at Woodside High School</strong> (199 Churchill Avenue, Woodside, CA 94062). Team registration is opening soon &mdash; the registration link, rules, and schedule are published on the official event site as they are finalized. Watch <a href="https://calgames.org">calgames.org</a> or subscribe to the <a href="https://groups.google.com/group/wrrf-community?hl=en">WRRF mailing list</a> for updates.'],
  ['calgames_about', 'CalGames', 'About CalGames', 'html',
    '<p class="lead">CalGames is an annual <em>FIRST</em> Robotics Competition off-season event in the San Francisco Bay Area, presented by the Western Region Robotics Forum.</p>' +
    '<p>Off-season events extend the robotics season well past the four-month build-and-compete window. That extra engagement time solidifies what students learned during the official season, and gives new members a low-pressure first look at competitive robotics right at the start of the school year.</p>'],
  ['conference_intro', 'Conference', 'Conference intro', 'html',
    '<p class="lead">With inspiring presentations, hands-on workshops, social activities, and more, the WRRF Conference brings together over 200 middle and high school students and adult mentors from over 30 different schools and community organizations each year.</p>'],
  ['about_mission', 'About', 'Mission statement', 'html',
    '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California Nonprofit Corporation with IRS 501(c)(3) status. WRRF&rsquo;s goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K&ndash;16 students in the United States.</p>'],
  ['contact_email', 'Global', 'Primary contact email', 'text', 'wrrf.info@wrrf.org'],
  ['contact_conference_email', 'Global', 'Conference committee email', 'text', 'workshops@wrrf.org'],
  ['contact_address', 'Global', 'Mailing address', 'html',
    'Western Region Robotics Forum, Inc.<br>2530 Berryessa Road, #134<br>San Jose, CA 95132'],
  ['tax_id', 'Global', 'Tax ID (EIN)', 'text', '57-1167186'],
  ['store_url', 'Store', 'Merch store URL', 'text', 'https://www.cafepress.com/shop/wrrf'],
  ['footer_tagline', 'Global', 'Footer tagline', 'text', 'Empowering Robotics Communities'],
];
const upsertBlock = db.prepare(
  `INSERT INTO content_blocks (key, page, label, type, value, updated_at)
   VALUES (?,?,?,?,?,?)
   ON CONFLICT(key) DO UPDATE SET page=excluded.page, label=excluded.label, type=excluded.type`
);
let sort = 0;
for (const [key, page, label, type, value] of blocks) {
  upsertBlock.run(key, page, label, type, value, now());
}
console.log(`• content blocks ready (${blocks.length})`);

/* -------------------------------------------------------------------- people */
if (get('SELECT COUNT(*) c FROM people').c === 0) {
  const board = [
    ['Mike Schmit', 'President',
      'A working software engineer in Silicon Valley and a longtime FIRST mentor, Mike has spent more than a decade working with a FIRST team in San Jose. He helped establish WRRF to bring experience-based STEM learning to more students across the Bay Area and California.',
      'mike.schmit@wrrf.org', 1],
    ['Alvin Cheng', 'Secretary',
      'Alvin supports WRRF’s governance and record-keeping, helping coordinate the board’s work across the organization’s events and programs.',
      'alvin.cheng@wrrf.org', 0],
    ['Laura Hall', 'Treasurer',
      'Laura oversees WRRF’s finances, ensuring that registration fees, sponsorships, and donations are directed back into events, grants, and programming for teams.',
      'laura.hall@wrrf.org', 0],
    ['Ceal Craig, Ph.D.', 'Director',
      'A retired researcher and technology executive and a Society of Women Engineers Fellow, Ceal is a longtime contributor to WRRF and a frequent Conference presenter.',
      'ceal.craig@wrrf.org', 0],
    ['Sanjeev Agarwal', 'Director',
      'Sanjeev contributes to WRRF’s strategy and event operations, drawing on the professional engineering community to support participating teams.',
      'sanjeev.agarwal@wrrf.org', 0],
    ['Chris Kuszmaul', 'Director',
      'Chris supports WRRF’s mission of expanding access to collaborative, competitive, project-based STEM learning for students across the region.',
      'chris.kuszmaul@wrrf.org', 0],
    ['Jenny Stevens', 'Director',
      'Jenny helps guide WRRF’s programs and community partnerships in service of the organization’s STEM education goals.',
      'jenny.stevens@wrrf.org', 0],
  ];
  const interns = [
    ['Intern Name', 'Events & Operations Intern',
      'Supports planning and day-of logistics for CalGames and the WRRF Conference, from volunteer coordination to on-site operations.',
      'firstname@wrrf.org'],
    ['Intern Name', 'Communications & Outreach Intern',
      'Helps tell WRRF’s story across the website and social channels, and keeps the community informed about upcoming events.',
      'firstname@wrrf.org'],
    ['Intern Name', 'Technical & Web Intern',
      'Maintains WRRF’s website and digital tools, and supports the field and scoring technology used at events.',
      'firstname@wrrf.org'],
    ['Intern Name', 'Programs & Sponsorship Intern',
      'Assists with grant programs, sponsor relationships, and the resources WRRF provides to teams across the region.',
      'firstname@wrrf.org'],
  ];
  const ins = db.prepare(
    `INSERT INTO people (kind, name, role, bio, email, is_lead, sort, active)
     VALUES (?,?,?,?,?,?,?,1)`
  );
  board.forEach((p, i) => ins.run('board', p[0], p[1], p[2], p[3], p[4], i));
  interns.forEach((p, i) => ins.run('intern', p[0], p[1], p[2], p[3], 0, i));
  console.log(`• seeded people (${board.length} board, ${interns.length} interns)`);
} else {
  console.log('• people already present, skipping');
}

/* -------------------------------------------------------------------- events */
if (get('SELECT COUNT(*) c FROM events').c === 0) {
  const ins = db.prepare(
    `INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, featured, sort)
     VALUES (?,?,?,?,?,?,?,?,?,?)`
  );
  ins.run('CalGames 2026', '2026-10-16', '2026-10-18', 'October 16–18, 2026',
    'Woodside High School, 199 Churchill Ave, Woodside, CA',
    'Our flagship FIRST Robotics Competition off-season event, presented by the Western Region Robotics Forum. Friday is load-in and afternoon practice matches; qualification and elimination play run Saturday and Sunday. Team registration opening soon.',
    '/calgames', 'upcoming', 1, 0);
  ins.run('WRRF Conference 2026', null, null, 'Fall 2026 (dates TBA)',
    'Venue to be announced',
    'A day of presentations, hands-on workshops, panels, and social activities for middle and high school robotics students and their mentors.',
    '/conference', 'upcoming', 1, 1);
  ins.run('CalGames 2025', '2025-10-03', '2025-10-05', 'October 3–5, 2025',
    'Woodside High School, Woodside, CA', 'Held at Woodside High School.',
    '/calgames-2025', 'past', 0, 2);
  ins.run('WRRF Conference 2025', '2025-09-07', '2025-09-07', 'September 7, 2025',
    'Notre Dame High School, San Jose, CA',
    'Six session blocks across 30+ presentations and workshops, plus a Districts and AB 506 Q&A.',
    '/conference-2025', 'past', 0, 3);
  console.log('• seeded events (4)');
} else {
  console.log('• events already present, skipping');
}

/* ---------------------------------------------------------- document folders */
if (get('SELECT COUNT(*) c FROM doc_categories').c === 0) {
  const cats = [
    ['Bylaws & Policies', 'bylaws-policies', 'Governing documents, board policies, and the code of conduct.'],
    ['Event Planning (CalGames)', 'event-planning', 'Run-of-show, volunteer guides, and logistics for CalGames.'],
    ['Conference Materials', 'conference', 'Session schedules, presenter guides, and Conference planning docs.'],
    ['Forms & Templates', 'forms-templates', 'Reusable forms, letters, and templates for teams and staff.'],
    ['Meeting Minutes', 'meeting-minutes', 'Board and committee meeting notes.'],
    ['Branding & Media', 'branding-media', 'Logos, style guidance, and media assets.'],
  ];
  const ins = db.prepare('INSERT INTO doc_categories (name, slug, description, sort) VALUES (?,?,?,?)');
  cats.forEach((c, i) => ins.run(c[0], c[1], c[2], i));
  console.log(`• seeded document folders (${cats.length})`);
} else {
  console.log('• document folders already present, skipping');
}

console.log('\nSeed complete.');
