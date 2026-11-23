import { defineConfig } from 'vitest/config';
import path from 'path';

export default defineConfig({
  test: {
    environment: 'jsdom', // pure-logic + D1 mini-DOM tests (jsdom e deja în node_modules, transitive)
    include: [
            'src/utils/**/*.test.js',
    ],
    globals: false,
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
});