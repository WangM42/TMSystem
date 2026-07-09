<template>
  <section>
    <div class="page-head">
      <h2>个人信息</h2>
      <p>支持修改基础信息、头像与登录密码。</p>
    </div>

    <div class="card box">
      <h3>头像设置</h3>
      <div class="avatar-row">
        <img v-if="avatarSrc" :src="avatarSrc" class="avatar" alt="avatar" />
        <div v-else class="avatar placeholder">无头像</div>
        <div class="actions">
          <input type="file" accept=".png,.jpg,.jpeg,.webp" @change="pickAvatar" />
          <button class="btn-primary" :disabled="!avatarFile" @click="uploadAvatar">上传头像</button>
        </div>
      </div>
    </div>

    <div class="card box">
      <h3>基础信息</h3>
      <div class="form-grid">
        <label>用户名 <input :value="form.username" disabled /></label>
        <label>角色 <input :value="form.role" disabled /></label>
        <label>姓名 <input v-model="form.name" /></label>
        <label>手机号 <input v-model="form.phone" /></label>
      </div>
      <div class="actions">
        <button class="btn-primary" @click="saveProfile">保存信息</button>
      </div>
    </div>

    <div class="card box">
      <h3>修改密码</h3>
      <div class="form-grid">
        <label>旧密码 <input v-model="pwd.old_password" type="password" /></label>
        <label>新密码 <input v-model="pwd.new_password" type="password" /></label>
      </div>
      <div class="actions">
        <button class="btn-primary" @click="savePassword">修改密码</button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from "vue";
import { changePasswordApi, getAvatarApi, profileApi, updateProfileApi, uploadAvatarApi } from "../api/auth";
import { useAuthStore } from "../store/auth";

const authStore = useAuthStore();
const form = reactive({
  username: "",
  role: "",
  name: "",
  phone: ""
});
const pwd = reactive({
  old_password: "",
  new_password: ""
});
const avatarFile = ref(null);
const avatarBlobUrl = ref("");

const avatarSrc = computed(() => {
  return avatarBlobUrl.value || "";
});

function pickAvatar(event) {
  avatarFile.value = event.target.files?.[0] || null;
}

async function loadProfile() {
  const res = await profileApi();
  const user = res.data || {};
  form.username = user.username || "";
  form.role = user.role || "";
  form.name = user.name || "";
  form.phone = user.phone || "";
  authStore.setUser(user);
  await loadAvatar();
}

async function loadAvatar() {
  const user = authStore.user;
  if (!user?.id || !user?.avatar_url) {
    if (avatarBlobUrl.value) {
      window.URL.revokeObjectURL(avatarBlobUrl.value);
      avatarBlobUrl.value = "";
    }
    return;
  }
  try {
    const blob = await getAvatarApi(user.id);
    if (avatarBlobUrl.value) {
      window.URL.revokeObjectURL(avatarBlobUrl.value);
    }
    avatarBlobUrl.value = window.URL.createObjectURL(blob);
  } catch (_error) {
    if (avatarBlobUrl.value) {
      window.URL.revokeObjectURL(avatarBlobUrl.value);
      avatarBlobUrl.value = "";
    }
  }
}

async function saveProfile() {
  try {
    const res = await updateProfileApi({ name: form.name, phone: form.phone });
    authStore.setUser(res.data);
    window.alert("个人信息已保存");
  } catch (error) {
    window.alert(error?.response?.data?.message || "保存失败");
  }
}

async function savePassword() {
  try {
    await changePasswordApi(pwd);
    pwd.old_password = "";
    pwd.new_password = "";
    window.alert("密码修改成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "修改密码失败");
  }
}

async function uploadAvatar() {
  try {
    if (!avatarFile.value) return;
    const res = await uploadAvatarApi(avatarFile.value);
    authStore.setUser(res.data);
    avatarFile.value = null;
    await loadAvatar();
    window.alert("头像上传成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "头像上传失败");
  }
}

onMounted(loadProfile);
onUnmounted(() => {
  if (avatarBlobUrl.value) {
    window.URL.revokeObjectURL(avatarBlobUrl.value);
  }
});
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
.avatar-row { display: flex; gap: 14px; align-items: center; }
.avatar { width: 86px; height: 86px; border-radius: 50%; object-fit: cover; border: 1px solid #cbd5e1; }
.placeholder { display: flex; align-items: center; justify-content: center; color: #64748b; }
.form-grid { display: grid; grid-template-columns: repeat(2, minmax(220px, 1fr)); gap: 10px; margin-top: 8px; }
label { display: flex; flex-direction: column; gap: 6px; color: #334155; }
input { border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px; }
.actions { margin-top: 10px; display: flex; gap: 8px; }
</style>
