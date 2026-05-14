<template>
  <div class="user-admin-container">
    <div class="user-admin-header">
      <div class="title">
        <h1>用户管理</h1>
        <span class="subtitle">仅管理员可见，用于查看和编辑所有注册用户</span>
      </div>
      <div class="actions">
        <el-button type="default" @click="goBack">
          返回
        </el-button>
        <el-button type="primary" :loading="loading" @click="loadUsers">
          刷新
        </el-button>
      </div>
    </div>

    <div v-if="!isAuthorized" class="unauthorized">
      <el-empty description="当前账号无权访问用户管理，请使用管理员账号登录" />
    </div>

    <div v-else class="user-admin-content">
      <el-table
        :data="users"
        row-key="id"
        border
        stripe
        height="480"
        @row-dblclick="handleRowDblClick"
        class="user-table"
      >
        <el-table-column prop="id" label="用户ID" min-width="160">
          <template #default="scope">
            <span>{{ displayUserId(scope.row) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="nickname" label="昵称" min-width="120">
          <template #default="scope">
            <span>{{ scope.row.id === 'admin' ? '管理员' : (scope.row.nickname || '') }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱" min-width="160" />
        <el-table-column prop="phone" label="手机号" min-width="140" />
        <el-table-column prop="created_at" label="创建时间" min-width="170">
          <template #default="scope">
            <span>{{ formatDateTime(scope.row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="last_login_at" label="最近登录" min-width="170">
          <template #default="scope">
            <span>{{ formatDateTime(scope.row.last_login_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="scope">
            <el-button type="primary" link @click="openEdit(scope.row)">
              编辑
            </el-button>
            <el-button type="danger" link @click="handleDelete(scope.row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          background
          layout="prev, pager, next"
          :total="total"
          :page-size="pageSize"
          :current-page="page"
          @current-change="handlePageChange"
        />
      </div>

      <el-dialog
        v-model="editVisible"
        title="编辑用户信息"
        width="480px"
      >
        <el-form :model="editForm" label-width="90px">
          <el-form-item label="用户ID">
            <el-input v-model="editForm.id" disabled />
          </el-form-item>
          <el-form-item label="昵称">
            <el-input v-model="editForm.nickname" />
          </el-form-item>
          <el-form-item label="邮箱">
            <el-input v-model="editForm.email" />
          </el-form-item>
          <el-form-item label="手机号">
            <el-input v-model="editForm.phone" />
          </el-form-item>
          <el-form-item label="头像地址">
            <el-input v-model="editForm.avatar_url" />
          </el-form-item>
          <el-form-item label="新密码">
            <el-input v-model="editForm.new_password" type="password" autocomplete="new-password" />
          </el-form-item>
          <el-form-item label="最近更新">
            <el-input v-model="editForm.base_updated_at" disabled />
          </el-form-item>
        </el-form>
        <template #footer>
          <span class="dialog-footer">
            <el-button @click="editVisible = false">取消</el-button>
            <el-button type="primary" :loading="saving" @click="handleSave">
              保存
            </el-button>
          </span>
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import 'element-plus/theme-chalk/el-message.css'
import 'element-plus/theme-chalk/el-message-box.css'
import { getAuthState, userAdminApi, updateOnlineStatus, getIsOnline, getAppMode, setPostLoginRedirect } from '../utils/api.js'

export default {
  name: 'UserAdmin',
  setup() {
    const router = useRouter()
    const loading = ref(false)
    const saving = ref(false)
    const isAuthorized = ref(false)
    const currentUser = ref(null)
    const users = ref([])
    const page = ref(1)
    const pageSize = ref(50)
    const total = ref(0)
    const editVisible = ref(false)
    const editForm = reactive({
      id: '',
      nickname: '',
      email: '',
      phone: '',
      avatar_url: '',
      new_password: '',
      base_updated_at: null,
    })

    const ensureAuthorized = async () => {
      const { user } = getAuthState()
      currentUser.value = user || null
      if (!user || !user.id) {
        setPostLoginRedirect('/admin/users')
        router.push('/login')
        return false
      }
      if (user.id !== 'admin') {
        isAuthorized.value = false
        ElMessage.error('当前账号无权访问用户管理')
        router.push('/')
        return false
      }
      const mode = getAppMode()
      if (mode !== 'online') {
        ElMessage.warning('用户管理仅在在线模式下可用，请切换到在线模式')
        return false
      }
      await updateOnlineStatus()
      if (!getIsOnline()) {
        ElMessage.error('后端连接不可用，无法加载用户列表')
        return false
      }
      isAuthorized.value = true
      return true
    }

    const loadUsers = async () => {
      if (loading.value) return
      loading.value = true
      try {
        const ok = await ensureAuthorized()
        if (!ok) {
          loading.value = false
          return
        }
        const offset = (page.value - 1) * pageSize.value
        const data = await userAdminApi.listUsers({ limit: pageSize.value, offset })
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '获取用户列表失败')
          return
        }
        users.value = Array.isArray(data.items) ? data.items : []
        total.value = offset + users.value.length
      } catch (error) {
        ElMessage.error('获取用户列表失败，请稍后重试')
        console.error(error)
      } finally {
        loading.value = false
      }
    }

    const handlePageChange = (nextPage) => {
      page.value = nextPage
      loadUsers()
    }

    const openEdit = (row) => {
      if (!row) return
      editForm.id = row.id || ''
      editForm.nickname = row.nickname || ''
      editForm.email = row.email || ''
      editForm.phone = row.phone || ''
      editForm.avatar_url = row.avatar_url || ''
      editForm.new_password = ''
      editForm.base_updated_at = row.updated_at || null
      editVisible.value = true
    }

    const handleRowDblClick = (row) => {
      openEdit(row)
    }

    const handleDelete = async (row) => {
      if (!row || !row.id) return

      try {
        await ElMessageBox.confirm(
          `确定要删除用户 "${row.nickname || row.id}" 吗？此操作不可恢复，将删除该用户的所有数据。`,
          '警告',
          {
            confirmButtonText: '确定删除',
            cancelButtonText: '取消',
            type: 'warning',
            confirmButtonClass: 'el-button--danger',
          }
        )

        const data = await userAdminApi.deleteUser(row.id)
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '删除失败')
          return
        }
        if (data && data.data && data.data.message) {
          ElMessage.success(data.data.message)
        } else {
          ElMessage.success('用户已删除')
        }

        users.value = users.value.filter((u) => u.id !== row.id)
        total.value = Math.max(0, total.value - 1)
      } catch (error) {
        if (error !== 'cancel') {
          if (error.response && error.response.status === 404) {
            ElMessage.success('用户已删除')
            users.value = users.value.filter((u) => u.id !== row.id)
            total.value = Math.max(0, total.value - 1)
            return
          }
          ElMessage.error('删除操作失败')
          console.error(error)
        }
      }
    }

    const handleSave = async () => {
      if (!editForm.id) return
      if (saving.value) return
      saving.value = true
      try {
        const payload = {
          nickname: editForm.nickname || null,
          email: editForm.email || null,
          phone: editForm.phone || null,
          avatar_url: editForm.avatar_url || null,
          base_updated_at: editForm.base_updated_at,
        }
        if (editForm.new_password && editForm.new_password.length > 0) {
          payload.new_password = editForm.new_password
        }
        const data = await userAdminApi.updateUser(editForm.id, payload)
        if (!data || !data.success) {
          ElMessage.error(data && data.message ? data.message : '保存失败')
          return
        }
        ElMessage.success('保存成功')
        editVisible.value = false
        loadUsers()
      } catch (error) {
        ElMessage.error('保存失败，请稍后重试')
        console.error(error)
      } finally {
        saving.value = false
      }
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
          minute: '2-digit',
          second: '2-digit',
        })
      } catch {
        return value
      }
    }

    const displayUserId = (row) => {
      if (!row || !row.id) return ''
      const u = currentUser.value
      if (u && u.id && row.id === u.id) {
        return u.id
      }
      return row.id
    }

    const goBack = () => {
      router.back()
    }

    onMounted(async () => {
      const ok = await ensureAuthorized()
      if (ok) {
        loadUsers()
      }
    })

    return {
      loading,
      saving,
      isAuthorized,
      users,
      page,
      pageSize,
      total,
      editVisible,
      editForm,
      loadUsers,
      handlePageChange,
      openEdit,
      handleRowDblClick,
      handleDelete,
      handleSave,
      formatDateTime,
      displayUserId,
      goBack,
    }
  },
}
</script>

<style scoped>
.user-admin-container {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.user-admin-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.user-admin-header .title h1 {
  margin: 0;
  font-size: 22px;
}

.user-admin-header .subtitle {
  display: block;
  margin-top: 4px;
  font-size: 13px;
  color: #888;
}

.user-admin-header .actions {
  display: flex;
  gap: 8px;
}

.user-admin-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.user-table {
  width: 100%;
}

.pagination {
  display: flex;
  justify-content: flex-end;
}

.unauthorized {
  margin-top: 40px;
}
</style>
