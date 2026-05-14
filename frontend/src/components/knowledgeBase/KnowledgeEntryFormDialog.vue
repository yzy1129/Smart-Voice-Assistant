<template>
  <el-dialog
    :model-value="modelValue"
    :title="entry ? '编辑知识' : '添加知识'"
    width="860px"
    class="knowledge-dialog"
    :fullscreen="fullscreen"
    @update:model-value="$emit('update:modelValue', $event)"
    @closed="resetForm"
  >
    <el-form ref="formRef" :model="formData" label-width="80px" :rules="rules">
      <el-form-item label="标题" prop="title">
        <el-input v-model="formData.title" placeholder="请输入知识标题" maxlength="100" show-word-limit />
      </el-form-item>

      <el-form-item label="分类" prop="category">
        <el-select
          v-model="formData.category"
          placeholder="选择或输入分类"
          filterable
          allow-create
          default-first-option
        >
          <el-option v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
        </el-select>
      </el-form-item>

      <el-form-item label="标签" prop="tags">
        <div class="tag-row">
          <el-tag
            v-for="tag in formData.tags"
            :key="tag"
            closable
            :disable-transitions="false"
            @close="removeTag(tag)"
          >
            {{ tag }}
          </el-tag>
          <el-input
            v-model="inputTag"
            class="tag-input"
            placeholder="输入标签并回车"
            @keyup.enter="addTag"
          />
        </div>
      </el-form-item>

      <el-form-item label="内容" prop="content">
        <MarkdownEditor v-model="formData.content" :rows="14" />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="loading" @click="submit">保存</el-button>
    </template>
  </el-dialog>
</template>

<script>
import { computed, ref, watch } from 'vue'
import MarkdownEditor from './MarkdownEditor.vue'

export default {
  name: 'KnowledgeEntryFormDialog',
  components: { MarkdownEditor },
  props: {
    modelValue: {
      type: Boolean,
      default: false,
    },
    entry: {
      type: Object,
      default: null,
    },
    categories: {
      type: Array,
      default: () => [],
    },
    loading: {
      type: Boolean,
      default: false,
    },
    fullscreen: {
      type: Boolean,
      default: false,
    },
    initialDraft: {
      type: Object,
      default: null,
    },
  },
  emits: ['update:modelValue', 'submit'],
  setup(props, { emit }) {
    const formRef = ref(null)
    const inputTag = ref('')

    const formData = ref({
      title: '',
      category: '',
      content: '',
      tags: [],
    })

    const rules = computed(() => {
      return {
        title: [
          { required: true, message: '请输入知识标题', trigger: 'blur' },
          { min: 1, max: 100, message: '标题长度在 1 到 100 个字符', trigger: 'blur' },
        ],
        category: [{ required: true, message: '请选择或输入分类', trigger: 'change' }],
        content: [
          { required: true, message: '请输入知识内容', trigger: 'blur' },
          { min: 5, message: '内容至少5个字符', trigger: 'blur' },
        ],
        tags: [
          {
            validator: (_, value, callback) => {
              const list = Array.isArray(value) ? value : []
              if (list.length === 0) callback(new Error('请至少添加一个标签'))
              else callback()
            },
            trigger: 'change',
          },
        ],
      }
    })

    const applyEntry = (entry) => {
      if (!entry) {
        formData.value = { title: '', category: '', content: '', tags: [] }
        inputTag.value = ''
        return
      }
      formData.value = {
        title: entry.title || '',
        category: entry.category || '',
        content: entry.content || '',
        tags: Array.isArray(entry.tags) ? [...entry.tags] : [],
      }
      inputTag.value = ''
    }

    const applyDraft = (draft) => {
      if (!draft) return
      formData.value = {
        title: draft.title || '',
        category: draft.category || '',
        content: draft.content || '',
        tags: Array.isArray(draft.tags) ? [...draft.tags] : [],
      }
      inputTag.value = ''
    }

    watch(
      () => props.modelValue,
      (open) => {
        if (!open) return
        if (props.entry) applyEntry(props.entry)
        else if (props.initialDraft) applyDraft(props.initialDraft)
        else applyEntry(null)
        requestAnimationFrame(() => formRef.value?.clearValidate?.())
      }
    )

    watch(
      () => props.entry,
      (next) => {
        if (!props.modelValue) return
        applyEntry(next)
      }
    )

    const addTag = () => {
      const next = inputTag.value.trim()
      if (!next) return
      if (!formData.value.tags.includes(next)) {
        formData.value.tags.push(next)
        formRef.value?.validateField?.('tags')
      }
      inputTag.value = ''
    }

    const removeTag = (tag) => {
      formData.value.tags = formData.value.tags.filter((x) => x !== tag)
      formRef.value?.validateField?.('tags')
    }

    const resetForm = () => {
      applyEntry(null)
      formRef.value?.clearValidate?.()
    }

    const submit = async () => {
      const ok = await formRef.value?.validate?.().catch(() => false)
      if (!ok) return
      emit('submit', { ...formData.value })
    }

    return {
      formRef,
      formData,
      rules,
      inputTag,
      addTag,
      removeTag,
      resetForm,
      submit,
    }
  },
}
</script>

<style scoped>
.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  width: 100%;
}

.tag-input {
  width: 160px;
}
</style>

