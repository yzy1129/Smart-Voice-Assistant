<template>
  <div class="user-center-container">
    <div class="user-center-inner">
      <div class="user-center-header">
        <h1 :style="pageTitleStyle">个人中心</h1>
        <div class="user-center-actions">
          <el-button v-if="isAuthenticated && user && user.id === 'admin'" type="warning" plain @click="goToUserAdmin">
            用户管理
          </el-button>
          <el-button v-if="isAuthenticated" type="primary" :loading="loading" @click="handleRefresh">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
          <el-button v-if="isAuthenticated" type="danger" plain @click="handleLogout">
            <el-icon><SwitchButton /></el-icon>
            退出登录
          </el-button>
        </div>
      </div>

      <div v-if="isAuthenticated" class="user-center-content">
        <div class="user-grid">
          <el-card class="user-main-card" shadow="hover">
            <div class="user-info-header">
              <div class="avatar-circle">
                <img v-if="avatarPreview" :src="avatarPreview" alt="用户头像" class="avatar-image" />
                <span v-else-if="user && user.nickname">{{ user.nickname.slice(0, 1).toUpperCase() }}</span>
                <span v-else>U</span>
              </div>
              <div class="user-info-basic">
                <div class="user-name">
                  {{ user && user.nickname ? user.nickname : '未设置昵称' }}
                </div>
                <div class="user-id">
                  ID: {{ user && user.id ? user.id : '-' }}
                </div>
                <div class="user-meta">
                  <span v-if="user && user.email">邮箱: {{ user.email }}</span>
                  <span v-if="user && user.phone">手机号: {{ user.phone }}</span>
                </div>
              </div>
            </div>
            <div class="user-info-extra" v-if="user">
              <div class="info-row">
                <span>创建时间</span>
                <span>{{ formatDateTime(user.created_at) }}</span>
              </div>
              <div class="info-row">
                <span>最近登录</span>
                <span>{{ formatDateTime(user.last_login_at) }}</span>
              </div>
            </div>
          </el-card>

          <el-card class="user-stats-card" shadow="hover" v-if="stats">
            <div class="card-title">使用统计</div>
            <div class="stats-grid">
              <div class="stat-item">
                <div class="stat-label">对话总数</div>
                <div class="stat-value">{{ stats.total_chats ?? 0 }}</div>
              </div>
              <div class="stat-item">
                <div class="stat-label">首次对话</div>
                <div class="stat-value small">{{ formatDateTime(stats.first_chat_at) }}</div>
              </div>
              <div class="stat-item">
                <div class="stat-label">最近对话</div>
                <div class="stat-value small">{{ formatDateTime(stats.last_chat_at) }}</div>
              </div>
            </div>
          </el-card>
        </div>

        <div class="user-forms">
          <el-card class="user-form-card" shadow="hover">
            <div class="card-title">资料设置</div>
            <el-form :model="profileForm" label-position="top" @submit.prevent>
              <el-form-item label="昵称">
                <el-input v-model="profileForm.nickname" />
              </el-form-item>
              <el-form-item label="邮箱">
                <el-input v-model="profileForm.email" />
              </el-form-item>
              <el-form-item label="手机号">
                <el-input v-model="profileForm.phone" />
              </el-form-item>
              <el-form-item label="头像">
                <div class="avatar-upload">
                  <div class="avatar-preview-box" @click="triggerAvatarSelect">
                    <img
                      v-if="avatarPreview"
                      :src="avatarPreview"
                      alt="头像预览"
                      class="avatar-preview-image"
                    />
                    <div v-else class="avatar-preview-placeholder">
                      <span class="avatar-preview-text">点击选择头像</span>
                    </div>
                  </div>
                  <div class="avatar-upload-actions">
                    <el-button size="small" :loading="avatarUploading" @click="triggerAvatarSelect">
                      选择图片
                    </el-button>
                    <div class="avatar-upload-tips">
                      支持 JPG/PNG，大小不超过 2MB，将自动裁剪为方形
                    </div>
                  </div>
                  <input
                    ref="avatarInputRef"
                    type="file"
                    accept="image/jpeg,image/png"
                    class="avatar-file-input"
                    @change="handleAvatarFileChange"
                  />
                </div>
              </el-form-item>
              <el-form-item>
                <el-button type="primary" :loading="loading" @click="handleUpdateProfile">
                  <el-icon><Edit /></el-icon>
                  保存资料
                </el-button>
              </el-form-item>
            </el-form>
          </el-card>

          <el-card class="user-form-card" shadow="hover">
            <div class="card-title">密码安全</div>
            <el-form :model="passwordForm" label-position="top" @submit.prevent>
              <el-form-item label="当前密码">
                <el-input
                  v-model="passwordForm.old_password"
                  type="password"
                  show-password
                  autocomplete="current-password"
                  placeholder="请输入登录密码"
                />
              </el-form-item>
              <el-form-item label="新密码">
                <el-input
                  v-model="passwordForm.new_password"
                  type="password"
                  show-password
                  autocomplete="new-password"
                  placeholder="请输入至少6位新密码"
                />
              </el-form-item>
              <el-form-item>
                <el-button type="warning" :loading="loading" @click="handleChangePassword">
                  <el-icon><Key /></el-icon>
                  修改密码
                </el-button>
              </el-form-item>
            </el-form>
          </el-card>

          <el-card class="user-form-card" shadow="hover">
            <div class="card-title">数据备份</div>
            <div class="backup-section">
              <p>导出当前账号的个人信息和全部聊天记录为本地文件。</p>
              <el-button type="success" :loading="loadingBackup" @click="handleExportBackup">
                <el-icon><Download /></el-icon>
                导出我的数据
              </el-button>
            </div>
          </el-card>
        </div>

        <el-card v-if="recentHistory.length" class="user-history-card" shadow="hover">
          <div class="card-title">最近对话</div>
          <div class="history-list">
            <div v-for="item in recentHistory" :key="item.id" class="history-item">
              <div class="history-meta">
                <span class="history-time">{{ formatDateTime(item.timestamp) }}</span>
                <span class="history-type">{{ formatType(item.user_input_type) }}</span>
              </div>
              <div class="history-content">
                <div class="history-user">{{ item.user_input }}</div>
                <div class="history-assistant">{{ item.assistant_output }}</div>
              </div>
            </div>
          </div>
        </el-card>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, inject, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { Refresh, SwitchButton, Edit, Key, Download } from '@element-plus/icons-vue'
