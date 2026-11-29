-- Explicit isolated synthetic staging only; never main database bootstrap.
CREATE TABLE IF NOT EXISTS lolo_homework_notice_preferences (
 child_id UUID PRIMARY KEY REFERENCES lolo_children(id) ON DELETE CASCADE,
 assigned BOOLEAN NOT NULL DEFAULT false,
 deadline BOOLEAN NOT NULL DEFAULT false,
 result BOOLEAN NOT NULL DEFAULT false
);
REVOKE ALL ON lolo_homework_notice_preferences FROM PUBLIC;
