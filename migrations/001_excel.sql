BEGIN;
CREATE TYPE outcome AS ENUM ('MATCH','REVIEW','MISMATCH','MISSING','NOT_FOUND');
CREATE TABLE jobs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  label text NOT NULL CHECK (length(trim(label)) BETWEEN 1 AND 80),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE runs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id bigint NOT NULL REFERENCES jobs,
  created_at timestamptz NOT NULL DEFAULT now(),
  rules_version text NOT NULL,
  manifest jsonb NOT NULL,
  warnings jsonb NOT NULL
);
CREATE INDEX history ON runs(job_id,id DESC);

-- A run owns its complete reference snapshot. Preserve competing sources.
CREATE TABLE d365_lines (
  run_id bigint NOT NULL REFERENCES runs,
  po text NOT NULL CHECK (po <> ''),
  line_no text NOT NULL CHECK (line_no <> ''),
  item text NOT NULL,
  sources jsonb NOT NULL CHECK (jsonb_array_length(sources)>0),
  conflicts text[] NOT NULL,
  PRIMARY KEY (run_id,po,line_no)
);
CREATE INDEX candidates ON d365_lines(run_id,po,item);
CREATE TABLE ecus_items (
  run_id bigint NOT NULL REFERENCES runs,
  sheet_no integer NOT NULL,
  row_no integer NOT NULL,
  part text NOT NULL,
  source jsonb NOT NULL,
  PRIMARY KEY (run_id,sheet_no,row_no)
);
CREATE INDEX parts ON ecus_items(run_id,part);
CREATE TABLE document_lines (
  run_id bigint NOT NULL REFERENCES runs,
  sheet_no integer NOT NULL,
  row_no integer NOT NULL,
  kind text NOT NULL CHECK (kind IN ('invoice','packing')),
  po text NOT NULL,
  item text NOT NULL,
  qty numeric,
  unit text NOT NULL,
  unit_price numeric,
  amount numeric,
  source jsonb NOT NULL,
  PRIMARY KEY (run_id,sheet_no,row_no),
  UNIQUE (run_id,sheet_no,row_no,kind)
);
CREATE TABLE results (
  run_id bigint NOT NULL,
  sheet_no integer NOT NULL,
  row_no integer NOT NULL,
  kind text GENERATED ALWAYS AS ('invoice'::text) STORED,
  selected_po text,
  selected_line text,
  status outcome NOT NULL,
  checks jsonb NOT NULL,
  evidence jsonb NOT NULL,
  PRIMARY KEY (run_id,sheet_no,row_no),
  FOREIGN KEY (run_id,sheet_no,row_no,kind) REFERENCES document_lines(run_id,sheet_no,row_no,kind),
  CHECK ((selected_po IS NULL) = (selected_line IS NULL)),
  FOREIGN KEY (run_id,selected_po,selected_line) REFERENCES d365_lines,
  UNIQUE(run_id,selected_po,selected_line)
);
CREATE INDEX by_status ON results(run_id,status);
CREATE TABLE reviews (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id bigint NOT NULL,
  sheet_no integer NOT NULL,
  row_no integer NOT NULL,
  actor text NOT NULL CHECK (length(trim(actor)) BETWEEN 1 AND 80),
  decision text NOT NULL CHECK (decision IN ('CONFIRM','REOPEN')),
  note text NOT NULL CHECK (length(trim(note)) BETWEEN 1 AND 500),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (run_id,sheet_no,row_no) REFERENCES results
);
CREATE INDEX review_history ON reviews(run_id,sheet_no,row_no,id);
COMMIT;
