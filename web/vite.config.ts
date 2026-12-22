import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // e2e/ belongs to Playwright, not Vitest.
  test: { include: ['src/**/*.test.{ts,tsx}'] },
})
