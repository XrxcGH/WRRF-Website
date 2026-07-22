'use strict';

/*
 * Database layer — Node's built-in SQLite (node:sqlite).
 *
 * We use the built-in driver so the app has ZERO native dependencies and runs
 * anywhere Node 18+ is available with no compile step. The tiny wrapper below
 * exposes a better-sqlite3-style API (prepare/get/all/run/exec/transaction),
 * so if you ever want to switch to better-sqlite3 for production you can swap
 * this one file and leave the rest of the app untouched.
 */

const path = require('path');
const fs = require('fs');
const { DatabaseSync } = require('node:sqlite');

const DATA_DIR = process.env.DATA_DIR
  ? path.resolve(process.env.DATA_DIR)
  : path.join(__dirname, '..', 'data');
const UPLOAD_DIR = path.join(DATA_DIR, 'uploads');
const DB_PATH = path.join(DATA_DIR, 'wrrf.db');

fs.mkdirSync(UPLOAD_DIR, { recursive: true });

const db = new DatabaseSync(DB_PATH);
db.exec('PRAGMA journal_mode = WAL;');
db.exec('PRAGMA foreign_keys = ON;');

/* ---- schema ---- */
const SCHEMA = `
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'editor',
  active INTEGER NOT NULL DEFAULT 1,
  must_change_password INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS content_blocks (
  key TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  page TEXT NOT NULL,
  type TEXT NOT NULL DEFAULT 'text',
  value TEXT NOT NULL DEFAULT '',
  hint TEXT,
  sort INTEGER DEFAULT 0,
  updated_at TEXT,
  updated_by INTEGER
);

CREATE TABLE IF NOT EXISTS people (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL DEFAULT 'board',
  name TEXT NOT NULL,
  role TEXT,
  bio TEXT,
  email TEXT,
  photo TEXT,
  is_lead INTEGER NOT NULL DEFAULT 0,
  sort INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  starts_on TEXT,
  ends_on TEXT,
  date_label TEXT,
  location TEXT,
  description TEXT,
  url TEXT,
  status TEXT NOT NULL DEFAULT 'upcoming',
  featured INTEGER NOT NULL DEFAULT 0,
  sort INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS doc_categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  slug TEXT UNIQUE NOT NULL,
  description TEXT,
  sort INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER REFERENCES doc_categories(id) ON DELETE SET NULL,
  title TEXT NOT NULL,
  description TEXT,
  stored_name TEXT NOT NULL,
  original_name TEXT NOT NULL,
  mime TEXT,
  size INTEGER,
  visibility TEXT NOT NULL DEFAULT 'staff',
  uploaded_by INTEGER,
  uploaded_at TEXT NOT NULL,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS contact_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT, email TEXT, team TEXT, topic TEXT, subject TEXT, message TEXT,
  ip TEXT, user_agent TEXT,
  is_read INTEGER NOT NULL DEFAULT 0,
  is_archived INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  action TEXT NOT NULL,
  detail TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  sid TEXT PRIMARY KEY,
  data TEXT NOT NULL,
  expires INTEGER NOT NULL
);
`;

db.exec(SCHEMA);

/* ---- convenience helpers ---- */
function run(sql, params = []) {
  return db.prepare(sql).run(...normalize(params));
}
function get(sql, params = []) {
  return db.prepare(sql).get(...normalize(params));
}
function all(sql, params = []) {
  return db.prepare(sql).all(...normalize(params));
}
function normalize(params) {
  if (Array.isArray(params)) return params;
  return [params];
}
function transaction(fn) {
  return (...args) => {
    db.exec('BEGIN');
    try {
      const result = fn(...args);
      db.exec('COMMIT');
      return result;
    } catch (err) {
      db.exec('ROLLBACK');
      throw err;
    }
  };
}
function audit(userId, action, detail) {
  run('INSERT INTO audit_log (user_id, action, detail, created_at) VALUES (?,?,?,?)', [
    userId || null,
    action,
    detail || null,
    new Date().toISOString(),
  ]);
}

module.exports = {
  db,
  run,
  get,
  all,
  transaction,
  audit,
  paths: { DATA_DIR, UPLOAD_DIR, DB_PATH },
};
