<template>
  <div class="knowledge-container">
    <div class="kb-header" :style="kbHeaderStyle">
      <el-icon @click="goBack" class="back-icon"><ArrowLeft /></el-icon>
      <h1 class="page-title" :style="pageTitleStyle">本地知识库</h1>
      <div class="header-right">
        <KnowledgeSyncStatus :status="syncStatus" @click="handleSyncClick" />
        <el-input v-model="searchQuery" placeholder="搜索知识..." class="search-input"></el-input>
        <el-button type="primary" @click="openAddDialog()" class="add-button">
          <el-icon><Plus /></el-icon>
          添加知识
        </el-button>
      </div>
    </div>

    <div class="knowledge-content">
      <el-alert
        v-if="syncStatus.lastError"
        type="error"
        :title="syncStatus.lastError"
        :closable="false"
        show-icon
        class="inline-alert"
      />

      <div class="knowledge-stats">
        <div class="stat-card">
          <div class="stat-number">{{ totalKnowledge }}</div>
          <div class="stat-label">知识总数</div>
        </div>
        <div class="stat-card">
          <div class="stat-number">{{ recentKnowledge }}</div>
          <div class="stat-label">本周新增</div>
        </div>
        <div class="stat-card">
          <div class="stat-number">{{ knowledgeCategories.length }}</div>
          <div class="stat-label">知识分类</div>
        </div>
      </div>

      <div v-if="isLoading" class="loading-area">
        <el-skeleton :rows="6" animated />
      </div>

      <template v-else>
        <div class="category-filter">
          <el-button
            v-for="category in ['全部', ...knowledgeCategories]"
            :key="category"
            :class="{ active: selectedCategory === category }"
            @click="selectedCategory = category"
            size="small"
          >
            {{ category }}
          </el-button>
        </div>

        <div v-if="filteredTotal === 0" class="empty-knowledge">
          <el-icon class="empty-icon"><Document /></el-icon>
          <p>暂无知识条目</p>
          <el-button type="primary" @click="openAddDialog()">添加第一条知识</el-button>
        </div>

        <div v-else class="knowledge-list">
          <div v-for="item in paginatedKnowledge" :key="item.id" class="knowledge-item">
            <div class="knowledge-item-header">
              <div class="knowledge-title">{{ item.title }}</div>
              <div class="knowledge-meta">
                <el-tag size="small" class="category-tag">{{ item.category }}</el-tag>
                <span class="update-time">{{ formatDate(item.updatedAt) }}</span>
              </div>
            </div>

            <div class="knowledge-content-preview">{{ truncateText(item.content, 150) }}</div>

            <div class="knowledge-actions">
              <el-button size="small" @click="viewKnowledge(item)">
                <el-icon><View /></el-icon>
                查看
              </el-button>
              <el-button size="small" @click="editKnowledge(item)">
                <el-icon><Edit /></el-icon>
                编辑
              </el-button>
              <el-button size="small" type="danger" :loading="isMutating" @click="deleteKnowledge(item.id)">
                <el-icon><Delete /></el-icon>
                删除
              </el-button>
            </div>
          </div>
        </div>

        <div v-if="filteredTotal > 0" class="pagination">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next, jumper"
            :total="filteredTotal"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          ></el-pagination>
        </div>
      </template>
    </div>

    <KnowledgeEntryFormDialog
      v-model="showFormDialog"
      :entry="editingEntry"
      :categories="knowledgeCategories"
      :loading="isMutating"
      :fullscreen="isMobile"
      :initial-draft="initialDraft"
      @submit="handleSubmit"
    />

    <KnowledgeEntryDetailDialog
      v-model="showDetailDialog"
      :entry="currentKnowledge"
      :fullscreen="isMobile"
      @edit="handleEditFromDetail"
    />

    <KnowledgeConflictDialog
      v-model="showConflictDialog"
      :conflicts="conflicts"
      :fullscreen="isMobile"
      :loading="isMutating"
      @resolve="handleResolveConflict"
    />

    <div v-if="showNotification" class="notification" :class="notificationType">
      <div class="notification-content">
        <el-icon class="notification-icon"><InfoFilled /></el-icon>
        <div class="notification-text">
          <h3>{{ notificationTitle }}</h3>
          <p>{{ notificationMessage }}</p>
        </div>
        <el-icon @click="closeNotification" class="close-icon"><Close /></el-icon>
      </div>
    </div>
  </div>