import { authApi, getAppMode, getAuthState, getIsOnline, setPostLoginRedirect, subscribeAuthState, updateOnlineStatus } from '../utils/api.js'

export default {
  name: 'UserCenter',
  components: {
    Refresh,
    SwitchButton,
    Edit,
    Key,
    Download
  },
  setup() {
    const router = useRouter()
    const injectedTheme = inject('currentTheme', ref('#00ffff'))
    const pageTitleStyle = computed(() => ({
      color: injectedTheme.value
    }))

    const loading = ref(false)
    const loadingBackup = ref(false)
    const isAuthenticated = ref(false)
    const user = ref(null)
    const stats = ref(null)
    const recentHistory = ref([])

    const profileForm = ref({
      nickname: '',
      email: '',
      phone: '',
      avatar_url: '',
      base_updated_at: null
    })

    const avatarPreview = ref('')
    const avatarUploading = ref(false)
    const avatarInputRef = ref(null)

    const passwordForm = ref({
      old_password: '',
      new_password: ''
    })

    let unsubscribeAuthState = null

    const goToUserAdmin = () => {
      router.push('/admin/users')
    }

    const ensureOnlineMode = async (actionText) => {
      if (getAppMode() !== 'online') {
        ElMessage.warning(`离线模式下无法${actionText}，请切换到在线模式`)
        return false
      }
      await updateOnlineStatus()
      if (!getIsOnline()) {
        ElMessage.warning(`后端连接不可用，无法${actionText}，请稍后重试`)
        return false
      }
      return true
    }

    const applyProfileResponse = (data) => {
      if (!data || !data.user) return
      user.value = data.user
      stats.value = data.statistics || null
      recentHistory.value = data.recent_history || []
      profileForm.value = {
        nickname: data.user.nickname || '',
        email: data.user.email || '',
        phone: data.user.phone || '',
        avatar_url: data.user.avatar_url || '',
        base_updated_at: data.user.updated_at || null
      }
      avatarPreview.value = data.user.avatar_url || ''
      isAuthenticated.value = true
    }

    const syncFromStoredAuth = () => {
      const state = getAuthState()
      if (state && state.token && state.user) {
        user.value = state.user
        isAuthenticated.value = true
        profileForm.value = {
          nickname: state.user.nickname || '',
          email: state.user.email || '',
          phone: state.user.phone || '',
          avatar_url: state.user.avatar_url || '',
          base_updated_at: state.user.updated_at || null
        }
        avatarPreview.value = state.user.avatar_url || ''
      } else {
        isAuthenticated.value = false
        user.value = null
        stats.value = null
        recentHistory.value = []
      }
    }

    const triggerAvatarSelect = () => {
      if (avatarInputRef.value) {
        avatarInputRef.value.click()
      }
    }

    const cropImageToSquare = (file, size) => {
      return new Promise((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => {
          const img = new Image()
          img.onload = () => {
            const canvas = document.createElement('canvas')
            const ctx = canvas.getContext('2d')
            const minSide = Math.min(img.width, img.height)
            const sx = (img.width - minSide) / 2
            const sy = (img.height - minSide) / 2
            canvas.width = size
            canvas.height = size
            ctx.drawImage(img, sx, sy, minSide, minSide, 0, 0, size, size)
            const outputType = file.type === 'image/png' ? 'image/png' : 'image/jpeg'
            canvas.toBlob(
              (blob) => {
                if (!blob) {
                  reject(new Error('裁剪失败'))
                  return
                }
                const ext = outputType === 'image/png' ? 'png' : 'jpg'
                const croppedFile = new File([blob], `avatar.${ext}`, { type: outputType })
                resolve(croppedFile)
              },
              outputType,
              0.9
            )
          }
          img.onerror = () => reject(new Error('图片加载失败'))
          img.src = reader.result
        }
        reader.onerror = () => reject(new Error('图片读取失败'))
        reader.readAsDataURL(file)
      })
    }

    const handleAvatarFileChange = async (event) => {
      const files = event.target?.files || event.dataTransfer?.files
      if (!files || !files.length) return
      const file = files[0]
      const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg']
      if (!allowedTypes.includes(file.type)) {
        ElMessage.warning('仅支持 JPG/PNG 图片文件')
        if (event.target) {
          event.target.value = ''
        }
        return
      }
      const maxSize = 2 * 1024 * 1024
      if (file.size > maxSize) {
        ElMessage.warning('头像文件过大，请选择不超过 2MB 的图片')
        if (event.target) {
          event.target.value = ''
        }
        return
      }
      try {
        if (!(await ensureOnlineMode('上传头像'))) return
        avatarUploading.value = true
        const cropped = await cropImageToSquare(file, 128)
        const data = await authApi.uploadAvatar(cropped, file.name)
        if (!data || !data.success || !data.user) {
          ElMessage.error(data && data.message ? data.message : '上传头像失败')
          return
        }
        applyProfileResponse(data)
        avatarPreview.value = data.user.avatar_url || ''
        ElMessage.success('头像已更新')
      } catch (error) {
        console.error('上传头像出错:', error)
        if (error.response && error.response.status === 401) {
          ElMessage.error('会话已过期，请重新登录后上传')
          router.push('/login')
        } else {
          ElMessage.error('上传头像失败，请稍后重试')
        }
      } finally {
        avatarUploading.value = false
        if (event.target) {
          event.target.value = ''
        }
      }
    }

    const handleRefresh = async () => {
      try {
        if (!(await ensureOnlineMode('刷新个人资料'))) return
        loading.value = true
        const data = await authApi.getProfile()
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '获取个人资料失败')
          return
        }
        applyProfileResponse(data)
        ElMessage.success('已刷新个人资料')
      } catch {
        ElMessage.error('获取个人资料失败，请稍后重试')
      } finally {
        loading.value = false
      }
    }

    const handleUpdateProfile = async () => {
      if (!isAuthenticated.value) return
      try {
        if (!(await ensureOnlineMode('保存资料'))) return
        loading.value = true
        const payload = {
          nickname: profileForm.value.nickname,
          email: profileForm.value.email,
          phone: profileForm.value.phone,
          avatar_url: profileForm.value.avatar_url,
          base_updated_at: profileForm.value.base_updated_at
        }
        const data = await authApi.updateProfile(payload)
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '更新失败')
          return
        }
        applyProfileResponse(data)
        ElMessage.success('个人资料已更新')
      } catch {
        ElMessage.error('更新个人资料失败，请稍后重试')
      } finally {
        loading.value = false
      }
    }

    const handleChangePassword = async () => {
      if (!passwordForm.value.old_password || !passwordForm.value.new_password) {
        ElMessage.warning('请输入当前密码和新密码')
        return
      }
      if (passwordForm.value.new_password.length < 6) {
        ElMessage.warning('新密码长度至少为6位')
        return
      }
      try {
        if (!(await ensureOnlineMode('修改密码'))) return
        loading.value = true
        const data = await authApi.changePassword({
          old_password: passwordForm.value.old_password,
          new_password: passwordForm.value.new_password
        })
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '修改失败')
          return
        }
        passwordForm.value.old_password = ''
        passwordForm.value.new_password = ''
        ElMessage.success('密码已更新')
      } catch {
        ElMessage.error('修改密码失败，请稍后重试')
      } finally {
        loading.value = false
      }
    }

    const handleExportBackup = async () => {
      if (!isAuthenticated.value) return
      try {
        if (!(await ensureOnlineMode('导出数据'))) return
        loadingBackup.value = true
        const data = await authApi.exportBackup()
        if (!data || !data.success || !data.backup) {
          ElMessage.error(data && data.message ? data.message : '导出失败')
          return
        }
        const blob = new Blob([JSON.stringify(data.backup, null, 2)], {
          type: 'application/json;charset=utf-8'
        })
        const url = URL.createObjectURL(blob)
        const link = document.createElement('a')
        const id = user.value && user.value.id ? user.value.id : 'user'
        link.href = url
        link.download = id + '_backup.json'
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        URL.revokeObjectURL(url)
        ElMessage.success('数据已导出')
      } catch {
        ElMessage.error('导出数据失败，请稍后重试')
      } finally {
        loadingBackup.value = false
      }
    }

    const handleLogout = () => {
      authApi.logout()
      isAuthenticated.value = false
      user.value = null
      stats.value = null
      recentHistory.value = []
      ElMessage.success('已退出登录')
      router.push('/login')
    }

    const formatDateTime = (value) => {
      if (!value) return '-'
      try {
        const date = new Date(value)
        if (Number.isNaN(date.getTime())) return value
        return date.toLocaleString('zh-CN', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit'
        })
      } catch {
        return value
      }
    }

    const formatType = (t) => {
      if (!t) return '文本'
      if (t === 'voice') return '语音'
      if (t === 'file') return '文件'
      return '文本'
    }

    onMounted(async () => {
      syncFromStoredAuth()

      unsubscribeAuthState = subscribeAuthState(() => {
        syncFromStoredAuth()
        if (!isAuthenticated.value) {
          router.push('/login')
        }
      })
      
      // 监听会话过期事件
      window.addEventListener('authSessionExpired', handleAuthExpired)
      
      if (isAuthenticated.value) {
        if (getAppMode() !== 'online') {
          return
        }
        try {
          loading.value = true
          const data = await authApi.getProfile()
          if (data && data.success) {
            applyProfileResponse(data)
          } else {
            // 如果获取资料失败（且不是因为401，因为401会被拦截器处理并清除状态）
            // 我们至少应该确保用户知道出错了
            if (data && data.message) {
              console.error('获取个人资料失败:', data.message)
            }
          }
        } catch (error) {
          // 处理请求错误
          if (error.response && error.response.status === 401) {
            // 401 已经在拦截器中处理，这里只需要确保状态同步
            isAuthenticated.value = false
            router.push({
              path: '/login',
              query: { redirect: '/user-center' }
            })
          } else {
            console.error('挂载时获取资料出错:', error)
          }
        } finally {
          loading.value = false
        }
      } else {
        // 未登录用户直接跳转到登录页
        router.push('/login')
      }
    })

    const handleAuthExpired = () => {
      if (isAuthenticated.value) {
        isAuthenticated.value = false
        ElMessage.error('登录已过期，请重新登录')
        setPostLoginRedirect(router.currentRoute.value.fullPath || '/user-center')
        router.push('/login')
      }
    }

    onUnmounted(() => {
      window.removeEventListener('authSessionExpired', handleAuthExpired)
      if (unsubscribeAuthState) {
        unsubscribeAuthState()
        unsubscribeAuthState = null
      }
    })

    return {
      pageTitleStyle,
      loading,
      loadingBackup,
      isAuthenticated,
      user,
      stats,
      recentHistory,
      profileForm,
      passwordForm,
      avatarPreview,
      avatarUploading,
      avatarInputRef,
      handleRefresh,
      handleUpdateProfile,
      handleChangePassword,
      handleExportBackup,
      handleLogout,
      goToUserAdmin,
      triggerAvatarSelect,
      handleAvatarFileChange,
      formatDateTime,
      formatType
    }
  }
}
</script>

