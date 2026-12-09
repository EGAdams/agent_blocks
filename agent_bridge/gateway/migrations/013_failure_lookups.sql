-- The failure alerts and /monitor/failures look up, for each failed task, the worker that last claimed it
-- (its audit 'claim' event) and the first later success of the same agent and operation for the same client.
-- Both were whole-table scans without these.

CREATE INDEX IF NOT EXISTS audit_events_task ON audit_events (task_id, action);
CREATE INDEX IF NOT EXISTS tasks_agent_operation ON tasks (agent, operation, state, updated_at);
