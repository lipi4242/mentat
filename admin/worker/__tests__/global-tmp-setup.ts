// Global setup: every test process gets its own TMPDIR, removed when the run ends, so a test that
// forgets its mkdtemp folder (or a script it spawns) cannot fill the shared temp quota.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export default function setup(): () => void {
  const before = process.env.TMPDIR;
  const dir = mkdtempSync(join(before || tmpdir(), 'vitest-run-'));
  process.env.TMPDIR = dir;
  return () => {
    if (before === undefined) delete process.env.TMPDIR; else process.env.TMPDIR = before;
    try { rmSync(dir, { recursive: true, force: true }); } catch {
      execFileSync('chmod', ['-R', 'u+rwX', dir]); // an installed read-only tree
      rmSync(dir, { recursive: true, force: true });
    }
  };
}
