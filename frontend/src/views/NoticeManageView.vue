<template>
  <section>
    <div class="page-head">
      <h2>公告通知</h2>
      <p>面向学生或全体发布公告，自动生成站内消息。</p>
    </div>
    <div class="card box">
      <h3>发布公告</h3>
      <div class="row">
        <input v-model="form.title" placeholder="公告标题" />
        <select v-model="form.target_role">
          <option value="student">学生</option>
          <option value="teacher">教师</option>
          <option value="admin">管理员</option>
          <option value="all">全体</option>
        </select>
      </div>
      <textarea v-model="form.content" rows="4" placeholder="公告内容"></textarea>
      <div class="actions">
        <button class="btn-primary" @click="publish">发布公告</button>
      </div>
    </div>

  </section>
</template>

<script setup>
import { reactive } from "vue";
import { publishNoticeApi } from "../api/notice";

const form = reactive({ title: "", content: "", target_role: "student" });

async function publish() {
  try {
    await publishNoticeApi(form);
    Object.assign(form, { title: "", content: "", target_role: "student" });
    window.alert("公告发布成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "发布失败");
  }
}
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
.row { display: grid; grid-template-columns: 1fr 140px; gap: 10px; margin-bottom: 10px; }
input, textarea, select { border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px; }
textarea { width: 100%; }
.actions { margin-top: 8px; display: flex; justify-content: flex-end; }
table { width: 100%; border-collapse: collapse; margin-top: 6px; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; }
</style>
