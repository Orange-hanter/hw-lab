import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const defaultRoot = new URL('..', import.meta.url);
const allowedRoots = ['docs', 'assets'];

const toRootPath = (workspaceRoot) => (
  path.resolve(workspaceRoot instanceof URL ? fileURLToPath(workspaceRoot) : workspaceRoot)
);

const toRelativePath = (filePath, workspaceRoot) => (
  path.relative(toRootPath(workspaceRoot), filePath).split(path.sep).join('/')
);

export const getContentType = (filePath) => {
  const extension = path.extname(filePath).toLowerCase();
  const types = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.mjs': 'text/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.svg': 'image/svg+xml; charset=utf-8',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
  };

  return types[extension] ?? 'application/octet-stream';
};

export const resolveRequestPath = (requestUrl, workspaceRoot = defaultRoot) => {
  const parsed = new URL(requestUrl, 'http://localhost');
  let pathname = decodeURIComponent(parsed.pathname);
  if (pathname === '/') pathname = '/docs/index.html';
  if (pathname.endsWith('/')) pathname += 'index.html';

  const cleanRelative = path.normalize(pathname.replace(/^\/+/, ''));
  if (cleanRelative.startsWith('..') || path.isAbsolute(cleanRelative)) return null;

  const [topLevel] = cleanRelative.split(path.sep);
  if (!allowedRoots.includes(topLevel)) return null;

  const rootPath = toRootPath(workspaceRoot);
  const filePath = path.resolve(rootPath, cleanRelative);
  if (!filePath.startsWith(rootPath + path.sep)) return null;

  return {
    filePath,
    relativePath: toRelativePath(filePath, workspaceRoot),
  };
};

export const createDocsServer = ({ workspaceRoot = defaultRoot } = {}) => http.createServer((request, response) => {
  const resolved = resolveRequestPath(request.url ?? '/', workspaceRoot);
  if (!resolved || !fs.existsSync(resolved.filePath) || !fs.statSync(resolved.filePath).isFile()) {
    response.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' });
    response.end('Not found');
    return;
  }

  response.writeHead(200, {
    'content-type': getContentType(resolved.filePath),
    'cache-control': 'no-store',
  });
  fs.createReadStream(resolved.filePath).pipe(response);
});

export const startDocsServer = ({ port = 4173, host = '127.0.0.1', workspaceRoot = defaultRoot } = {}) => {
  const server = createDocsServer({ workspaceRoot });
  server.listen(port, host, () => {
    console.log(`RoboArm docs: http://${host}:${port}/docs/index.html`);
  });
  return server;
};

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const portArg = process.argv.find((arg) => arg.startsWith('--port='));
  const port = portArg ? Number(portArg.slice('--port='.length)) : 4173;
  startDocsServer({ port });
}
