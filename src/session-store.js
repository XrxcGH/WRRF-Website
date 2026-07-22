'use strict';

/*
 * A tiny express-session store backed by the same node:sqlite database.
 * Avoids adding a native/session-store dependency.
 */

const session = require('express-session');
const { db, run, get } = require('./db');

module.exports = function createStore() {
  const Store = session.Store;

  class SqliteStore extends Store {
    constructor() {
      super();
      // Sweep expired sessions hourly.
      this._sweep = setInterval(() => {
        try {
          run('DELETE FROM sessions WHERE expires < ?', [Date.now()]);
        } catch (_) { /* ignore */ }
      }, 60 * 60 * 1000);
      if (this._sweep.unref) this._sweep.unref();
    }

    _expiry(sess) {
      const maxAge = sess.cookie && sess.cookie.maxAge;
      return Date.now() + (maxAge || 1000 * 60 * 60 * 24 * 14); // default 14 days
    }

    get(sid, cb) {
      try {
        const row = get('SELECT data, expires FROM sessions WHERE sid = ?', [sid]);
        if (!row) return cb(null, null);
        if (row.expires < Date.now()) {
          run('DELETE FROM sessions WHERE sid = ?', [sid]);
          return cb(null, null);
        }
        return cb(null, JSON.parse(row.data));
      } catch (err) {
        return cb(err);
      }
    }

    set(sid, sess, cb) {
      try {
        run(
          `INSERT INTO sessions (sid, data, expires) VALUES (?,?,?)
           ON CONFLICT(sid) DO UPDATE SET data = excluded.data, expires = excluded.expires`,
          [sid, JSON.stringify(sess), this._expiry(sess)]
        );
        cb && cb(null);
      } catch (err) {
        cb && cb(err);
      }
    }

    touch(sid, sess, cb) {
      try {
        run('UPDATE sessions SET expires = ? WHERE sid = ?', [this._expiry(sess), sid]);
        cb && cb(null);
      } catch (err) {
        cb && cb(err);
      }
    }

    destroy(sid, cb) {
      try {
        run('DELETE FROM sessions WHERE sid = ?', [sid]);
        cb && cb(null);
      } catch (err) {
        cb && cb(err);
      }
    }

    clear(cb) {
      try {
        run('DELETE FROM sessions');
        cb && cb(null);
      } catch (err) {
        cb && cb(err);
      }
    }
  }

  return new SqliteStore();
};
