import react from '@vitejs/plugin-react'
import path from 'path'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    host: true,
    port: 5173,
    // CLAUDE.md: „npm run dev → proxies /api to backend:8000" — proxy adăugat
    // (lipsea: cererile mergeau la serverul Vite și primeau 404 + CORS).
    proxy: {
      '/api': {
        target: 'http://localhost:8110',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8110',
        ws: true,
      },
      '/api/ws': {
        target: 'ws://localhost:8110',
        ws: true,
      },
    },
  },
  // Build optimizations
  build: {
    // Increase chunk size warning limit (our app is larger)
    chunkSizeWarningLimit: 1000,
    // Optimize rollup
    rollupOptions: {
      output: {
        // Manual chunks for better caching
        manualChunks: {
          // Vendor chunks - rarely change
          'vendor-react': ['react', 'react-dom', 'react-router-dom'],
          'vendor-query': ['@tanstack/react-query'],
          'vendor-msal': ['@azure/msal-react'],
        },
      },
    },
    // Enable source maps for debugging (required for Sentry error tracking)
    sourcemap: process.env.VITE_SENTRY_DSN ? true : false,
    // Use esbuild for minification (faster than terser, included in Vite)
    minify: 'esbuild',
    // esbuild options
    target: 'es2020',
  },
});