<template>
  <div class="bot-manager-container">
    <div class="bot-manager-inner">
      <div class="bot-manager-header">
        <h1 :style="pageTitleStyle">机器人管理</h1>
        <div class="bot-manager-actions">
          <el-button type="primary" :loading="loading" @click="handleRefresh">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
        </div>
      </div>

      <div class="bot-manager-content">
        <el-card class="bot-main-card" shadow="hover">
          <div class="bot-info-header">
            <div class="avatar-circle">
              <img v-if="avatarPreview" :src="avatarPreview" alt="机器人头像" class="avatar-image" />
              <span v-else>{{ botNameInitial }}</span>
            </div>
            <div class="bot-info-basic">
              <div class="bot-name">{{ bot.name || '未设置名称' }}</div>
              <div class="bot-meta">更新时间：{{ formatDateTime(bot.updated_at) }}</div>
            </div>
          </div>
        </el-card>

        <el-card class="bot-form-card" shadow="hover">
          <div class="card-title">资料设置</div>
          <el-form label-position="top" @submit.prevent>
            <el-form-item label="机器人名称">
              <el-input v-model="nameInput" maxlength="32" show-word-limit />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="savingName" @click="handleSaveName">
                <el-icon><Edit /></el-icon>
                保存名称
              </el-button>
            </el-form-item>

            <el-form-item label="机器人头像">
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
                  <div v-if="avatarUploading" class="avatar-upload-overlay">
                    <el-progress :percentage="uploadProgress" :stroke-width="8" />
                  </div>
                </div>
                <div class="avatar-upload-actions">
                  <el-button size="small" :loading="avatarUploading" @click="triggerAvatarSelect">
                    <el-icon><Upload /></el-icon>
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
          </el-form>
        </el-card>

        <el-card class="bot-logs-card" shadow="hover">
          <div class="card-title">变更记录</div>
          <el-table
            v-loading="logsLoading"
            :data="changeLogs"
            size="small"
            style="width: 100%"
          >
            <el-table-column prop="created_at" label="时间" min-width="170" />
            <el-table-column prop="actor_id" label="操作者" min-width="110" />
            <el-table-column prop="action" label="动作" min-width="90" />
            <el-table-column label="变更" min-width="280">
              <template #default="{ row }">
                <div class="log-diff">
                  <div class="log-line">
                    <span class="log-key">name</span>
                    <span class="log-before">{{ row.before?.name ?? '-' }}</span>
                    <span class="log-arrow">→</span>
                    <span class="log-after">{{ row.after?.name ?? '-' }}</span>
                  </div>
                  <div class="log-line">
                    <span class="log-key">avatar_url</span>
                    <span class="log-before">{{ row.before?.avatar_url ?? '-' }}</span>
                    <span class="log-arrow">→</span>
                    <span class="log-after">{{ row.after?.avatar_url ?? '-' }}</span>
                  </div>
                </div>
              </template>
            </el-table-column>
          </el-table>

          <div class="logs-actions">
            <el-button size="small" :loading="logsLoading" @click="handleLoadMoreLogs">加载更多</el-button>
            <el-button size="small" :loading="logsLoading" @click="handleRefreshLogs">刷新记录</el-button>
          </div>
        </el-card>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, inject, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { Refresh, Edit, Upload } from '@element-plus/icons-vue'
import { botAdminApi, getAppMode, getIsOnline, subscribeAuthState, updateOnlineStatus } from '../utils/api.js'

