import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue()],
  // Основной сайт festivalcolor.ru живёт в корне домена.
  // Копия под /beta/ на crm.festivalcolor.ru собирается отдельно (npm run build — см. package.json)
  base: process.env.VITE_BASE_PATH || '/',
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    rollupOptions: {
      input: {
        main: resolve(__dirname, 'index.html'),
        admin: resolve(__dirname, 'admin.html'),
      },
    },
  },
  server: {
    port: 3030,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
    }
  }
})
