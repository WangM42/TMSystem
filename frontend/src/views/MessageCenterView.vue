<template>
  <section>
    <div class="page-head">
      <h2>站内消息</h2>
      <p>查看系统公告通知，未读消息可标记完成。</p>
    </div>
    <div class="card box">
      <table>
        <thead><tr><th>状态</th><th>标题</th><th>内容</th><th>时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="m in messages" :key="m.message_id">
            <td>
              <span class="tag done" v-if="m.is_read">已完成</span>
              <span class="tag pending" v-else>未读</span>
            </td>
            <td>{{ m.notice?.title }}</td>
            <td class="content">{{ m.notice?.content }}</td>
            <td>{{ m.notice?.created_at }}</td>
            <td>
              <button class="op-btn" :disabled="m.is_read" @click="markDone(m)">
                {{ m.is_read ? "已完成" : "标记完成" }}
              </button>
              <button class="op-btn danger" :disabled="!m.is_read" @click="removeMessage(m)">
                删除
              </button>
            </td>
          </tr>
          <tr v-if="messages.length === 0"><td colspan="5">暂无消息</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { deleteMessageApi, listMyMessagesApi, markMessageReadApi } from "../api/notice";

const messages = ref([]);

async function loadMessages() {
  messages.value = (await listMyMessagesApi()).data || [];
}
async function markDone(item) {
  try {
    await markMessageReadApi(item.message_id);
    await loadMessages();
  } catch (error) {
    window.alert(error?.response?.data?.message || "操作失败");
  }
}

async function removeMessage(item) {
  try {
    if (!item.is_read) {
      window.alert("请先标记完成后再删除");
      return;
    }
    if (!window.confirm("确认删除该已读公告吗？")) return;
    await deleteMessageApi(item.message_id);
    await loadMessages();
  } catch (error) {
    window.alert(error?.response?.data?.message || "删除失败");
  }
}

onMounted(loadMessages);
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; vertical-align: top; }
th { background: #f8fafc; }
.tag { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; }
.done { background: #dcfce7; color: #166534; }
.pending { background: #fef3c7; color: #92400e; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 4px 8px; }
.op-btn:disabled { opacity: .65; cursor: not-allowed; }
.danger { color: #b91c1c; }
.content { max-width: 420px; white-space: pre-wrap; word-break: break-word; }
</style>
