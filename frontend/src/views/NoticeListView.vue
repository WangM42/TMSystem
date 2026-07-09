<template>
  <section>
    <div class="page-head">
      <h2>公告列表</h2>
      <p>查看所有已发布公告。</p>
    </div>
    <div class="card box">
      <table>
        <thead><tr><th>标题</th><th>接收角色</th><th>发布时间</th></tr></thead>
        <tbody>
          <tr v-for="n in notices" :key="n.id">
            <td>{{ n.title }}</td>
            <td>{{ n.target_role }}</td>
            <td>{{ n.created_at }}</td>
          </tr>
          <tr v-if="notices.length === 0"><td colspan="3">暂无公告</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { listNoticesApi } from "../api/notice";

const notices = ref([]);

async function loadData() {
  notices.value = (await listNoticesApi()).data || [];
}

onMounted(loadData);
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
table { width: 100%; border-collapse: collapse; margin-top: 6px; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; }
</style>
