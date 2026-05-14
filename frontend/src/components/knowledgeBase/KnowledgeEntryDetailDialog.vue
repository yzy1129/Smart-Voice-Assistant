<template>
  <el-dialog
    :model-value="modelValue"
    title="知识详情"
    width="860px"
    class="knowledge-dialog"
    :fullscreen="fullscreen"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="entry" class="knowledge-detail">
      <div class="detail-header">
        <h2 class="detail-title">{{ entry.title }}</h2>
        <div class="detail-meta">
          <el-tag class="category-tag">{{ entry.category }}</el-tag>
          <span class="detail-time">{{ formatDate(entry.createdAt) }}</span>
          <span class="detail-updated">更新于: {{ formatDate(entry.updatedAt) }}</span>
        </div>
      </div>

      <div class="detail-tags">
        <el-tag v-for="tag in entry.tags || []" :key="tag" size="small">
          {{ tag }}
        </el-tag>
      </div>

      <div class="detail-content" v-html="contentHtml"></div>
    </div>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">关闭</el-button>
      <el-button v-if="entry" type="primary" @click="$emit('edit', entry)">编辑</el-button>
    </template>
  </el-dialog>
</template>

<script>
import { computed } from 'vue'
import { renderMarkdownSafeHtml } from './markdown'

export default {
  name: 'KnowledgeEntryDetailDialog',
  props: {
    modelValue: {
      type: Boolean,
      default: false,
    },
    entry: {
      type: Object,
      default: null,
    },
    fullscreen: {
      type: Boolean,
      default: false,
    },
  },
  emits: ['update:modelValue', 'edit'],
  setup(props) {
    const contentHtml = computed(() => renderMarkdownSafeHtml(props.entry?.content || ''))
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

    return { contentHtml, formatDate }
  },
}
</script>

<style scoped>
.detail-content :deep(pre) {
  background: rgba(0, 0, 0, 0.45);
  padding: 10px;
  border-radius: 10px;
  overflow: auto;
}

.detail-content :deep(code) {
  background: rgba(0, 0, 0, 0.35);
  padding: 2px 6px;
  border-radius: 6px;
}

.detail-content :deep(a) {
  color: var(--primary-color);
}
</style>
