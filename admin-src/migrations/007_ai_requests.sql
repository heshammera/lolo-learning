-- Store only request IDs, actor and time; never store prompts or results.
CREATE TABLE IF NOT EXISTS lolo_cms_ai_requests (
 id UUID PRIMARY KEY,
 actor_id UUID REFERENCES lolo_admin_users(id) ON DELETE SET NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS lolo_cms_ai_requests_created_idx ON lolo_cms_ai_requests(created_at);
