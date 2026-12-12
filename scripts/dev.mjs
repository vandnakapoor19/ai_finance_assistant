// Start from either the repository root or src/web_app. No extra npm dependencies.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const root = fileURLToPath(new URL('../', import.meta.url));
const web = path.join(root, 'src', 'web_app');
const python = path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const vite = path.join(web, 'node_modules', 'vite', 'bin', 'vite.js');
const children = new Set();
let stopping = false;

function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of children) child.kill();
  process.stdin.destroy();
}

function launch(command, args, cwd, label) {
  const child = spawn(command, args, { cwd, stdio: ['ignore', 'inherit', 'inherit'], windowsHide: true });
  children.add(child);
  child.on('error', error => {
    console.error(label + ' could not start: ' + error.message);
    stop(1);
  });
  child.on('exit', code => {
    children.delete(child);
    if (!stopping) {
      console.error(label + ' stopped. Stopping the development servers.');
      stop(code || 1);
    }
  });
  return child;
}

async function health() {
  try {
    const response = await fetch('http://127.0.0.1:8000/api/health', { signal: AbortSignal.timeout(1000) });
    if (!response.ok) return false;
    const body = await response.json();
    return body.status === 'ok' && body.message === 'Finnie backend is running';
  } catch { return false; }
}

async function main() {
  if (!existsSync(vite)) throw new Error('Frontend dependencies missing. Run: npm --prefix src/web_app ci');
  if (await health()) {
    console.log('Using the existing Finnie backend on http://127.0.0.1:8000');
  } else {
    if (!existsSync(python)) throw new Error('Project virtual environment missing. Create .venv and install requirements.txt first.');
    console.log('Starting FastAPI on http://127.0.0.1:8000 ...');
    const backend = launch(python, ['-m', 'uvicorn', 'src.core.main:app', '--host', '127.0.0.1', '--port', '8000'], root, 'FastAPI');
    const deadline = Date.now() + 30000;
    while (!stopping && Date.now() < deadline) {
      if (await health()) break;
      if (backend.exitCode !== null) throw new Error('FastAPI exited during startup. See its error above.');
      await delay(300);
    }
    if (stopping) return;
    if (!await health()) throw new Error('FastAPI did not become ready on port 8000 within 30 seconds.');
  }
  if (stopping) return;
  console.log('Backend ready. Starting Vite. Keep this terminal open; Ctrl+C stops servers started here.');
  console.log('Restart this command after changing Python files. Vite reloads frontend edits automatically.');
  launch(process.execPath, [vite, ...process.argv.slice(2)], web, 'Vite');
}

process.on('SIGINT', () => stop());
process.on('SIGTERM', () => stop());
process.stdin.setEncoding('utf8');
process.stdin.on('data', text => { if (text.trim() === 'quit') stop(); });
main().catch(error => { console.error(error.message); stop(1); });
