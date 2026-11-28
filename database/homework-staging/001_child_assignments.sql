-- Apply explicitly to a disposable isolated homework staging database only.
-- Not part of main database bootstrap.
CREATE TABLE IF NOT EXISTS lolo_homework_child_assignments (
    child_id UUID NOT NULL REFERENCES lolo_children(id) ON DELETE CASCADE,
    assignment_id TEXT NOT NULL REFERENCES lolo_homework_assignments(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK(char_length(title) BETWEEN 1 AND 120),
    instructions TEXT NOT NULL CHECK(char_length(instructions) BETWEEN 1 AND 500),
    due_at TIMESTAMPTZ NOT NULL,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(child_id,assignment_id),
    CHECK(due_at>assigned_at)
);
REVOKE ALL ON lolo_homework_child_assignments FROM PUBLIC;
