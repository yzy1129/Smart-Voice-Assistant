<template>
  <div class="login-page">
    <div class="login-card">
      <h1 class="login-title">欢迎登录语音助手</h1>
      <p class="login-subtitle">请使用账号登录以同步聊天历史和个性化设置</p>
      <el-tabs v-model="activeTab" class="login-tabs">
        <el-tab-pane label="登录" name="login">
          <el-form class="login-form" :model="formLogin" label-position="top" @submit.prevent>
            <el-form-item label="用户名 / 邮箱">
              <el-input
                v-model="formLogin.identifier"
                autocomplete="username"
                placeholder="请输入用户名或邮箱"
              />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="formLogin.password"
                type="password"
                autocomplete="current-password"
                show-password
                placeholder="请输入密码"
              />
            </el-form-item>
            <div class="login-extra">
              <el-checkbox v-model="formLogin.rememberMe">记住我</el-checkbox>
              <button type="button" class="link-button" @click="handleForgotPassword">
                忘记密码
              </button>
            </div>
            <el-form-item>
              <el-button
                type="primary"
                class="login-button"
                :loading="loading"
                @click="handleLogin"
              >
                登录
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="注册" name="register">
          <el-form class="login-form" :model="formRegister" label-position="top" @submit.prevent>
            <el-form-item label="用户ID">
              <el-input
                v-model="formRegister.user_id"
                autocomplete="username"
                placeholder="请输入用户ID，仅支持字母、数字和下划线"
              />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="formRegister.password"
                type="password"
                autocomplete="new-password"
                show-password
                placeholder="请输入至少6位密码"
              />
            </el-form-item>
            <el-form-item label="昵称">
              <el-input v-model="formRegister.nickname" placeholder="可选，用于展示的名称" />
            </el-form-item>
            <el-form-item label="邮箱">
              <el-input v-model="formRegister.email" placeholder="可选，用于登录和找回密码" />
            </el-form-item>
            <el-form-item label="手机号">
              <el-input v-model="formRegister.phone" placeholder="可选，便于人工联系" />
            </el-form-item>
            <el-form-item>
              <el-button
                type="primary"
                class="login-button"
                :loading="loading"
                @click="handleRegister"
              >
                注册并登录
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>
      </el-tabs>
      <div class="login-footer">
        <span v-if="activeTab === 'login'">还没有账号？</span>
        <span v-else>已经有账号？</span>
        <button
          v-if="activeTab === 'login'"
          type="button"
          class="link-button"
          @click="activeTab = 'register'"
        >
          去注册
        </button>
        <button
          v-else
          type="button"
          class="link-button"
          @click="activeTab = 'login'"
        >
          去登录
        </button>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { authApi, consumePostLoginRedirect, getAppMode, getIsOnline, getAuthState, updateOnlineStatus } from '../utils/api.js'

