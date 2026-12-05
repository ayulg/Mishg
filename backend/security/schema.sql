-- Staff accounts only (roles: case_officer, admin). Survivors do NOT need an account:
-- they use a case ID + a secret access code (Level 1).
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,                       -- Argon2id
    role          TEXT NOT NULL CHECK (role IN
                  ('case_officer','admin')),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- A case row holds NO names and NO story. Only routing/status information.
CREATE TABLE IF NOT EXISTS cases (
    id                  TEXT PRIMARY KEY,              -- random, e.g. MG-7F3K-92QD
    level               INTEGER NOT NULL DEFAULT 1 CHECK (level IN (1,2,3)),
    status              TEXT NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open','contact_requested','in_support',
                                          'referred','closed')),
    access_hash         TEXT NOT NULL,                 -- Argon2id of the access code
    assigned_officer_id INTEGER REFERENCES users(id),  -- only set at Level 2+
    created_at          TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Report text, encrypted with a random per-case key (the "data key").
-- Level 1: the data key is wrapped ONLY by a key derived from the survivor's access
--          code, so staff or a database thief cannot read the report.
-- Level 2+: with the survivor's consent, a second copy of the data key is wrapped by
--          MASTER_KEY so an assigned case officer can open the case.
CREATE TABLE IF NOT EXISTS case_content (
    case_id           TEXT PRIMARY KEY REFERENCES cases(id) ON DELETE CASCADE,
    kdf_salt          BLOB NOT NULL,
    user_wrapped_key  BLOB NOT NULL,
    user_wrap_nonce   BLOB NOT NULL,
    master_wrapped_key BLOB,                           -- NULL until she consents
    master_wrap_nonce  BLOB,
    content_nonce     BLOB NOT NULL,
    content_ct        BLOB NOT NULL
);

-- Survivor contact details (Level 2 only). Separate table AND separate key.
CREATE TABLE IF NOT EXISTS identity_link (
    case_id TEXT PRIMARY KEY REFERENCES cases(id) ON DELETE CASCADE,
    nonce   BLOB NOT NULL,
    ct      BLOB NOT NULL
);

-- Optional Fayda verification: ONLY a keyed fingerprint of the person's pseudonymous Fayda
-- token (never the Fayda number, never a name). Used for one rule: one open Level 2 request
-- per verified person. Removed automatically when she withdraws consent or erases the case.
CREATE TABLE IF NOT EXISTS fayda_links (
    token_hash TEXT PRIMARY KEY,
    case_id    TEXT NOT NULL UNIQUE REFERENCES cases(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Evidence files are stored encrypted on disk; the DB keeps the hash of the ORIGINAL.
CREATE TABLE IF NOT EXISTS evidence (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id     TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    sha256      TEXT NOT NULL,
    size_bytes  INTEGER NOT NULL,
    mime_type   TEXT NOT NULL,
    stored_name TEXT NOT NULL,                         -- random name on disk
    nonce       BLOB NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Retaliation log: date and note are both encrypted with the case data key.
CREATE TABLE IF NOT EXISTS retaliation_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id    TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    nonce      BLOB NOT NULL,
    ct         BLOB NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Directory of support services (owned by the data team; synthetic data in the demo).
CREATE TABLE IF NOT EXISTS services (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    kind      TEXT NOT NULL CHECK (kind IN
              ('hotline','legal_aid','counselling','shelter','one_stop_centre','health')),
    region    TEXT,
    phone     TEXT,
    languages TEXT                                     -- e.g. 'en,am,om'
);

CREATE TABLE IF NOT EXISTS referrals (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id    TEXT REFERENCES cases(id) ON DELETE CASCADE,
    ticket     TEXT REFERENCES l2_requests(ticket) ON DELETE CASCADE,
    service_id TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'sent'
               CHECK (status IN ('sent','accepted','completed','declined')),
    day        TEXT NOT NULL DEFAULT (date('now')),
    status_day TEXT NOT NULL DEFAULT (date('now')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK ((case_id IS NOT NULL AND ticket IS NULL) OR
           (case_id IS NULL AND ticket IS NOT NULL))
);

-- Tamper-evident audit log: each row's hash covers the previous row's hash.
-- Never stores report content.
CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT NOT NULL,
    actor      TEXT NOT NULL,                          -- 'anonymous', 'survivor' or a username
    action     TEXT NOT NULL,
    case_id    TEXT,
    prev_hash  TEXT NOT NULL,
    entry_hash TEXT NOT NULL
);