export default {
  name: 'BotManager',
  components: {
    Refresh,
    Edit,
    Upload,
  },
  setup() {
    const router = useRouter()
    const injectedTheme = inject('currentTheme', ref('#00ffff'))
    const pageTitleStyle = computed(() => ({
      color: injectedTheme.value,
    }))

    const loading = ref(false)
    const savingName = ref(false)
    const avatarUploading = ref(false)
    const uploadProgress = ref(0)
    const avatarInputRef = ref(null)
    const logsLoading = ref(false)
    const changeLogs = ref([])
    const logsOffset = ref(0)

    const bot = ref({
      name: '',
      avatar_url: '',
      updated_at: null,
    })

    const nameInput = ref('')
    const avatarPreview = ref('')

    let unsubscribeAuthState = null
    let previewObjectUrl = null

    const botNameInitial = computed(() => {
      const value = (bot.value && bot.value.name ? String(bot.value.name) : '').trim()
      if (!value) return 'B'
      return value.slice(0, 1).toUpperCase()
    })

    const ensureOnlineMode = async (actionText) => {
      if (getAppMode() !== 'online') {
        ElMessage.warning(`离线模式下无法${actionText}，请切换到在线模式`)
        return false
      }
      await updateOnlineStatus()
      if (!getIsOnline()) {
        ElMessage.warning(`当前网络不可用，无法${actionText}`)
        return false
      }
      return true
    }

    const formatDateTime = (value) => {
      if (!value) return '-'
      try {
        return String(value)
      } catch {
        return '-'
      }
    }

    const applyBotProfileResponse = (data) => {
      const nextBot = data && data.bot ? data.bot : null
      if (!nextBot) return
      bot.value = {
        name: nextBot.name || '',
        avatar_url: nextBot.avatar_url || '',
        updated_at: nextBot.updated_at || null,
      }
      nameInput.value = bot.value.name || ''
      if (previewObjectUrl) {
        URL.revokeObjectURL(previewObjectUrl)
        previewObjectUrl = null
      }
      avatarPreview.value = bot.value.avatar_url || ''
    }

    const handleRefresh = async () => {
      try {
        if (!(await ensureOnlineMode('刷新机器人资料'))) return
        loading.value = true
        const data = await botAdminApi.getProfile()
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '获取机器人资料失败')
          return
        }
        applyBotProfileResponse(data)
        await handleRefreshLogs()
        ElMessage.success('已刷新机器人资料')
      } catch (error) {
        if (error?.response?.status === 401) {
          ElMessage.error('会话已过期，请重新登录')
          router.push('/login')
        } else if (error?.response?.status === 403) {
          ElMessage.error('无权限访问机器人管理')
          router.push('/')
        } else {
          ElMessage.error('获取机器人资料失败，请稍后重试')
        }
      } finally {
        loading.value = false
      }
    }

    const fetchLogs = async ({ reset } = {}) => {
      if (logsLoading.value) return
      try {
        logsLoading.value = true
        const nextOffset = reset ? 0 : logsOffset.value
        const data = await botAdminApi.listChangeLogs({ limit: 20, offset: nextOffset })
        if (!data || !data.success || !Array.isArray(data.logs)) {
          if (reset) {
            changeLogs.value = []
            logsOffset.value = 0
          }
          return
        }
        if (reset) {
          changeLogs.value = data.logs
          logsOffset.value = data.logs.length
        } else {
          changeLogs.value = [...changeLogs.value, ...data.logs]
          logsOffset.value = nextOffset + data.logs.length
        }
      } finally {
        logsLoading.value = false
      }
    }

    const handleRefreshLogs = async () => {
      try {
        if (!(await ensureOnlineMode('获取变更记录'))) return
        await fetchLogs({ reset: true })
      } catch {
      }
    }

    const handleLoadMoreLogs = async () => {
      try {
        if (!(await ensureOnlineMode('获取变更记录'))) return
        await fetchLogs({ reset: false })
      } catch {
      }
    }

    const handleSaveName = async () => {
      const trimmed = typeof nameInput.value === 'string' ? nameInput.value.trim() : ''
      if (!trimmed) {
        ElMessage.warning('机器人名称不能为空')
        return
      }
      if (trimmed.length > 32) {
        ElMessage.warning('机器人名称过长（最多32个字符）')
        return
      }
      try {
        if (!(await ensureOnlineMode('保存机器人名称'))) return
        savingName.value = true
        const data = await botAdminApi.updateProfile({
          name: trimmed,
          baseUpdatedAt: bot.value.updated_at,
        })
        if (!data || !data.success || !data.bot) {
          ElMessage.error(data && data.message ? data.message : '保存名称失败')
          return
        }
        applyBotProfileResponse(data)
        ElMessage.success('机器人名称已更新')
      } catch (error) {
        if (error?.response?.status === 409) {
          ElMessage.error('资料已在其他设备修改，请刷新后重试')
        } else if (error?.response?.status === 403) {
          ElMessage.error('无权限操作机器人资料')
        } else {
          ElMessage.error('保存名称失败，请稍后重试')
        }
      } finally {
        savingName.value = false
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
                const croppedFile = new File([blob], `bot-avatar.${ext}`, { type: outputType })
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
        if (event.target) event.target.value = ''
        return
      }
      const maxSize = 2 * 1024 * 1024
      if (file.size > maxSize) {
        ElMessage.warning('头像文件过大，请选择不超过 2MB 的图片')
        if (event.target) event.target.value = ''
        return
      }
      try {
        if (!(await ensureOnlineMode('上传机器人头像'))) return
        avatarUploading.value = true
        uploadProgress.value = 0
        const cropped = await cropImageToSquare(file, 256)
        if (previewObjectUrl) {
          URL.revokeObjectURL(previewObjectUrl)
          previewObjectUrl = null
        }
        previewObjectUrl = URL.createObjectURL(cropped)
        avatarPreview.value = previewObjectUrl
        const data = await botAdminApi.updateProfile({
          file: cropped,
          baseUpdatedAt: bot.value.updated_at,
          onProgress: (progressEvent) => {
            const total = progressEvent && progressEvent.total ? progressEvent.total : 0
            const loaded = progressEvent && progressEvent.loaded ? progressEvent.loaded : 0
            if (!total) {
              uploadProgress.value = 0
              return
            }
            const pct = Math.round((loaded / total) * 100)
            uploadProgress.value = Math.max(0, Math.min(100, pct))
          },
        })
        if (!data || !data.success || !data.bot) {
          ElMessage.error(data && data.message ? data.message : '上传头像失败')
          return
        }
        applyBotProfileResponse(data)
        uploadProgress.value = 100
        ElMessage.success('机器人头像已更新')
      } catch (error) {
        if (error?.response?.status === 409) {
          ElMessage.error('资料已在其他设备修改，请刷新后重试')
        } else if (error?.response?.status === 403) {
          ElMessage.error('无权限操作机器人资料')
        } else if (error?.response?.status === 401) {
          ElMessage.error('会话已过期，请重新登录')
          router.push('/login')
        } else {
          ElMessage.error('上传头像失败，请稍后重试')
        }
      } finally {
        avatarUploading.value = false
        if (event.target) event.target.value = ''
      }
    }

    const handleAuthSessionExpired = () => {
      ElMessage.error('登录会话已过期，请重新登录')
      router.push('/login')
    }

    onMounted(async () => {
      unsubscribeAuthState = subscribeAuthState(() => {}, { immediate: false })
      window.addEventListener('authSessionExpired', handleAuthSessionExpired)
      await handleRefresh()
    })

    onUnmounted(() => {
      if (unsubscribeAuthState) {
        unsubscribeAuthState()
        unsubscribeAuthState = null
      }
      window.removeEventListener('authSessionExpired', handleAuthSessionExpired)
      if (previewObjectUrl) {
        URL.revokeObjectURL(previewObjectUrl)
        previewObjectUrl = null
      }
    })

    return {
      pageTitleStyle,
      loading,
      savingName,
      avatarUploading,
      uploadProgress,
      avatarInputRef,
      logsLoading,
      changeLogs,
      bot,
      nameInput,
      avatarPreview,
      botNameInitial,
      formatDateTime,
      handleRefresh,
      handleSaveName,
      triggerAvatarSelect,
      handleAvatarFileChange,
      handleLoadMoreLogs,
      handleRefreshLogs,
    }
  },
}
</script>

