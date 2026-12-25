-- Additive migration. Also registered in Base.metadata for fresh development databases.
-- Apply with psql -v ON_ERROR_STOP=1 -f migrations/001_space_maps.sql.
BEGIN;
CREATE TABLE IF NOT EXISTS space_maps (
    space_id UUID PRIMARY KEY REFERENCES spaces(id) ON DELETE CASCADE,
    household_id UUID NOT NULL REFERENCES households(id),
    placements JSONB NOT NULL,
    version INTEGER NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_space_maps_household_id ON space_maps (household_id);
COMMIT;
