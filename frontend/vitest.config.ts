import { defineConfig } from 'vitest/config';
import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  test: {
    include: ['tests/unit/**/*.test.ts', 'tests/unit/**/*.test.tsx'],
    environment: 'node',
    maxWorkers: 2,
    coverage: {
      provider: 'v8',
      include: ['app/**/*.ts', 'components/**/*.tsx', 'lib/**/*.ts'],
      reporter: ['text', ['lcov', { projectRoot: fileURLToPath(new URL('..', import.meta.url)) }], 'json-summary'],
      reportsDirectory: 'coverage',
    },
  },
});