<style scoped>
.bot-manager-container {
  padding: 16px;
  min-height: 100vh;
  background: linear-gradient(135deg, #0f172a 0%, #111827 100%);
  color: #e5e7eb;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-rendering: geometricPrecision;
}

.bot-manager-inner {
  max-width: 980px;
  margin: 0 auto;
}

.bot-main-card,
.bot-form-card,
.bot-logs-card {
  --el-text-color-primary: #f1f5f9;
  --el-text-color-regular: rgba(241, 245, 249, 0.9);
  --el-text-color-secondary: rgba(241, 245, 249, 0.78);
  --el-border-color: rgba(148, 163, 184, 0.22);
  --el-border-color-light: rgba(148, 163, 184, 0.18);
  --el-fill-color-blank: rgba(15, 23, 42, 0.72);
  --el-fill-color-light: rgba(15, 23, 42, 0.72);
  --el-fill-color: rgba(15, 23, 42, 0.72);
  --el-bg-color: rgba(15, 23, 42, 0.72);
}

:deep(.bot-main-card.el-card),
:deep(.bot-form-card.el-card),
:deep(.bot-logs-card.el-card) {
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.18);
}

:deep(.bot-main-card .el-card__body),
:deep(.bot-form-card .el-card__body),
:deep(.bot-logs-card .el-card__body) {
  color: rgba(241, 245, 249, 0.92);
}

