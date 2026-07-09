<template>
  <div class="login-wrap">
    <section class="card login-card">
      <div class="login-brand">
        <h2>{{ brandShort }}</h2>
        <p>{{ brandFull }}</p>
      </div>

      <div class="form-item">
        <label>用户名</label>
        <input v-model="form.username" type="text" placeholder="请输入用户名" />
      </div>
      <div class="form-item">
        <label>密码</label>
        <input v-model="form.password" type="password" placeholder="请输入密码" />
      </div>
      <button class="btn-primary login-btn" :disabled="loading" @click="handleLogin">
        {{ loading ? "登录中..." : "登录" }}
      </button>
      <p class="error" v-if="errorMsg">{{ errorMsg }}</p>
    </section>
  </div>
</template>

<script setup>
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { loginApi } from "../api/auth";
import { useAuthStore } from "../store/auth";
import { DEFAULT_BRANDING } from "../config/branding";

const router = useRouter();
const authStore = useAuthStore();
const brandShort = DEFAULT_BRANDING.shortTitle;
const brandFull = DEFAULT_BRANDING.fullTitle;

const loading = ref(false);
const errorMsg = ref("");
const form = reactive({
  username: "",
  password: ""
});

async function handleLogin() {
  if (!form.username || !form.password) {
    errorMsg.value = "请填写用户名和密码";
    return;
  }
  loading.value = true;
  errorMsg.value = "";
  try {
    const res = await loginApi(form);
    authStore.setAuth(res.data.token, res.data.user);
    router.push("/");
  } catch (error) {
    errorMsg.value =
      error?.response?.data?.message || "登录失败，请检查账号密码或后端服务";
  } finally {
    loading.value = false;
  }
}
</script>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.login-card {
  width: 100%;
  max-width: 420px;
  padding: 28px;
}

.login-brand {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 4px;
}

.login-brand h2 {
  margin: 0;
  font-size: 26px;
  line-height: 1.2;
  white-space: nowrap;
}

.login-brand p {
  margin: 0;
  font-size: 16px;
  line-height: 1.35;
  color: #64748b;
  white-space: nowrap;
}

h2 {
  margin: 0;
}

p {
  margin-top: 8px;
  color: #64748b;
}

.form-item {
  margin-top: 14px;
}

label {
  display: block;
  margin-bottom: 6px;
  font-size: 14px;
  color: #475569;
}

input {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 14px;
  outline: none;
}

input:focus {
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

.login-btn {
  width: 100%;
  margin-top: 18px;
}

.error {
  color: #dc2626;
  margin-top: 12px;
}
</style>
