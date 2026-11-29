-- Private temporary encrypted document upload; one upload per admin, no student data.
CREATE TABLE IF NOT EXISTS lolo_cms_source_uploads (
 id UUID PRIMARY KEY,
 actor_id UUID NOT NULL UNIQUE REFERENCES lolo_admin_users(id) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('pdf','docx')),
 expected_bytes INTEGER NOT NULL CHECK(expected_bytes BETWEEN 1 AND 10485760),
 expected_hash TEXT NOT NULL CHECK(expected_hash ~ '^[0-9a-f]{64}$'),
 expires_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS lolo_cms_source_chunks (
 upload_id UUID NOT NULL REFERENCES lolo_cms_source_uploads(id) ON DELETE CASCADE,
 part INTEGER NOT NULL CHECK(part BETWEEN 0 AND 9),
 data BYTEA NOT NULL CHECK(octet_length(data) <= 1400000),
 digest TEXT NOT NULL CHECK(digest ~ '^[0-9a-f]{64}$'),
 PRIMARY KEY(upload_id,part)
);
