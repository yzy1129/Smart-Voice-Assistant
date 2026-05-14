import { createMemoryHistory, createRouter, createWebHistory } from 'vue-router'
import { getAuthState, setPostLoginRedirect } from '../utils/api.js'

const Login = () => import('../views/Login.vue')
const Introduction = () => import('../views/Introduction.vue')
const ChatView = () => import('../views/ChatView.vue')
const Settings = () => import('../views/Settings.vue')
const Reminders = () => import('../views/Reminders.vue')
const KnowledgeBase = () => import('../views/KnowledgeBase.vue')
const UserCenter = () => import('../views/UserCenter.vue')
const BotManager = () => import('../views/BotManager.vue')
const UserAdmin = () => import('../views/UserAdmin.vue')

export const routes = [
  {
    path: '/login',
    name: 'Login',
    component: Login
  },
  {
    path: '/',
    name: 'Introduction',
    component: Introduction,
    meta: { requiresAuth: true }
  },
  {
    path: '/chat',
    name: 'ChatView',
    component: ChatView,
    meta: { requiresAuth: true }
  },
  {
    path: '/settings',
    name: 'Settings',
    component: Settings,
    meta: { requiresAuth: true }
  },
  {
    path: '/reminders',
    name: 'Reminders',
    component: Reminders,
    meta: { requiresAuth: true }
  },
  {
    path: '/knowledge-base',
    name: 'KnowledgeBase',
    component: KnowledgeBase,
    meta: { requiresAuth: true }
  },
  {
    path: '/user-center',
    name: 'UserCenter',
    component: UserCenter,
    meta: { requiresAuth: true }
  },
  {
    path: '/admin/users',
    name: 'UserAdmin',
    component: UserAdmin,
    meta: { requiresAuth: true }
  },
  {
    path: '/bot-manager',
    name: 'BotManager',
    component: BotManager,
    meta: { requiresAuth: true }
  }
]

export const createAuthGuard = () => (to, from, next) => {
  const { token, user } = getAuthState()
  const isAuthenticated = !!(token && user)
  const isLogin = to.path === '/login'
  const hasQuery = to.query && Object.keys(to.query).length > 0

  if (isLogin) {
    if (hasQuery) {
      next({ path: '/login', replace: true })
      return
    }
    if (isAuthenticated) {
      next('/')
      return
    }
    next()
    return
  }

  const requiresAuth = !!(to.meta && to.meta.requiresAuth)
  if (requiresAuth && !isAuthenticated) {
    setPostLoginRedirect(to.fullPath)
    next('/login')
    return
  }

  next()
}

export const createAppRouter = ({ history } = {}) => {
  const router = createRouter({
    history: history || createWebHistory(),
    routes
  })

  router.beforeEach(createAuthGuard())

  return router
}

const router = createAppRouter()

export default router

export const createTestRouter = ({ initialPath = '/' } = {}) => {
  const router = createAppRouter({ history: createMemoryHistory() })
  router.push(initialPath)
  return router
}
