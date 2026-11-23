/**
 * Script pentru generarea informațiilor despre build
 * Se execută în timpul procesului de build pentru a crea un fișier cu metadate
 */

import { writeFileSync, mkdirSync, existsSync } from 'fs';
import { dirname, join } from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const buildInfo = {
  buildTime: new Date().toISOString(),
  buildTimestamp: Date.now(),
  version: process.env.npm_package_version || '0.0.0',
  nodeVersion: process.version,
  environment: process.env.NODE_ENV || 'production'
};

const distDir = join(__dirname, '..', 'dist');
const buildInfoPath = join(distDir, 'build-info.json');

// Creează directorul dist dacă nu există
if (!existsSync(distDir)) {
  mkdirSync(distDir, { recursive: true });
}

writeFileSync(buildInfoPath, JSON.stringify(buildInfo, null, 2));

console.log('✅ Build info generat:', buildInfo);