<style scoped>
.user-center-container {
  min-height: 100%;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 20px 20px calc(20px + 70px + env(safe-area-inset-bottom, 0px));
}

.user-center-inner {
  width: 100%;
  max-width: 1100px;
}

.user-center-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.user-center-header h1 {
  font-size: 26px;
  font-weight: 600;
}

.user-center-actions {
  display: flex;
  gap: 10px;
}

.user-center-content {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.user-grid {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1.2fr);
  gap: 20px;
}

.user-main-card {
  border-radius: 16px;
}

.user-stats-card {
  border-radius: 16px;
}

.user-info-header {
  display: flex;
  align-items: center;
  gap: 16px;
}

.avatar-circle {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(var(--theme-rgb), 0.3), transparent);
  border: 1px solid rgba(var(--theme-rgb), 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  color: var(--primary-color);
  box-shadow: 0 0 20px rgba(var(--theme-rgb), 0.3);
}

.avatar-image {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
}

.user-info-basic {
  flex: 1;
}

.user-name {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 4px;
}

.user-id {
  font-size: 13px;
  color: #909399;
  margin-bottom: 4px;
}

.user-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 13px;
  color: #a0aec0;
}

.user-info-extra {
  margin-top: 16px;
}

.info-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: #a0aec0;
}

.info-row + .info-row {
  margin-top: 4px;
}