</template>

<script>
import { computed, onMounted, onUnmounted, ref, watch, inject } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Close, Delete, Document, Edit, InfoFilled, Plus, View } from '@element-plus/icons-vue'
import KnowledgeConflictDialog from '@/components/knowledgeBase/KnowledgeConflictDialog.vue'
import KnowledgeEntryDetailDialog from '@/components/knowledgeBase/KnowledgeEntryDetailDialog.vue'
import KnowledgeEntryFormDialog from '@/components/knowledgeBase/KnowledgeEntryFormDialog.vue'
import KnowledgeSyncStatus from '@/components/knowledgeBase/KnowledgeSyncStatus.vue'
import { useKnowledgeBaseStore } from '@/features/knowledgeBase/useKnowledgeBaseStore'

export default {
  name: 'KnowledgeBase',
  components: {
    ArrowLeft,
    Close,
    Delete,
    Document,
    Edit,
    InfoFilled,
    Plus,
    View,
    KnowledgeConflictDialog,
    KnowledgeEntryDetailDialog,
    KnowledgeEntryFormDialog,
    KnowledgeSyncStatus,
  },
  setup() {
    const router = useRouter()
    const route = useRoute()
    const store = useKnowledgeBaseStore()

    const showFormDialog = ref(false)
    const showDetailDialog = ref(false)
    const showConflictDialog = ref(false)
    const editingEntry = ref(null)
    const currentKnowledge = ref(null)
    const initialDraft = ref(null)
    const isMobile = ref(false)

    const showNotification = ref(false)
    const notificationTitle = ref('')
    const notificationMessage = ref('')
    const notificationType = ref('success')
    const injectedTheme = inject('currentTheme', ref('#00ffff'))
    const kbHeaderStyle = computed(() => ({
      borderBottom: `1px solid ${injectedTheme.value}55`
    }))
    const pageTitleStyle = computed(() => ({
      color: injectedTheme.value
    }))

    const goBack = () => router.back()

    const formatDate = (dateStr) => {
      const date = new Date(dateStr)
      if (Number.isNaN(date.getTime())) return ''
      return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
    }

    const truncateText = (text, maxLength) => {
      const safe = typeof text === 'string' ? text : ''
      if (safe.length <= maxLength) return safe
      return safe.substring(0, maxLength) + '...'
    }

    const showNotificationMessage = (title, message, type = 'success') => {
      notificationTitle.value = title
      notificationMessage.value = message
      notificationType.value = type
      showNotification.value = true
      window.setTimeout(() => {
        showNotification.value = false
      }, 3000)
    }

    const closeNotification = () => {
      showNotification.value = false
    }

    const openAddDialog = (draft = null) => {
      editingEntry.value = null
      initialDraft.value = draft
      showFormDialog.value = true
    }

    const editKnowledge = (item) => {
      editingEntry.value = item
      initialDraft.value = null
      showFormDialog.value = true
    }

    const viewKnowledge = (item) => {
      currentKnowledge.value = item
      showDetailDialog.value = true
    }

    const handleEditFromDetail = (entry) => {
      showDetailDialog.value = false
      editKnowledge(entry)
    }

    const deleteKnowledge = async (id) => {
      try {
        await ElMessageBox.confirm('确定要删除这个知识条目吗？', '确认删除', {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning',
        })
        await store.deleteEntry(id)
        showNotificationMessage('成功', '知识已删除', 'success')
      } catch (error) {
        if (error === 'cancel' || String(error).includes('cancel')) return
        showNotificationMessage('错误', error?.message || '删除知识失败', 'error')
      }
    }

    const handleSubmit = async (payload) => {
      try {
        if (editingEntry.value?.id) {
          await store.updateEntry(editingEntry.value.id, payload)
          showNotificationMessage('成功', '知识已更新', 'success')
        } else {
          await store.addEntry(payload)
          showNotificationMessage('成功', '知识已添加', 'success')
        }
        showFormDialog.value = false
      } catch (error) {
        showNotificationMessage('错误', error?.message || '保存知识失败', 'error')
      }
    }

    const handleSyncClick = async () => {
      if (store.syncStatus.value.conflictCount > 0) {
        showConflictDialog.value = true
        return
      }
      try {
        if (store.syncStatus.value.mode === 'local') {
          await store.refreshFromLocalService()
          showNotificationMessage('成功', '已刷新本地知识库', 'success')
          return
        }
        await store.flushPendingOps()
        await store.refreshFromBackend()
        showNotificationMessage('成功', '已同步知识库', 'success')
      } catch (error) {
        showNotificationMessage('错误', error?.message || '同步失败', 'error')
      }
    }

    const handleResolveConflict = async (conflictId, strategy) => {
      try {
        await store.resolveConflict(conflictId, strategy)
        showNotificationMessage('成功', '已处理冲突', 'success')
      } catch (error) {
        showNotificationMessage('错误', error?.message || '冲突处理失败', 'error')
      }
    }

    const handleSizeChange = (size) => {
      store.pageSize.value = size
      store.currentPage.value = 1
    }

    const handleCurrentChange = (current) => {
      store.currentPage.value = current
    }

    const handleRouteParams = () => {
      const newFlag = route.query.new
      const text = route.query.text
      if (newFlag === 'true') {
        const draft = { title: '', category: '', content: '', tags: [] }
        if (typeof text === 'string' && text.length) {
          const content = decodeURIComponent(text)
          draft.title = content.substring(0, 30).trim()
          draft.content = content
        }
        openAddDialog(draft)
      }
    }

    const handleResize = () => {
      isMobile.value = window.matchMedia?.('(max-width: 768px)')?.matches || window.innerWidth <= 768
    }

    onMounted(() => {
      handleResize()
      window.addEventListener('resize', handleResize)
      store.start()
    })

    onUnmounted(() => {
      window.removeEventListener('resize', handleResize)
      store.stop()
    })

    watch([store.searchQuery, store.selectedCategory], () => {
      store.currentPage.value = 1
    })

    watch(() => route.query, handleRouteParams, { immediate: true })

    return {
      showFormDialog,
      showDetailDialog,
      showConflictDialog,
      editingEntry,
      currentKnowledge,
      initialDraft,
      isMobile,
      showNotification,
      notificationTitle,
      notificationMessage,
      notificationType,
      closeNotification,
      goBack,
      openAddDialog,
      editKnowledge,
      viewKnowledge,
      deleteKnowledge,
      handleEditFromDetail,
      handleSubmit,
      handleSyncClick,
      handleResolveConflict,
      handleSizeChange,
      handleCurrentChange,
      formatDate,
      truncateText,
      searchQuery: store.searchQuery,
      selectedCategory: store.selectedCategory,
      currentPage: store.currentPage,
      pageSize: store.pageSize,
      totalKnowledge: store.totalKnowledge,
      recentKnowledge: store.recentKnowledge,
      knowledgeCategories: store.knowledgeCategories,
      filteredTotal: store.filteredTotal,
      paginatedKnowledge: store.paginatedKnowledge,
      isLoading: store.isLoading,
      isMutating: store.isMutating,
      conflicts: store.conflicts,
      syncStatus: store.syncStatus,
      kbHeaderStyle,
      pageTitleStyle,
    }
  },
}
</script>

