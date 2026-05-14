<template>
  <div class="md-editor">
    <div class="md-toolbar">
      <el-button-group>
        <el-button size="small" @click="wrapSelection('**', '**')">加粗</el-button>
        <el-button size="small" @click="wrapSelection('*', '*')">斜体</el-button>
        <el-button size="small" @click="wrapSelection('`', '`')">行内代码</el-button>
        <el-button size="small" @click="insertHeading">标题</el-button>
        <el-button size="small" @click="insertList">列表</el-button>
        <el-button size="small" @click="insertCodeBlock">代码块</el-button>
      </el-button-group>
      <el-switch v-model="showPreview" active-text="预览" inactive-text="编辑" />
    </div>

    <div class="md-body" :class="{ preview: showPreview }">
      <el-input
        v-show="!showPreview"
        ref="textareaRef"
        class="md-input"
        :model-value="modelValue"
        type="textarea"
        :rows="rows"
        placeholder="支持 Markdown：# 标题、**加粗**、*斜体*、`代码`、```代码块```、- 列表"
        @update:model-value="$emit('update:modelValue', $event)"
      />
      <div v-show="showPreview" class="md-preview" v-html="previewHtml"></div>
    </div>
  </div>
</template>

<script>
import { computed, ref } from 'vue'
import { renderMarkdownSafeHtml } from './markdown'

export default {
  name: 'MarkdownEditor',
  props: {
    modelValue: {
      type: String,
      default: '',
    },
    rows: {
      type: Number,
      default: 12,
    },
  },
  emits: ['update:modelValue'],
  setup(props, { emit }) {
    const textareaRef = ref(null)
    const showPreview = ref(false)

    const previewHtml = computed(() => renderMarkdownSafeHtml(props.modelValue))

    const getTextarea = () => {
      const el = textareaRef.value?.textarea
      return el || null
    }

    const replaceSelection = (before, after) => {
      const el = getTextarea()
      if (!el) return
      const value = props.modelValue || ''
      const start = el.selectionStart ?? 0
      const end = el.selectionEnd ?? 0
      const selected = value.slice(start, end)
      const next = value.slice(0, start) + before + selected + after + value.slice(end)
      emit('update:modelValue', next)
      requestAnimationFrame(() => {
        el.focus()
        const nextStart = start + before.length
        const nextEnd = nextStart + selected.length
        el.setSelectionRange(nextStart, nextEnd)
      })
    }

    const wrapSelection = (before, after) => {
      replaceSelection(before, after)
    }

    const insertHeading = () => {
      const el = getTextarea()
      if (!el) return
      const value = props.modelValue || ''
      const start = el.selectionStart ?? 0
      const lineStart = value.lastIndexOf('\n', start - 1) + 1
      const next = value.slice(0, lineStart) + '# ' + value.slice(lineStart)
      emit('update:modelValue', next)
      requestAnimationFrame(() => {
        el.focus()
        el.setSelectionRange(start + 2, start + 2)
      })
    }

    const insertList = () => {
      const el = getTextarea()
      if (!el) return
      const value = props.modelValue || ''
      const start = el.selectionStart ?? 0
      const end = el.selectionEnd ?? 0
      const selected = value.slice(start, end) || '列表项'
      const lines = selected.split(/\r?\n/).map((x) => `- ${x}`)
      const next = value.slice(0, start) + lines.join('\n') + value.slice(end)
      emit('update:modelValue', next)
      requestAnimationFrame(() => {
        el.focus()
      })
    }

    const insertCodeBlock = () => {
      const value = props.modelValue || ''
      const block = `\n\`\`\`\n\n\`\`\`\n`
      emit('update:modelValue', value + block)
      const el = getTextarea()
      if (!el) return
      requestAnimationFrame(() => {
        el.focus()
        el.setSelectionRange(value.length + 5, value.length + 5)
      })
    }

    return {
      textareaRef,
      showPreview,
      previewHtml,
      wrapSelection,
      insertHeading,
      insertList,
      insertCodeBlock,
    }
  },
}
</script>

<style scoped>
.md-editor {
  width: 100%;
}

.md-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.md-body {
  width: 100%;
}

.md-input :deep(textarea) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

.md-preview {
  min-height: 240px;
  padding: 12px;
  border: 1px solid rgba(68, 174, 255, 0.3);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.06);
  color: #ffffff;
  overflow: auto;
}

.md-preview :deep(a) {
  color: var(--primary-color);
}

.md-preview :deep(code) {
  background: rgba(0, 0, 0, 0.35);
  padding: 2px 6px;
  border-radius: 6px;
}

.md-preview :deep(pre) {
  background: rgba(0, 0, 0, 0.45);
  padding: 10px;
  border-radius: 10px;
  overflow: auto;
}

.md-preview :deep(h1),
.md-preview :deep(h2),
.md-preview :deep(h3),
.md-preview :deep(h4),
.md-preview :deep(h5),
.md-preview :deep(h6) {
  margin: 10px 0 6px;
}

.md-preview :deep(ul) {
  padding-left: 18px;
}
</style>
