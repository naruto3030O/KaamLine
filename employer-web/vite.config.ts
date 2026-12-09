import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { defineConfig } from 'vite'

// envDir '..' so VITE_API_URL comes from the shared root .env
export default defineConfig({
  plugins: [react(), tailwindcss()],
  envDir: '..',
  resolve: { alias: { '@': path.resolve(import.meta.dirname, "src") } },
  server: { port: 5173, strictPort: true }, // backend CORS allows exactly 5173 and 5174
})
