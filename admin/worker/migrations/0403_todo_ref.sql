-- Typed references from any task (todo, case, item) to something outside the store.
CREATE TABLE todo_ref (
  id TEXT PRIMARY KEY NOT NULL,
  -- detail: optional extra, e.g. 'sha=<merge sha>' on a pr ref; never part of a lookup
  task_id TEXT NOT NULL REFERENCES todo_task(id),
  kind TEXT NOT NULL CHECK (kind IN ('case','mail','event','pr','url','brain','source')),
  value TEXT NOT NULL CHECK (length(value) BETWEEN 1 AND 500 AND value NOT GLOB '*[ 	]*'),
  detail TEXT CHECK (detail IS NULL OR length(detail) <= 200),
  created_by TEXT NOT NULL REFERENCES todo_principal(id),
  created_at TEXT NOT NULL,
  removed_at TEXT                                   -- never deleted
);
CREATE UNIQUE INDEX todo_ref_live ON todo_ref(task_id, kind, value) WHERE removed_at IS NULL;
CREATE INDEX todo_ref_lookup ON todo_ref(kind, value) WHERE removed_at IS NULL;
-- An outside item is imported once per creating principal. One D1 is one Admin instance with no
-- tenant column, so the namespace is the creator, mirroring UNIQUE(created_by, idem_key).
-- Nobody can reserve or probe another principal's source.
CREATE UNIQUE INDEX todo_ref_source ON todo_ref(created_by, value) WHERE kind = 'source' AND removed_at IS NULL;