.bot-manager-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.bot-manager-header h1 {
  font-weight: 700;
  letter-spacing: 0.2px;
}

.bot-manager-content {
  display: grid;
  grid-template-columns: 1fr;
  gap: 14px;
}

.bot-info-header {
  display: flex;
  align-items: center;
  gap: 16px;
}

.avatar-circle {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  font-size: 28px;
  font-weight: 700;
}

.avatar-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.bot-name {
  font-size: 18px;
  font-weight: 700;
  margin-bottom: 6px;
}

.bot-meta {
  font-size: 13px;
  color: rgba(241, 245, 249, 0.85);
}

.card-title {
  font-size: 14px;
  font-weight: 700;
  margin-bottom: 10px;
  color: rgba(241, 245, 249, 0.96);
}

.avatar-upload {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.avatar-preview-box {
  width: 104px;
  height: 104px;
  border-radius: 16px;
  overflow: hidden;
  border: 1px dashed rgba(229, 231, 235, 0.35);
  background: rgba(255, 255, 255, 0.04);
  cursor: pointer;
  position: relative;
}

.avatar-preview-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-preview-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.avatar-preview-text {
  font-size: 13px;
  color: rgba(241, 245, 249, 0.85);
}

.avatar-upload-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 12px;
  background: rgba(0, 0, 0, 0.45);
}

.avatar-upload-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.avatar-upload-tips {
  font-size: 13px;
  color: rgba(241, 245, 249, 0.85);
}

.avatar-file-input {
  display: none;
}

@media (min-width: 860px) {
  .bot-manager-content {
    grid-template-columns: 1fr 1fr;
    align-items: start;
  }

  .bot-logs-card {
    grid-column: 1 / -1;
  }
}

.logs-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  margin-top: 10px;
}

.log-diff {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.log-line {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.log-key {
  font-weight: 700;
  width: 76px;
  color: rgba(241, 245, 249, 0.92);
}

.log-before,
.log-after {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
  font-size: 13px;
  color: rgba(241, 245, 249, 0.86);
  word-break: break-all;
}

.log-arrow {
  color: rgba(241, 245, 249, 0.72);
}

:deep(.bot-form-card .el-form-item__label) {
  color: rgba(241, 245, 249, 0.9);
  font-weight: 600;
}

:deep(.bot-form-card .el-input__wrapper) {
  background: rgba(2, 6, 23, 0.35);
  box-shadow: 0 0 0 1px rgba(148, 163, 184, 0.22) inset;
}

:deep(.bot-form-card .el-input__inner) {
  color: rgba(241, 245, 249, 0.96);
}

:deep(.bot-logs-card .el-table) {
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: transparent;
  --el-table-text-color: rgba(241, 245, 249, 0.9);
  --el-table-header-text-color: rgba(241, 245, 249, 0.96);
  --el-table-border-color: rgba(148, 163, 184, 0.18);
  --el-table-row-hover-bg-color: rgba(148, 163, 184, 0.08);
}

:deep(.bot-logs-card .el-table th.el-table__cell) {
  background: rgba(2, 6, 23, 0.2);
}

:deep(.bot-logs-card .el-table td.el-table__cell) {
  background: transparent;
}
</style>
