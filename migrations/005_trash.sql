BEGIN;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS deleted_at timestamptz;
ALTER TABLE extractions ADD COLUMN IF NOT EXISTS deleted_at timestamptz
    CHECK (deleted_at IS NULL OR run_id IS NULL);

CREATE TABLE IF NOT EXISTS trash_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id bigint NOT NULL REFERENCES jobs,
    extraction_id bigint REFERENCES extractions,
    action text NOT NULL CHECK (action IN ('DELETE','RESTORE')),
    actor text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE VIEW active_runs AS
SELECT r.* FROM runs r JOIN jobs j ON j.id=r.job_id WHERE j.deleted_at IS NULL;

CREATE OR REPLACE VIEW active_extractions AS
SELECT e.* FROM extractions e JOIN jobs j ON j.id=e.job_id
WHERE j.deleted_at IS NULL AND e.deleted_at IS NULL;
COMMIT;
