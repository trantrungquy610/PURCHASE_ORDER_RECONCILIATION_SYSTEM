BEGIN;
CREATE TABLE IF NOT EXISTS item_labels (
 extraction_id bigint NOT NULL REFERENCES extractions,
 page_no integer NOT NULL CHECK(page_no>0),
 row_no integer NOT NULL CHECK(row_no>0),
 version integer NOT NULL CHECK(version>0),
 item text,
 actor text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(extraction_id,page_no,row_no,version)
);
COMMIT;
