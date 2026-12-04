import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const ROOT_DIR = path.dirname(__filename);
const PRIMARY_WORKSPACE = 'C:\\Users\\Ansh\\OneDrive\\Desktop\\shopkeeper_helper';

const BACKEND_DIR = fs.existsSync(path.join(ROOT_DIR, 'backend', 'app', 'main.py'))
  ? path.join(ROOT_DIR, 'backend')
  : path.join(PRIMARY_WORKSPACE, 'backend');

const FRONTEND_DIR = fs.existsSync(path.join(ROOT_DIR, 'frontend', 'node_modules', 'vite', 'bin', 'vite.js'))
  ? path.join(ROOT_DIR, 'frontend')
  : path.join(PRIMARY_WORKSPACE, 'frontend');

function readPyvenvHome(venvDir) {
  const cfgPath = path.join(venvDir, 'pyvenv.cfg');
  if (!fs.existsSync(cfgPath)) return null;
  try {
    const content = fs.readFileSync(cfgPath, 'utf8');
    const match = content.match(/^\s*home\s*=\s*(.+)\s*$/m);
    return match ? match[1].trim() : null;
  } catch {
    return null;
  }
}

function buildBackendEnv(venvDir) {
  const sitePackages = path.join(venvDir, 'Lib', 'site-packages');
  const pythonPaths = [BACKEND_DIR];
  if (fs.existsSync(sitePackages)) {
    pythonPaths.push(sitePackages);
  }
  if (process.env.PYTHONPATH) {
    pythonPaths.push(process.env.PYTHONPATH);
  }
  return {
    ...process.env,
    VIRTUAL_ENV: venvDir,
    PYTHONPATH: pythonPaths.join(path.delimiter),
  };
}

function canRunPython(candidate, env) {
  try {
    const res = spawnSync(candidate, ['-c', 'import uvicorn, fastapi'], {
      cwd: BACKEND_DIR,
      env,
      stdio: 'ignore',
      timeout: 8000,
    });
    return !res.error && res.status === 0;
  } catch {
    return false;
  }
}

function resolvePythonRuntime() {
  const venvDirs = [
    path.join(BACKEND_DIR, '.venv'),
    path.join(PRIMARY_WORKSPACE, 'backend', '.venv'),
  ].filter((dir, idx, arr) => fs.existsSync(dir) && arr.indexOf(dir) === idx);

  const activeVenvDir = venvDirs[0] || path.join(BACKEND_DIR, '.venv');
  const backendEnv = buildBackendEnv(activeVenvDir);

  const candidates = [];
  for (const venvDir of venvDirs) {
    candidates.push(path.join(venvDir, 'Scripts', 'python.exe'));
    candidates.push(path.join(venvDir, 'bin', 'python'));
    const pyvenvHome = readPyvenvHome(venvDir);
    if (pyvenvHome) {
      candidates.push(path.join(pyvenvHome, 'python.exe'));
      candidates.push(path.join(pyvenvHome, 'python'));
    }
  }

  candidates.push(
    path.join(process.env.APPDATA || '', 'uv', 'python', 'cpython-3.13-windows-x86_64-none', 'python.exe'),
    'python',
    'python3'
  );

  const seen = new Set();
  for (const candidate of candidates) {
    if (!candidate || seen.has(candidate)) continue;
    seen.add(candidate);
    const isCommandName = !candidate.includes(path.sep) && !candidate.includes('/');
    if (!isCommandName && !fs.existsSync(candidate)) continue;
    if (canRunPython(candidate, backendEnv)) {
      return { pythonExe: candidate, env: backendEnv };
    }
  }

  throw new Error(
    'No runnable Python interpreter with FastAPI/Uvicorn was found. ' +
    'Windows Application Control may have blocked backend\\.venv\\Scripts\\python.exe; ' +
    'ensure base Python is installed and dependencies exist in backend\\.venv.'
  );
}

