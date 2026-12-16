// Átadás után érkező, elavult fence-szel küldött eredmény: nem hat, de az auditban látszik.
// Egy műveletről legfeljebb egy bejegyzés, csak érvényes műveleti azonosítóval, és
// incidensenként óránként legfeljebb STALE_PER_HOUR különböző műveletről (a naplót nem lehet elárasztani).
import { OP_RE } from './exec-auth';
import { iso } from './types';

export const STALE_PER_HOUR = 20;

export async function auditStaleResult(db: D1Database, incident: string, op: string, at: Date) {
  if (!OP_RE.test(op)) return;
  const hourAgo = iso(new Date(at.getTime() - 3600000));
  await db.prepare(`INSERT INTO flotta_incident_event (incident_id, at, kind, body)
      SELECT ?1, ?2, 'stale_result', ?3
      WHERE NOT EXISTS (SELECT 1 FROM flotta_incident_event WHERE incident_id = ?1 AND kind = 'stale_result' AND json_extract(body, '$.op') = ?4)
        AND (SELECT count(*) FROM flotta_incident_event WHERE incident_id = ?1 AND kind = 'stale_result' AND at > ?5) < ?6`)
    .bind(incident, iso(at), JSON.stringify({ op }), op, hourAgo, STALE_PER_HOUR).run().catch(() => undefined);
}
