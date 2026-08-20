import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Phase 0: minimal configuration establishing the frontend boundary.
// Graph visualization and the API proxy arrive with Phase 9.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
})
