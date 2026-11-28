-- Control queries for the R02 batch quality pipeline.
-- Read-only; run against the SQLite store, e.g.:
--   sqlite3 data/demo_real.db < sql/control_queries.sql
--   (or use the Python runner: python scripts/run_control_queries.py --db data/demo_real.db)

-- 1. Batch ledger: one row per ingestion attempt, with the counting contract.
SELECT batch_id, source_file, data_origin, status, source_rows,
       accepted_new, corrected, duplicate_skipped, rejected, conflicted,
       counts_match AS ok
FROM v_batch_summary ORDER BY batch_id;

-- 2. Amount control: per batch and currency the disposition partition
--    must equal the parseable source total (reconciles = 1).
SELECT batch_id, currency, source_parseable_total, accepted_total, corrected_total,
       duplicate_total, conflicted_total, rejected_total, partition_total, reconciles AS ok
FROM v_reconciliation ORDER BY batch_id, currency;

-- 3. Lineage coverage: every source row must have exactly one disposition entry.
SELECT b.batch_id, b.source_rows,
       (SELECT COUNT(*) FROM lineage l WHERE l.batch_id = b.batch_id) AS lineage_rows,
       CASE WHEN b.source_rows = (SELECT COUNT(*) FROM lineage l WHERE l.batch_id = b.batch_id)
            THEN 1 ELSE 0 END AS ok
FROM batches b ORDER BY b.batch_id;

-- 4. Duplicate logical keys in the accepted table (must always be 0;
--    the unique index is the hard guarantee).
SELECT COUNT(*) AS duplicate_logical_keys FROM (
  SELECT logical_key FROM accepted_records
  GROUP BY logical_key HAVING COUNT(*) > 1
);

-- 5. Current accepted state: logical rows, amount, distinct batches.
SELECT COUNT(*) AS accepted_rows, COUNT(DISTINCT batch_id) AS contributing_batches,
       ROUND(SUM(signed_amount), 2) AS accepted_amount
FROM accepted_records;

-- 6. Conflicts awaiting human review.
SELECT COUNT(*) AS pending_conflicts FROM conflicted_records WHERE status = 'PENDING_REVIEW';

-- 7. Rejection reasons across all batches.
SELECT reason_codes, COUNT(*) AS rows FROM rejected_records
GROUP BY reason_codes ORDER BY rows DESC;

-- 8. Data quality flags on accepted rows (accepted-with-flag, not rejected).
SELECT flag, SUM(row_count) AS rows FROM quality_flags GROUP BY flag ORDER BY rows DESC;

-- 9. Correction audit trail in record_history.
SELECT change_type, COUNT(*) AS events FROM record_history
GROUP BY change_type ORDER BY events DESC;

-- 10. File fingerprints per batch (hash is lineage metadata, not the dedup key).
SELECT batch_id, source_file, substr(file_hash, 1, 16) || '...' AS sha256_prefix
FROM batches ORDER BY batch_id;
