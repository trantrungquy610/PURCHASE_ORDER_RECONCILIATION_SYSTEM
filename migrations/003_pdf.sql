BEGIN;
CREATE TABLE IF NOT EXISTS extractions (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 job_id bigint NOT NULL REFERENCES jobs,
 created_at timestamptz NOT NULL DEFAULT now(),
 actor text NOT NULL,
 original jsonb NOT NULL,
 working jsonb NOT NULL,
 revision integer NOT NULL DEFAULT 0,
 run_id bigint UNIQUE REFERENCES runs,
 confirmed_at timestamptz,
 confirmed_by text
);
CREATE INDEX IF NOT EXISTS job_extractions ON extractions(job_id,id DESC);
CREATE TABLE IF NOT EXISTS extraction_pages (
 extraction_id bigint NOT NULL REFERENCES extractions,
 page_no integer NOT NULL CHECK(page_no>0),
 preview bytea NOT NULL,
 PRIMARY KEY(extraction_id,page_no)
);
CREATE TABLE IF NOT EXISTS extraction_edits (
 extraction_id bigint NOT NULL REFERENCES extractions,
 revision integer NOT NULL,
 actor text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 note text NOT NULL,
 changes jsonb NOT NULL,
 PRIMARY KEY(extraction_id,revision)
);
COMMIT;
