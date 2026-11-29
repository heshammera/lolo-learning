-- Apply only to dedicated synthetic homework DB after 001 and 002.
-- Grants are provisioned/revoked by trusted operators after verifying teacher identity in separate admin DB.
CREATE TABLE IF NOT EXISTS lolo_homework_author_grants (
 child_id UUID NOT NULL REFERENCES lolo_children(id) ON DELETE CASCADE,
 reviewer_id UUID NOT NULL,
 PRIMARY KEY(child_id,reviewer_id)
);
CREATE TABLE IF NOT EXISTS lolo_homework_authored_quizzes (
 assignment_id TEXT PRIMARY KEY REFERENCES lolo_homework_quizzes(assignment_id) ON DELETE CASCADE,
 reviewer_id UUID NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
REVOKE ALL ON lolo_homework_author_grants,lolo_homework_authored_quizzes FROM PUBLIC;
