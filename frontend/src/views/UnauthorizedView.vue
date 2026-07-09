<template>
  <div class="card box">
    <h2>403 无权限访问</h2>
    <p>你的角色没有访问该页面的权限。</p>
    <button class="btn-primary" @click="goHome">返回首页</button>
  </div>
</template>

<script setup>
import { useRouter } from "vue-router";

const router = useRouter();
const goHome = () => router.push("/");
</script>

<style scoped>
.box {
  max-width: 520px;
  margin: 90px auto;
  padding: 24px;
  text-align: center;
}

h2 {
  margin-top: 0;
}

p {
  color: #64748b;
  margin-bottom: 14px;
}
</style>