function resolveViteScript() {
  const candidates = [
    path.join(FRONTEND_DIR, 'node_modules', 'vite', 'bin', 'vite.js'),
    path.join(PRIMARY_WORKSPACE, 'frontend', 'node_modules', 'vite', 'bin', 'vite.js'),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  return path.join(FRONTEND_DIR, 'node_modules', 'vite', 'bin', 'vite.js');
}

function checkPortAlive(port, checkPath = '/') {
  return new Promise((resolve) => {
    const req = http.get(
      { hostname: '127.0.0.1', port, path: checkPath, timeout: 1500 },
      (res) => {
        res.resume();
        resolve(true);
      }
    );
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

function checkBackendVersion(port = 8000) {
  return new Promise((resolve) => {
    const req = http.get(
      { hostname: '127.0.0.1', port, path: '/health', timeout: 1500 },
      (res) => {
        let body = '';
        res.on('data', (c) => { body += c; });
        res.on('end', () => {
          try {
            const data = JSON.parse(body);
            resolve({ alive: true, nlpVersion: data?.nlp_version || null });
          } catch {
            resolve({ alive: true, nlpVersion: null });
          }
        });
      }
    );
    req.on('error', () => resolve({ alive: false, nlpVersion: null }));
    req.on('timeout', () => {
      req.destroy();
      resolve({ alive: false, nlpVersion: null });
    });
  });
}

async function main() {
  console.log('\n======================================================');
  console.log('  DukaanSathi AI — Full-Stack Application Launcher');
  console.log('  "Bolkar hisaab, bina rukawat dukaan."');
  console.log('======================================================\n');

  const viteJs = resolveViteScript();
  const children = [];

  // 1. Check / Start Backend on port 8000
  const backendStatus = await checkBackendVersion(8000);
  const backendAlive = backendStatus.alive;
  if (backendAlive) {
    console.log('✓ Backend API is already running at:  http://127.0.0.1:8000');
    if (backendStatus.nlpVersion !== '2026-11-29-deduction-v2') {
      console.warn(
        '\n⚠ WARNING: Port 8000 is running an OLD backend process without the latest fixes!\n' +
        '  Stop the existing process on port 8000 and re-run this launcher so deductions & WhatsApp PDF work cleanly.\n'
      );
    }
  } else {
    const { pythonExe, env: backendEnv } = resolvePythonRuntime();
    console.log(`→ Starting FastAPI Backend Server on http://127.0.0.1:8000 ...`);
    console.log(`  Using Python: ${pythonExe}`);
    const backendProc = spawn(
      pythonExe,
      ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000', '--reload', '--reload-dir', 'app'],
      { cwd: BACKEND_DIR, env: backendEnv, stdio: 'inherit' }
    );
    backendProc.on('error', (err) => {
      console.error('Failed to start Backend process:', err.message);
    });
    children.push(backendProc);
  }

  // 2. Check / Start Frontend on port 5173
  const frontendAlive = await checkPortAlive(5173, '/');
  if (frontendAlive) {
    console.log('✓ Frontend App is already running at: http://localhost:5173');
  } else {
    console.log('→ Starting Vite Frontend Server on http://localhost:5173 ...');
    const frontendProc = spawn(
      process.execPath,
      [viteJs, '--host', '0.0.0.0', '--port', '5173'],
      { cwd: FRONTEND_DIR, stdio: 'inherit' }
    );
    frontendProc.on('error', (err) => {
      console.error('Failed to start Frontend process:', err.message);
    });
    children.push(frontendProc);
  }

  if (children.length === 0) {
    console.log('\nBoth Backend (port 8000) and Frontend (port 5173) are active and ready!');
    console.log('Open your browser to: http://localhost:5173\n');
    return;
  }

  process.on('SIGINT', () => {
    for (const child of children) {
      try {
        child.kill();
      } catch {
        // ignore
      }
    }
    process.exit(0);
  });
}

main().catch((err) => {
  console.error('Launcher error:', err);
  process.exit(1);
});
