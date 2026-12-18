import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const backendDir = resolve(here, '../../../backend');

function python(): string {
  if (process.env.E2E_PYTHON) return process.env.E2E_PYTHON;
  for (const p of ['.venv/bin/python', '.venv/Scripts/python.exe']) {
    if (existsSync(resolve(backendDir, p))) return resolve(backendDir, p);
  }
  return 'python';
}

function run(args: string[]): string {
  return execFileSync(python(), args, {
    cwd: backendDir,
    encoding: 'utf8',
    env: { ...process.env, DATABASE_URL: process.env.E2E_DATABASE_URL ?? 'sqlite:///./e2e.db', ENVIRONMENT: 'development' },
  });
}

/** One worker batch: outbox events, then work items. Called between journey steps. */
export function runWorkerOnce(times = 3): void {
  for (let i = 0; i < times; i += 1) run(['-m', 'app.workers.runner', '--once']);
}

/** Read-only query against the throwaway e2e database; returns rows as arrays. */
export function dbRows(sql: string, params: string[] = []): unknown[][] {
  const code = [
    'import json,os,sqlite3,sys',
    "u=os.environ['DATABASE_URL'].replace('sqlite:///','',1)",
    'c=sqlite3.connect(u)',
    'print(json.dumps([list(r) for r in c.execute(sys.argv[1], sys.argv[2:])]))',
  ].join('\n');
  return JSON.parse(run(['-c', code, sql, ...params]).trim().split('\n').pop() ?? '[]') as unknown[][];
}

export function freshSerial(): string {
  return `SAMPLE-SN-${Date.now().toString(36).toUpperCase().slice(-8)}`;
}