.card-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 12px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.stat-item {
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.7);
  border: 1px solid rgba(148, 163, 184, 0.3);
}

.stat-label {
  font-size: 12px;
  color: #a0aec0;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 18px;
  font-weight: 600;
}

.stat-value.small {
  font-size: 12px;
}

.user-forms {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
}

.user-form-card {
  border-radius: 16px;
}

.backup-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  font-size: 13px;
  color: #a0aec0;
}

.avatar-upload {
  display: flex;
  align-items: center;
  gap: 16px;
}

.avatar-preview-box {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  overflow: hidden;
  border: 1px solid rgba(var(--theme-rgb), 0.6);
  background: radial-gradient(circle, rgba(var(--theme-rgb), 0.1), transparent);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.avatar-preview-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-preview-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  font-size: 12px;
  color: #a0aec0;
}

.avatar-preview-text {
  padding: 0 6px;
  text-align: center;
}

.avatar-upload-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
}

.avatar-upload-tips {
  color: #a0aec0;
}

.avatar-file-input {
  display: none;
}

.user-history-card {
  border-radius: 16px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 260px;
  overflow-y: auto;
}

.history-item {
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.7);
  border: 1px solid rgba(148, 163, 184, 0.2);
}

.history-meta {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #a0aec0;
  margin-bottom: 4px;
}

.history-content {
  font-size: 13px;
}

.history-user {
  color: #e5e7eb;
}

.history-assistant {
  color: #9ca3af;
  margin-top: 2px;
}

@media (max-width: 960px) {
  .user-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .user-forms {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .user-center-container {
    padding: 16px 12px calc(16px + 70px + env(safe-area-inset-bottom, 0px));
  }

  .user-center-header h1 {
    font-size: 22px;
  }

  .user-center-actions {
    gap: 6px;
  }
}
</style>
