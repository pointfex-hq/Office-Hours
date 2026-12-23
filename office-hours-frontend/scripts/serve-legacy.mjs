import { spawn } from 'node:child_process';
import { cp, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const preview = path.join(root, '.legacy-preview');
const assets = ['index.html', 'src/api', 'src/assets', 'src/css', 'src/js'];

await mkdir(preview, { recursive: true });
await Promise.all(assets.map((asset) => cp(path.join(root, asset), path.join(preview, asset), { recursive: true })));

const server = spawn(process.execPath, [
  path.join(root, 'node_modules/serve/build/main.js'),
  preview,
  '-c', path.join(root, 'serve.legacy.json'),
  '-l', 'tcp://127.0.0.1:4173',
  '--no-port-switching',
], { stdio: 'inherit' });
server.on('exit', (code) => { process.exitCode = code ?? 1; });
