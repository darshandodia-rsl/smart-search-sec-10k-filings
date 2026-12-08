/**
 * Vite build and dev-server settings for the 10-K Smart Search UI.
 *
 * The proxy forwards every browser request under `/api` to the FastAPI service
 * (`src/sec10k/api/app.py`, default 127.0.0.1:8000) with the `/api` prefix removed,
 * so `/api/query` reaches `/query`. Because the browser only ever talks to the
 * Vite server, the API needs no CORS settings. `SEC10K_API_URL` points the proxy
 * at a different address (for example when `API_PORT` in `.env` is changed).
 */
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const apiUrl = process.env.SEC10K_API_URL ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: apiUrl,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
