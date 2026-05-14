import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { resolve } from 'path'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  loadEnv(mode, process.cwd(), '')
  const backendTarget = 'http://127.0.0.1:5100'
  const proxyTimeoutMs = 300000

  return {
    optimizeDeps: {
      include: [
        'dayjs',
        'dayjs/plugin/customParseFormat.js',
        'dayjs/plugin/advancedFormat.js',
        'dayjs/plugin/localeData.js',
        'dayjs/plugin/weekOfYear.js',
        'dayjs/plugin/weekYear.js',
        'dayjs/plugin/dayOfYear.js',
        'dayjs/plugin/isSameOrAfter.js',
        'dayjs/plugin/isSameOrBefore.js',
      ],
    },
    plugins: [
      vue(),
      AutoImport({
        dts: false,
        resolvers: [ElementPlusResolver({ importStyle: 'css' })],
      }),
      Components({
        dts: false,
        resolvers: [ElementPlusResolver({ importStyle: 'css' })],
      }),
    ],
    server: {
      port: 5175,
      strictPort: true,
      proxy: {
        '/api': {
          target: backendTarget,
          changeOrigin: true,
          timeout: proxyTimeoutMs,
          proxyTimeout: proxyTimeoutMs,
        },
        '/assets': {
          target: backendTarget,
          changeOrigin: true,
          timeout: proxyTimeoutMs,
          proxyTimeout: proxyTimeoutMs,
        },
        '/audio': {
          target: backendTarget,
          changeOrigin: true,
          timeout: proxyTimeoutMs,
          proxyTimeout: proxyTimeoutMs,
        }
      }
    },
    preview: {
      port: 4175,
      strictPort: true
    },
    build: {
      outDir: 'dist',
      assetsDir: 'assets',
      sourcemap: false,
      reportCompressedSize: true,
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (!id) return
            if (id.includes('node_modules')) {
              if (id.includes('node_modules/vue/') || id.includes('node_modules/@vue/')) return 'vue-vendor'
              if (id.includes('node_modules/vue-router/')) return 'vue-vendor'
              if (id.includes('node_modules/element-plus/')) return 'element-plus'
              if (id.includes('node_modules/@element-plus/icons-vue/')) return 'ep-icons'
              if (id.includes('node_modules/axios/')) return 'axios'
            }
          },
        },
      },
    },
    resolve: {
      alias: {
        '@': resolve(__dirname, 'src')
      }
    }
  }
})
