import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwind from '@tailwindcss/vite';

// Keep the browser-facing Host so FastAPI can compare it with Origin on account requests.
const proxy = {
  '/api': { target: process.env.QUREVA_API_TARGET ?? 'http://127.0.0.1:8765', changeOrigin: false },
};
export default defineConfig({
  plugins: [react(), tailwind()],
  server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
  preview: { host: '127.0.0.1', port: 4173, strictPort: true, proxy },
});
