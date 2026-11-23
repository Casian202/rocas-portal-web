import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { viteSingleFile } from 'vite-plugin-singlefile'
import path from 'path'
import { fileURLToPath } from 'url'

const ROOT = path.dirname(fileURLToPath(import.meta.url))

// Build single-file (demo.html) DOAR pentru livrarea link — config separat, nu atinge vite.config.js
export default defineConfig({
  base: './',
  plugins: [react(), viteSingleFile()],
  resolve: { alias: { '@': path.resolve(ROOT, 'src') } },
  build: { outDir: 'dist-demo', assetsInlineLimit: 100000000, cssCodeSplit: false, chunkSizeWarningLimit: 5000, emptyOutDir: true },
})
