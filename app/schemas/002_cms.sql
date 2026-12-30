-- CMS tables (owned by the cms agent). Every statement is idempotent: the schema loader runs this file at
-- every boot and from `python -m app seed`. Column additions to the older tables live in
-- app/migrations/100_cms.py because SQLite has no "ADD COLUMN IF NOT EXISTS".

-- Uploaded images. Files live in DATA_DIR/media/<name>; served at /media/<name>.
CREATE TABLE IF NOT EXISTS media (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,          -- random hex + extension from the detected type, e.g. 3f2a...c1.webp
  original_name TEXT,                 -- what the uploader called it (display only, never used as a path)
  mime TEXT NOT NULL,
  width INTEGER,
  height INTEGER,
  size INTEGER,
  alt TEXT NOT NULL DEFAULT '',
  purpose TEXT,                       -- block key, 'person', 'gallery', 'sponsor', 'page'
  uploaded_by INTEGER,
  created_at TEXT NOT NULL
);

-- "From the Field" photos.
CREATE TABLE IF NOT EXISTS gallery_photos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  image TEXT NOT NULL,                -- /media/<name> or a site-relative /assets path
  alt TEXT NOT NULL,
  caption TEXT NOT NULL DEFAULT '',
  credit TEXT NOT NULL DEFAULT '',
  section TEXT NOT NULL DEFAULT 'general',   -- general | calgames | conference
  taken_on TEXT,                      -- YYYY-MM-DD, optional
  sort INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT,
  updated_by INTEGER
);
CREATE INDEX IF NOT EXISTS gallery_photos_section ON gallery_photos (section, active, sort);

-- Sponsors and partners. Recognition only (Standards 9.4): name, logo, website.
CREATE TABLE IF NOT EXISTS sponsors (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'sponsor',     -- sponsor | partner
  tier TEXT NOT NULL DEFAULT '',            -- optional label, e.g. "Venue partner"
  section TEXT NOT NULL DEFAULT 'general',  -- general | calgames | conference
  logo TEXT,                                -- /media/<name>
  logo_alt TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '',
  sort INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT,
  updated_by INTEGER
);
CREATE INDEX IF NOT EXISTS sponsors_kind ON sponsors (kind, active, sort);

-- Staff-built pages served at /p/<slug>. One-time data steps use migrations.once() (wrrf_meta).
CREATE TABLE IF NOT EXISTS pages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT UNIQUE NOT NULL,
  title TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',            -- sanitised HTML
  hero_image TEXT,
  hero_alt TEXT NOT NULL DEFAULT '',
  published INTEGER NOT NULL DEFAULT 0,
  show_in_footer INTEGER NOT NULL DEFAULT 0,
  sort INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT,
  updated_by INTEGER
);
CREATE INDEX IF NOT EXISTS pages_published ON pages (published, show_in_footer, sort);