<style>
.knowledge-container {
  width: 100%;
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(135deg, #0a0a1a 0%, #1a1a2e 100%);
  color: #ffffff;
  position: relative;
}

.kb-header {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 15px 20px;
  background: rgba(26, 26, 46, 0.8);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid rgba(68, 174, 255, 0.2);
  z-index: 10;
}

.back-icon {
  font-size: 24px;
  color: var(--primary-color);
  cursor: pointer;
  transition: color 0.3s;
}

.back-icon:hover {
  color: #409eff;
}

.page-title {
  font-size: 24px;
  font-weight: bold;
  color: #ffffff;
  margin: 0;
}

.header-right {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 15px;
  flex-wrap: wrap;
}

.theme-button {
  background: linear-gradient(135deg, #8a2be2, #6a0dad);
  border: none;
  color: #ffffff;
  border-radius: 20px;
  padding: 8px 20px;
  font-weight: bold;
  transition: all 0.3s;
  display: flex;
  align-items: center;
  gap: 5px;
}

.search-input {
  width: 300px;
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(68, 174, 255, 0.3);
  border-radius: 20px;
}

.add-button {
  background: linear-gradient(45deg, var(--primary-color), #409eff);
  border: none;
  color: #0a0a1a;
  border-radius: 20px;
  padding: 8px 20px;
  font-weight: bold;
  transition: all 0.3s;
  display: flex;
  align-items: center;
  gap: 5px;
}

.knowledge-content {
  flex: 1;
  padding: 20px;
  overflow-y: auto;
}

.inline-alert {
  margin-bottom: 15px;
}

.knowledge-stats {
  display: flex;
  gap: 20px;
  margin-bottom: 30px;
}

.stat-card {
  flex: 1;
  background: rgba(26, 26, 46, 0.8);
  border: 1px solid rgba(68, 174, 255, 0.2);
  border-radius: 15px;
  padding: 20px;
  text-align: center;
  transition: all 0.3s;
}

.stat-number {
  font-size: 36px;
  font-weight: bold;
  color: var(--primary-color);
  margin-bottom: 10px;
}

.stat-label {
  font-size: 16px;
  color: #8884d8;
}

.category-filter {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}

.category-filter .el-button {
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(68, 174, 255, 0.3);
  color: var(--primary-color);
  border-radius: 20px;
}

.category-filter .el-button.active {
  background: var(--primary-color);
  color: #0a0a1a;
}

.empty-knowledge {
  height: 50vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 20px;
  color: #8884d8;
}

.empty-icon {
  font-size: 80px;
  opacity: 0.3;
}

.knowledge-list {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.knowledge-item {
  background: rgba(26, 26, 46, 0.8);
  border: 1px solid rgba(68, 174, 255, 0.2);
  border-radius: 15px;
  padding: 20px;
}

.knowledge-item-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 15px;
}

.knowledge-title {
  font-size: 20px;
  font-weight: bold;
  color: #ffffff;
  margin: 0;
  flex: 1;
  margin-right: 20px;
}

.knowledge-meta {
  display: flex;
  align-items: center;
  gap: 10px;
}

.category-tag {
  background: rgba(68, 174, 255, 0.2);
  border-color: var(--primary-color);
  color: var(--primary-color);
}

.update-time {
  font-size: 12px;
  color: #8884d8;
}

.knowledge-content-preview {
  font-size: 14px;
  color: #b0b0b0;
  line-height: 1.6;
  margin-bottom: 15px;
  white-space: pre-wrap;
}

.knowledge-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.pagination {
  margin-top: 30px;
  display: flex;
  justify-content: center;
}

.notification {
  position: fixed;
  right: 18px;
  bottom: 18px;
  z-index: 3000;
  width: min(420px, calc(100vw - 36px));
}

.notification-content {
  display: flex;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid rgba(68, 174, 255, 0.2);
  background: rgba(26, 26, 46, 0.95);
}

.notification.success .notification-content {
  border-color: rgba(var(--theme-rgb), 0.35);
}

.notification.error .notification-content {
  border-color: rgba(255, 64, 129, 0.35);
}

.notification-icon {
  color: var(--primary-color);
  font-size: 18px;
  margin-top: 2px;
}

.notification-text h3 {
  margin: 0;
  font-size: 14px;
  color: #ffffff;
}

.notification-text p {
  margin: 4px 0 0;
  font-size: 12px;
  color: #b0b0b0;
}

.close-icon {
  cursor: pointer;
  color: #8884d8;
  margin-left: auto;
}

@media (max-width: 768px) {
  .knowledge-stats {
    flex-wrap: wrap;
  }

  .stat-card {
    min-width: calc(50% - 10px);
  }

  .search-input {
    width: 100%;
    max-width: 300px;
  }

  .kb-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .header-right {
    width: 100%;
    margin-left: 0;
  }

  .knowledge-item-header {
    flex-direction: column;
    gap: 8px;
  }

  .knowledge-title {
    font-size: 18px;
  }
}
</style>
