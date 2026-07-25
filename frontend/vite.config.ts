import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Fixed port — 5173 is taken by another local project.
    port: 5190,
    strictPort: true,
    // Mirrors what nginx does in the Docker image, so the frontend can use
    // relative /api paths in both environments.
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
