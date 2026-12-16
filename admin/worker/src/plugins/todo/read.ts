import type { Hono } from 'hono';
import { detail } from './store';
import { withProgress } from './progress';
import type { Task, TodoEnv } from './types';
import { caseDetail } from './case-fields';
import { requireVisible } from './visible';
import { taskQuery } from './task-query';
import { enrich, FEATURES } from './enrich';
import { detailWithTextAuthors } from './text-author';
export function registerRead(app: Hono<TodoEnv>) {
  app.get('/tasks', async c => {
    const q = await taskQuery(c);
    const { results } = await c.env.DB.prepare(`SELECT t.* FROM todo_task t WHERE ${q.sql} ORDER BY t.position,t.id`).bind(...q.args).all<Task>();
    const rows = await enrich(c, await withProgress(c, results));
    return c.json(rows, 200, { 'X-Total-Count': String(rows.length), 'X-Todo-Features': FEATURES });
  });
  app.get('/tasks/:id', async c => {
    await requireVisible(c, c.req.param('id'));
    return c.json(await caseDetail(c.env.DB, await detailWithTextAuthors(c.env.DB, await detail(c, c.req.param('id')))));
  });
}
