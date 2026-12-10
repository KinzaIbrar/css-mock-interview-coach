import '@testing-library/jest-dom/vitest'
import { configure } from '@testing-library/react'

// jsdom has no canvas: WebGL detection must see "unsupported" without console noise.
HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext

// RTL's findBy*/waitFor default to a 1000ms timeout, tuned for a dev machine. On a slower/shared CI
// runner (or even locally on a cold run with vitest's default per-file worker isolation: 9 jsdom
// environments spawned in parallel) that is sometimes too tight even for a query that resolves in
// milliseconds when run alone (seen in CI run 48463301653, and reproduced locally once in ~6 cold
// full-suite runs: DashboardSetupHistory.test.tsx timed out waiting for a render). No test relies on a
// findBy*/waitFor call timing out, so this only gives a loaded CI/cold-worker run more real time to
// reach the same assertion -- it changes no expectation. See vite.config.ts's matching `testTimeout`
// (kept comfortably above this, so a genuine failure still gets reported, not silently killed by
// vitest's own per-test timeout first).
configure({ asyncUtilTimeout: 5000 })
