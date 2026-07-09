<template>
  <div class="pager">
    <button :disabled="page <= 1" @click="$emit('change', page - 1)">上一页</button>
    <span>第 {{ page }} / {{ pages || 1 }} 页，共 {{ total }} 条</span>
    <button :disabled="page >= (pages || 1)" @click="$emit('change', page + 1)">
      下一页
    </button>
  </div>
</template>

<script setup>
defineProps({
  page: { type: Number, default: 1 },
  pages: { type: Number, default: 1 },
  total: { type: Number, default: 0 }
});
</script>

<style scoped>
.pager {
  margin-top: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  justify-content: flex-end;
}
button {
  border: 1px solid #cbd5e1;
  background: #fff;
  border-radius: 8px;
  padding: 6px 12px;
  cursor: pointer;
}
button:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}
span {
  color: #64748b;
}
</style>
