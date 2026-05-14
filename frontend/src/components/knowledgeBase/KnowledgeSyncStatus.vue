<template>
  <el-tooltip placement="bottom" effect="dark">
    <template #content>
      <div class="tip">
        <div>模式：{{ statusText }}</div>
        <div>待同步：{{ status.pendingCount }}</div>
        <div>冲突：{{ status.conflictCount }}</div>
        <div v-if="lastSyncDisplay">上次同步：{{ lastSyncDisplay }}</div>
        <div v-if="status.lastError" class="err">错误：{{ status.lastError }}</div>
      </div>
    </template>
    <el-button
      class="sync-pill"
      size="small"
      :type="pillType"
      :loading="status.isLoading || status.isSyncing"
      @click="$emit('click')"
    >
      {{ pillLabel }}
    </el-button>
  </el-tooltip>
</template>

<script>
import { computed } from 'vue'

export default {
  name: 'KnowledgeSyncStatus',
  props: {
    status: {
      type: Object,
      required: true,
    },
  },
  emits: ['click'],
  setup(props) {
    const formatIsoToLocalIso = (value) => {
      if (!value || typeof value !== 'string') return ''
      const d = new Date(value)
      if (Number.isNaN(d.getTime())) return value
      const pad = (num, len = 2) => String(num).padStart(len, '0')
      const year = d.getFullYear()
      const month = pad(d.getMonth() + 1)
      const day = pad(d.getDate())
      const hour = pad(d.getHours())
      const minute = pad(d.getMinutes())
      const second = pad(d.getSeconds())
      const ms = pad(d.getMilliseconds(), 3)
      const offsetMinutes = -d.getTimezoneOffset()
      const sign = offsetMinutes >= 0 ? '+' : '-'
      const absMinutes = Math.abs(offsetMinutes)
      const offsetHour = pad(Math.floor(absMinutes / 60))
      const offsetMinute = pad(absMinutes % 60)
      return `${year}-${month}-${day}T${hour}:${minute}:${second}.${ms}${sign}${offsetHour}:${offsetMinute}`
    }

    const statusText = computed(() => {
      if (props.status.mode === 'local') return '本地服务'
      if (props.status.mode === 'backend') return props.status.online ? '后端在线' : '后端离线'
      return '未知'
    })
    const pillType = computed(() => {
      if (props.status.conflictCount > 0) return 'danger'
      if (props.status.pendingCount > 0) return 'warning'
      if (props.status.mode === 'backend' && !props.status.online) return 'info'
      return 'success'
    })
    const pillLabel = computed(() => {
      if (props.status.conflictCount > 0) return `冲突 ${props.status.conflictCount}`
      if (props.status.pendingCount > 0) return `待同步 ${props.status.pendingCount}`
      return statusText.value
    })

    const lastSyncDisplay = computed(() => formatIsoToLocalIso(props.status.lastSyncAt))

    return { statusText, pillType, pillLabel, lastSyncDisplay }
  },
}
</script>

<style scoped>
.sync-pill {
  border-radius: 18px;
}

.tip {
  min-width: 220px;
  line-height: 1.6;
}

.err {
  color: #ffb4b4;
}
</style>
