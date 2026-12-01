/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: true,
    // WHY: el pool por defecto ('forks') levanta workers como child_process
    // separados — en este entorno de desarrollo eso cuelga indefinidamente
    // ("Timeout waiting for worker to respond"). 'threads' corre los tests
    // en worker_threads dentro del mismo proceso, sin ese problema, y es
    // suficiente aislamiento para tests de componentes/funciones puras
    // (sin módulos nativos que requieran separación de proceso).
    pool: 'threads',
  },
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      // WHY: fotos de vehículo se sirven como estático plano fuera de /api/v1
      // (StaticFiles en src/main.py) — sin esto, <img src="/uploads/..."/>
      // resuelve contra localhost:3000 (Vite) en vez del backend, y 404.
      '/uploads': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
