-- A claim-next lease must be confirmed before the worker starts execution.
ALTER TABLE worker_leases ADD COLUMN claim_pending INTEGER NOT NULL DEFAULT 0;

-- Remember claim requests after their leases settle so a delayed replay cannot claim another task.
CREATE TABLE worker_claim_receipts (
    claim_hash TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE
);
