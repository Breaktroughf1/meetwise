-- Migration 20261122000020: Meeting templates & recurring series continuity

ALTER TABLE meetings 
  ADD COLUMN IF NOT EXISTS template text DEFAULT 'general',
  ADD COLUMN IF NOT EXISTS series_id uuid DEFAULT NULL;

CREATE INDEX IF NOT EXISTS idx_meetings_series_id ON meetings(series_id) WHERE series_id IS NOT NULL;
