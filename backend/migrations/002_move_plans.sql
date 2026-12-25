BEGIN;
CREATE TABLE IF NOT EXISTS move_plans (
    move_session_id UUID PRIMARY KEY REFERENCES move_sessions(id) ON DELETE CASCADE,
    source_space_id UUID REFERENCES spaces(id) ON DELETE SET NULL,
    target_space_id UUID REFERENCES spaces(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS move_photo_jobs (
    registration_job_id UUID PRIMARY KEY REFERENCES registration_jobs(id) ON DELETE CASCADE,
    move_session_id UUID NOT NULL REFERENCES move_sessions(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_move_photo_jobs_move_session_id ON move_photo_jobs (move_session_id);
COMMIT;
