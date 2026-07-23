import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Fixed port — 5173 is taken by another local project. Must match
    // the CORS origin allowed in backend/app/main.py.
    port: 5190,
    strictPort: true,
  },
})
