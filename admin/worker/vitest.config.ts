import { defineConfig } from 'vitest/config';
export default defineConfig({
  test: { include: ['__tests__/**/*.test.ts'], environment: 'node', globalSetup: ['./__tests__/global-tmp-setup.ts'] },
});
