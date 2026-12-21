// Builds qsp-ui-bundle.json + qsp-dataset-full.json from ../metrics and uploads whichever changed
// to an Azure Blob container with the Azure CLI (`az login` first; no keys or SAS tokens involved).
//
// Usage: node scripts/publish-data.mjs [--dry-run] [--force] [--account <name>] [--container <name>]
//   --dry-run   build and show what would be uploaded; makes no Azure calls
//   --force     upload even when the blob already has the same content
// Env: QSP_DATA_STORAGE_ACCOUNT (required unless --dry-run), QSP_DATA_CONTAINER (default: data)
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildToDir, describe } from './build-data-bundles.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const CACHE_CONTROL = 'public, max-age=60';
const CONTENT_TYPE = 'application/json';

const args = process.argv.slice(2);
const has = (f) => args.includes(`--${f}`);
/**
 * Reads `--flag value` from argv, falling back to an env var / default.
 */
const opt = (f, fallback) => {
  const i = args.indexOf(`--${f}`);
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback;
};

const dryRun = has('dry-run');
const force = has('force');
const account = opt('account', process.env.QSP_DATA_STORAGE_ACCOUNT);
const container = opt('container', process.env.QSP_DATA_CONTAINER ?? 'data');

if (!dryRun && !account) {
  console.error('Set QSP_DATA_STORAGE_ACCOUNT (or pass --account <name>), or use --dry-run.');
  process.exit(2);
}

/**
 * Runs the Azure CLI without a shell; returns stdout, or null when the command fails.
 */
function az(cmdArgs) {
  try {
    return execFileSync('az', cmdArgs, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
  } catch (e) {
    if (e.code === 'ENOENT') {
      console.error('Azure CLI (az) not found on PATH.');
      process.exit(2);
    }
    return { failed: true, stderr: String(e.stderr ?? e.message) };
  }
}

/**
 * The blob's recorded content hash + cache-control, or null when it does not exist yet.
 */
function remoteState(name) {
  const out = az([
    'storage',
    'blob',
    'show',
    '--auth-mode',
    'login',
    '--account-name',
    account,
    '--container-name',
    container,
    '--name',
    name,
    '--query',
    '{sha256:metadata.sha256, cacheControl:properties.contentSettings.cacheControl}',
    '-o',
    'json',
  ]);
  if (typeof out !== 'string') {
    if (/BlobNotFound|ResourceNotFound|does not exist/i.test(out.stderr)) return null;
    throw new Error(`az storage blob show ${name} failed:\n${out.stderr}`);
  }
  return JSON.parse(out);
}

const files = buildToDir(resolve(here, '..', '..', 'metrics'), resolve(here, '..', '.data-out'));
let uploaded = 0;
for (const f of files) {
  const buf = Buffer.from(f.text);
  const sha256 = createHash('sha256').update(buf).digest('hex');
  const md5 = createHash('md5').update(buf).digest('base64');
  console.info(describe(f.name, f.text));
  if (dryRun) {
    console.info(
      `  [dry-run] would compare sha256 ${sha256.slice(0, 16)}… with the blob and upload if it differs`,
    );
    continue;
  }
  const remote = remoteState(f.name);
  if (!force && remote && remote.sha256 === sha256 && remote.cacheControl === CACHE_CONTROL) {
    console.info('  unchanged, skipped');
    continue;
  }
  const res = az([
    'storage',
    'blob',
    'upload',
    '--auth-mode',
    'login',
    '--account-name',
    account,
    '--container-name',
    container,
    '--name',
    f.name,
    '--file',
    f.path,
    '--overwrite',
    '--content-type',
    CONTENT_TYPE,
    '--content-cache-control',
    CACHE_CONTROL,
    '--content-md5',
    md5,
    '--metadata',
    `sha256=${sha256}`,
    '-o',
    'none',
  ]);
  if (typeof res !== 'string') throw new Error(`upload of ${f.name} failed:\n${res.stderr}`);
  console.info('  uploaded');
  uploaded++;
}
console.info(
  dryRun
    ? 'dry run: nothing uploaded.'
    : `done: ${uploaded} uploaded, ${files.length - uploaded} unchanged. Site build setting: VITE_DATA_BASE_URL=https://${account}.blob.core.windows.net/${container}`,
);
