<template>
  <el-dialog
    :model-value="modelValue"
    title="同步冲突处理"
    width="860px"
    class="knowledge-dialog"
    :fullscreen="fullscreen"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="conflicts.length === 0" class="empty">
      暂无冲突
    </div>

    <el-table v-else :data="conflicts" style="width: 100%">
      <el-table-column prop="kind" label="类型" width="90">
        <template #default="{ row }">
          <el-tag :type="row.kind === 'delete' ? 'danger' : 'warning'">
            {{ row.kind === 'delete' ? '删除' : '更新' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="id" label="条目ID" width="140" />
      <el-table-column label="远端更新时间" width="180">
        <template #default="{ row }">
          {{ row.remoteEntry?.updatedAt || '' }}
        </template>
      </el-table-column>
      <el-table-column label="本地基线" width="180">
        <template #default="{ row }">
          {{ row.baseUpdatedAt || '' }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button size="small" type="primary" :loading="loading" @click="$emit('resolve', row.id, 'keepLocal')">
            保留本地
          </el-button>
          <el-button size="small" :loading="loading" @click="$emit('resolve', row.id, 'keepRemote')">
            使用远端
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script>
export default {
  name: 'KnowledgeConflictDialog',
  props: {
    modelValue: {
      type: Boolean,
      default: false,
    },
    conflicts: {
      type: Array,
      default: () => [],
    },
    fullscreen: {
      type: Boolean,
      default: false,
    },
    loading: {
      type: Boolean,
      default: false,
    },
  },
  emits: ['update:modelValue', 'resolve'],
}
</script>

<style scoped>
.empty {
  padding: 18px 6px;
  color: #8884d8;
}
</style>

