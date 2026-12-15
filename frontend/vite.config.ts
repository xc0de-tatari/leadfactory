import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const authMode = env.VITE_AUTH_MODE || (mode === 'production' ? 'jwt' : 'header')
  const devApiTarget = env.VITE_DEV_API_TARGET || 'http://127.0.0.1:8000'

  return {
  plugins: [
    react(),
    {
      name: 'leadfactory-backend-ping',
      configureServer() {
        const warn = () => {
          // eslint-disable-next-line no-console
          console.warn(
            '\n⚠️  LeadFactory: Backend antwortet nicht auf http://127.0.0.1:8000\n' +
              '   → Terminal: cd backend && ./start-dev.sh\n' +
              '   → Danach Browser neu laden (Login /api/auth/bootstrap braucht die API)\n',
          )
        }
        fetch(`${devApiTarget}/api/health`)
          .then(r => (r.ok ? undefined : warn()))
          .catch(() => warn())
      },
    },
  ],
  define: {
    'import.meta.env.VITE_AUTH_MODE': JSON.stringify(authMode),
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return
          if (id.includes('@supabase')) return 'vendor-supabase'
          if (id.includes('react-dom') || id.includes('/react/') || id.includes('scheduler')) {
            return 'vendor-react'
          }
          if (id.includes('lucide-react')) return 'vendor-icons'
          return undefined
        },
      },
    },
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: devApiTarget,
        timeout: 600_000,
        proxyTimeout: 600_000,
      },
      '/uploads': devApiTarget,
    },
  },
  }
})
