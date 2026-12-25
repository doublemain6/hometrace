import { defineConfig } from 'vite'
import uni from '@dcloudio/vite-plugin-uni'

export default defineConfig({
  plugins: [uni.default ? uni.default() : uni()],
  server: {
    proxy: { '/api': { target: process.env.HOMETRACE_API_TARGET || 'http://127.0.0.1:8002', changeOrigin: true } },
  },
})
