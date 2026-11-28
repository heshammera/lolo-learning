-- Explicit disposable homework staging migration only; never main bootstrap.
CREATE TABLE IF NOT EXISTS lolo_homework_quizzes (
 assignment_id TEXT PRIMARY KEY REFERENCES lolo_homework_assignments(id) ON DELETE CASCADE,
 items JSONB NOT NULL CHECK(jsonb_typeof(items)='array' AND jsonb_array_length(items) BETWEEN 1 AND 10)
);
CREATE TABLE IF NOT EXISTS lolo_homework_quiz_results (
 child_id UUID NOT NULL,
 assignment_id TEXT NOT NULL REFERENCES lolo_homework_quizzes(assignment_id) ON DELETE CASCADE,
 result JSONB NOT NULL CHECK(jsonb_typeof(result)='object'),
 submitted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(child_id,assignment_id),
 FOREIGN KEY(child_id,assignment_id) REFERENCES lolo_homework_child_assignments(child_id,assignment_id) ON DELETE CASCADE
);
REVOKE ALL ON lolo_homework_quizzes,lolo_homework_quiz_results FROM PUBLIC;
