import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // Nichts als data:-Adresse einbetten: Die Content-Security-Policy des Servers erlaubt Schriften nur von der eigenen Domain.
  build: { assetsInlineLimit: 0 },
  // Beim Entwickeln läuft der Server daneben, mit PUBLIC_URL=http://localhost:5173 (siehe README).
  server: { port: 5173, strictPort: true, proxy: { '/api': 'http://localhost:8000' } },
})
