import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'node:path'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test-setup.ts',
    // testTimeout kept above src/test-setup.ts's asyncUtilTimeout (RTL's findBy*/waitFor budget), so a
    // genuinely stuck test is still reported by RTL's own timeout, not killed by this one first.
    testTimeout: 10000,
    // Default maxWorkers (available cores minus one) spawns one jsdom environment per file in
    // parallel; with 9 files that CPU/memory contention was the real cause of an intermittent
    // findByText timeout in DashboardSetupHistory.test.tsx (reproduced locally, ~1 in 10 full-suite
    // runs, see CI run 48463301653) -- not something a longer async timeout alone reliably fixes under
    // enough contention. Capping workers (vitest's own suggestion in its perf hints) removes the
    // contention at its source instead of just giving each flaky wait more real time.
    maxWorkers: 2,
  },
})
