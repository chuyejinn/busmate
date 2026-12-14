import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'
import { APP_NAME } from './src/constants.js'

// https://vite.dev/config/
export default defineConfig({
  // 빌드한 시각(설정 화면 버전 표시·새 버전 알림, DEC-077)
  define: { 'import.meta.env.VITE_BUILD_TIME': JSON.stringify(new Date().toISOString()) },
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      // 하차·저녁 알림(Web Push)을 받는 코드. public/push-sw.js를 만든 서비스 워커에 붙인다(SPEC 5.5)
      workbox: { importScripts: ['push-sw.js'] },
      manifest: {
        name: APP_NAME,
        short_name: APP_NAME,
        display: 'standalone',
        background_color: '#18181D',
        theme_color: '#18181D',
      },
    }),
  ],
  server: {
    fs: { allow: ['..'] },
    // 내 컴퓨터에서 켠 앱을 임시 주소(cloudflared 터널)로 휴대폰에서 열 때만 쓴다. 정식 배포와는 무관
    allowedHosts: ['.trycloudflare.com'],
    proxy: {
      '/api': { target: 'http://localhost:8000', rewrite: (path) => path.replace(/^\/api/, '') },
    },
  },
})