export default {
  name: 'LoginPage',
  setup() {
    const router = useRouter()
    const loading = ref(false)
    const activeTab = ref('login')
    const formLogin = ref({
      identifier: '',
      password: '',
      rememberMe: true
    })
    const formRegister = ref({
      user_id: '',
      password: '',
      nickname: '',
      email: '',
      phone: ''
    })

    const loadRemembered = () => {
      const remembered = localStorage.getItem('login_remember_me')
      if (remembered === '1') {
        const identifier = localStorage.getItem('login_identifier') || ''
        formLogin.value.identifier = identifier
        formLogin.value.rememberMe = true
      } else {
        formLogin.value.rememberMe = false
      }
    }

    const saveRemembered = () => {
      if (formLogin.value.rememberMe && formLogin.value.identifier) {
        localStorage.setItem('login_remember_me', '1')
        localStorage.setItem('login_identifier', formLogin.value.identifier)
      } else {
        localStorage.removeItem('login_remember_me')
        localStorage.removeItem('login_identifier')
      }
    }

    const ensureOnlineMode = async (actionText) => {
      await updateOnlineStatus()
      if (!getIsOnline()) {
        ElMessage.warning(`后端连接不可用，无法${actionText}，请稍后重试`)
        return false
      }
      return true
    }

    const handleLogin = async () => {
      if (!formLogin.value.identifier || !formLogin.value.password) {
        ElMessage.warning('请输入用户名/邮箱和密码')
        return
      }
      if (formLogin.value.password.length < 6) {
        ElMessage.warning('密码长度至少为6位')
        return
      }
      try {
        if (!(await ensureOnlineMode('登录'))) return
        loading.value = true
        const data = await authApi.login({
          user_id: formLogin.value.identifier,
          password: formLogin.value.password
        })
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '登录失败')
          return
        }
        saveRemembered()
        ElMessage.success('登录成功')
        const redirect = consumePostLoginRedirect()
        router.replace(typeof redirect === 'string' && redirect ? redirect : '/')
      } catch {
        ElMessage.error('登录失败，请稍后重试')
      } finally {
        loading.value = false
      }
    }

    const handleForgotPassword = () => {
      ElMessage.info('当前版本暂未支持找回密码，请联系管理员重置密码')
    }

    const handleRegister = async () => {
      if (!formRegister.value.user_id || !formRegister.value.password) {
        ElMessage.warning('请输入用户ID和密码')
        return
      }
      if (formRegister.value.password.length < 6) {
        ElMessage.warning('密码长度至少为6位')
        return
      }
      try {
        if (!(await ensureOnlineMode('注册'))) return
        loading.value = true
        const data = await authApi.register({
          user_id: formRegister.value.user_id,
          password: formRegister.value.password,
          nickname: formRegister.value.nickname || undefined,
          email: formRegister.value.email || undefined,
          phone: formRegister.value.phone || undefined
        })
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '注册失败')
          return
        }
        ElMessage.success('注册并登录成功')
        const redirect = consumePostLoginRedirect()
        router.replace(typeof redirect === 'string' && redirect ? redirect : '/')
      } catch (error) {
        const status = error && error.response && error.response.status
        if (status === 409) {
          ElMessage.error('该用户ID已存在，请更换一个新的用户ID或直接登录')
        } else {
          ElMessage.error('注册失败，请稍后重试')
        }
      } finally {
        loading.value = false
      }
    }

    onMounted(() => {
      const auth = getAuthState()
      if (auth && auth.token && auth.user) {
        router.replace('/')
        return
      }
      loadRemembered()
    })

    return {
      activeTab,
      formLogin,
      formRegister,
      loading,
      handleLogin,
      handleForgotPassword,
      handleRegister
    }
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 16px 90px;
  background: radial-gradient(circle at top, rgba(var(--theme-rgb), 0.16), transparent 55%),
    radial-gradient(circle at bottom, rgba(64, 158, 255, 0.22), transparent 60%),
    #050816;
}

.login-card {
  width: 100%;
  max-width: 420px;
  background: rgba(10, 10, 26, 0.95);
  border-radius: 20px;
  padding: 28px 24px 24px;
  box-shadow: 0 18px 45px rgba(0, 0, 0, 0.6);
  border: 1px solid rgba(var(--theme-rgb), 0.18);
  backdrop-filter: blur(18px);
}

.login-title {
  margin: 0 0 8px;
  font-size: 24px;
  font-weight: 600;
  color: #ffffff;
  text-align: center;
}

.login-subtitle {
  margin: 0 0 24px;
  font-size: 13px;
  color: #a0aec0;
  text-align: center;
}

.login-form {
  width: 100%;
}

.login-tabs :deep(.el-tabs__header) {
  margin-bottom: 16px;
}

.login-extra {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 4px 0 8px;
}

.login-button {
  width: 100%;
}

.login-footer {
  margin-top: 8px;
  text-align: center;
  font-size: 13px;
  color: #a0aec0;
}

.link-button {
  background: none;
  border: none;
  padding: 0;
  margin: 0;
  color: var(--primary-color);
  cursor: pointer;
  font-size: 13px;
}

.link-button:hover {
  text-decoration: underline;
}

@media (max-width: 480px) {
  .login-card {
    padding: 24px 18px 18px;
  }

  .login-title {
    font-size: 22px;
  }
}
</style>
