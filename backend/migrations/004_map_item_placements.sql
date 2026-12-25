ALTER TABLE space_maps ADD COLUMN IF NOT EXISTS item_placements JSONB NOT NULL DEFAULT '[]'::jsonb;
