<template>
  <section>
    <div class="page-head">
      <h2>{{ mode === "team" ? "团队交流" : "全员交流" }}</h2>
      <p>{{ mode === "team" ? "仅团队成员可见" : "全体用户可见" }}</p>
    </div>

    <div class="card box">
      <div class="message-board">
        <div v-if="messages.length === 0" class="hint">暂无消息</div>
        <div v-for="m in messages" :key="m.id" class="msg-row" :class="{ mine: isMine(m) }">
          <template v-if="isMine(m)">
            <div class="bubble mine-bubble">
              <div class="meta mine-meta">
                <span>{{ m.created_at }}</span>
                <strong>{{ m.sender_name }}</strong>
              </div>
              <div class="content">{{ m.content }}</div>
            </div>
            <img v-if="avatarMap[m.id]" :src="avatarMap[m.id]" class="avatar" alt="avatar" />
            <div v-else class="avatar placeholder">无</div>
          </template>
          <template v-else>
            <img v-if="avatarMap[m.id]" :src="avatarMap[m.id]" class="avatar" alt="avatar" />
            <div v-else class="avatar placeholder">无</div>
            <div class="bubble">
              <div class="meta">
                <strong>{{ m.sender_name }}</strong>
                <span>{{ m.created_at }}</span>
              </div>
              <div class="content">{{ m.content }}</div>
            </div>
          </template>
        </div>
      </div>
    </div>

    <div class="card box">
      <div class="compose">
        <textarea v-model="draft" rows="3" placeholder="请输入交流内容，@百事通 可召唤AI助手..." />
        <div class="actions">
          <button class="op-btn" @click="loadMessages">刷新</button>
          <button class="btn-primary" :disabled="!draft.trim()" @click="sendMessage">发送</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { onMounted, onUnmounted, reactive, ref, watch } from "vue";
import { getAvatarApi } from "../api/auth";
import { listChatMessagesApi, postChatMessageApi } from "../api/chat";
import { useAuthStore } from "../store/auth";

const props = defineProps({
  mode: { type: String, default: "all" }
});

const messages = ref([]);
const draft = ref("");
const avatarMap = reactive({});
const avatarBlobUrls = reactive([]);
const authStore = useAuthStore();

async function loadMessages() {
  try {
    const res = await listChatMessagesApi(props.mode, 100);
    messages.value = res.data || [];
    await loadAvatars();
  } catch (error) {
    window.alert(error?.response?.data?.message || "加载消息失败");
  }
}

async function loadAvatars() {
  for (const u of avatarBlobUrls) {
    window.URL.revokeObjectURL(u);
  }
  avatarBlobUrls.splice(0, avatarBlobUrls.length);
  Object.keys(avatarMap).forEach((k) => {
    delete avatarMap[k];
  });
  for (const m of messages.value) {
    if (!m.sender_avatar_url || !m.sender_id) continue;
    try {
      const blob = await getAvatarApi(m.sender_id);
      const url = window.URL.createObjectURL(blob);
      avatarBlobUrls.push(url);
      avatarMap[m.id] = url;
    } catch (_e) {
      // ignore avatar errors
    }
  }
}

async function sendMessage() {
  try {
    await postChatMessageApi(props.mode, draft.value);
    draft.value = "";
    await loadMessages();
  } catch (error) {
    window.alert(error?.response?.data?.message || "发送失败");
  }
}

function isMine(message) {
  return Number(message?.sender_id || 0) === Number(authStore.user?.id || 0);
}

onMounted(loadMessages);
watch(
  () => props.mode,
  () => {
    draft.value = "";
    loadMessages();
  }
);
onUnmounted(() => {
  for (const u of avatarBlobUrls) {
    window.URL.revokeObjectURL(u);
  }
});
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
.compose textarea { width: 100%; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px; }
.actions { margin-top: 8px; display: flex; justify-content: flex-end; gap: 8px; }
.hint { color: #64748b; }
.message-board { max-height: 520px; overflow-y: auto; padding-right: 4px; }
.msg-row { display: flex; gap: 10px; margin-bottom: 10px; }
.msg-row.mine { justify-content: flex-end; }
.avatar { width: 36px; height: 36px; border-radius: 50%; object-fit: cover; border: 1px solid #cbd5e1; }
.avatar.placeholder { display: flex; align-items: center; justify-content: center; font-size: 12px; color: #64748b; background: #f8fafc; }
.bubble { flex: 1; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px 10px; background: #f8fafc; }
.mine-bubble { max-width: 72%; flex: none; background: #eff6ff; border-color: #bfdbfe; }
.meta { display: flex; justify-content: space-between; color: #64748b; font-size: 12px; }
.mine-meta { justify-content: flex-end; gap: 8px; }
.content { margin-top: 6px; white-space: pre-wrap; word-break: break-word; color: #0f172a; }
</style>
