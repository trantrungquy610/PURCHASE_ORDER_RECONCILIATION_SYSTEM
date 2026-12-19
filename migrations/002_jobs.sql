BEGIN;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS vendor text NOT NULL DEFAULT '';
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS declared_pos text[] NOT NULL DEFAULT '{}';

CREATE OR REPLACE VIEW job_summary AS
WITH latest AS (
    SELECT DISTINCT ON (job_id) job_id,id,created_at
    FROM runs ORDER BY job_id,id DESC
), counts AS (
    SELECT x.run_id,
           count(*) AS lines,
           count(*) FILTER (WHERE x.status='MATCH') AS matched,
           count(*) FILTER (WHERE x.status='MISMATCH') AS mismatched,
           count(*) FILTER (WHERE x.status IN ('MISSING','NOT_FOUND')) AS missing,
           count(*) FILTER (WHERE x.status='REVIEW') AS uncertain,
           count(*) FILTER (WHERE x.status<>'MATCH' AND v.decision IS DISTINCT FROM 'CONFIRM') AS pending,
           array_agg(DISTINCT d.po ORDER BY d.po) FILTER (WHERE d.po<>'') AS detected_pos
      FROM latest l JOIN results x ON x.run_id=l.id
      JOIN document_lines d USING(run_id,sheet_no,row_no)
      LEFT JOIN LATERAL (
        SELECT decision FROM reviews
         WHERE (run_id,sheet_no,row_no)=(x.run_id,x.sheet_no,x.row_no)
         ORDER BY id DESC LIMIT 1
      ) v ON true
     GROUP BY x.run_id
)
SELECT j.id,j.label,j.vendor,j.declared_pos,j.created_at,
       l.id AS run_id,l.created_at AS processed_at,
       coalesce(c.detected_pos,'{}') AS detected_pos,
       coalesce(lines,0) AS lines, coalesce(matched,0) AS matched,
       coalesce(mismatched,0) AS mismatched, coalesce(missing,0) AS missing,
       coalesce(uncertain,0) AS uncertain, coalesce(pending,0) AS pending,
       CASE WHEN l.id IS NULL THEN 'DRAFT'
            WHEN pending>0 THEN 'REVIEW' ELSE 'DONE' END AS status
FROM jobs j LEFT JOIN latest l ON j.id=l.job_id LEFT JOIN counts c ON c.run_id=l.id;
COMMIT;
