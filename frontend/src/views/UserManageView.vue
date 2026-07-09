<template>
  <section>
    <div class="head">
      <div>
        <h2>用户管理</h2>
        <p class="sub">管理员可维护账号、角色、状态与密码。</p>
      </div>
      <button class="btn-primary" @click="openCreate">新增用户</button>
    </div>

    <div class="summary">
      <article class="card stat">
        <span>总用户</span>
        <strong>{{ pager.total }}</strong>
      </article>
      <article class="card stat">
        <span>正常</span>
        <strong>{{ enabledCount }}</strong>
      </article>
      <article class="card stat">
        <span>禁用</span>
        <strong>{{ disabledCount }}</strong>
      </article>
    </div>

    <div class="card filter">
      <input v-model.trim="query.student_no" placeholder="学号搜索" />
      <input v-model.trim="query.name" placeholder="姓名搜索" />
      <select v-model="query.role">
        <option value="">全部角色</option>
        <option value="admin">admin</option>
        <option value="teacher">teacher</option>
        <option value="student">student</option>
      </select>
      <button class="btn-primary" @click="search">搜索</button>
      <button @click="resetQuery">重置</button>
    </div>

    <div class="card table-wrap">
      <div v-if="loading" class="state">加载中...</div>
      <div v-else-if="list.length === 0" class="state">暂无用户数据</div>
      <table v-else>
        <thead>
          <tr>
            <th>ID</th>
            <th>学号</th>
            <th>姓名</th>
            <th>用户名</th>
            <th>角色</th>
            <th>状态</th>
            <th>手机号</th>
            <th>班级</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in list" :key="item.id">
            <td>{{ item.id }}</td>
            <td>{{ item.student_no }}</td>
            <td>{{ item.name }}</td>
            <td>{{ item.username }}</td>
            <td>
              <span class="tag" :class="'role-' + item.role">{{ item.role }}</span>
            </td>
            <td>
              <span class="tag" :class="item.is_active ? 'ok' : 'bad'">
                {{ item.is_active ? "正常" : "禁用" }}
              </span>
            </td>
            <td>{{ item.phone || "-" }}</td>
            <td>{{ item.class_name || "-" }}</td>
            <td class="ops">
              <button class="op-btn" @click="openEdit(item)">编辑</button>
              <button class="op-btn" @click="handleResetPwd(item)">重置密码</button>
              <button class="op-btn" @click="toggleActive(item)">
                {{ item.is_active ? "禁用" : "启用" }}
              </button>
              <button class="op-btn danger" @click="handleDelete(item)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>

      <SimplePager
        :page="pager.page"
        :pages="pager.pages"
        :total="pager.total"
        @change="changePage"
      />
    </div>

    <div v-if="toast.show" class="toast" :class="toast.type">{{ toast.text }}</div>

    <div v-if="showForm" class="mask" @click.self="showForm = false">
      <div class="card modal">
        <h3>{{ isEdit ? "编辑用户信息" : "新增用户" }}</h3>
        <p class="modal-sub">请填写基础信息，带 * 为必填项。</p>
        <div class="grid">
          <div class="form-item">
            <label>用户名 <em>*</em></label>
            <input v-model="form.username" placeholder="用于登录，例如 zhangsan" />
          </div>
          <div class="form-item">
            <label>学号</label>
            <input v-model="form.student_no" placeholder="例如 20230001" />
          </div>
          <div class="form-item">
            <label>姓名</label>
            <input v-model="form.name" placeholder="请输入真实姓名" />
          </div>
          <div class="form-item">
            <label>手机号</label>
            <input v-model="form.phone" placeholder="请输入手机号" />
          </div>
          <div class="form-item">
            <label>角色 <em>*</em></label>
            <select v-model="form.role">
              <option value="admin">admin（管理员）</option>
              <option value="teacher">teacher（教师）</option>
              <option value="student">student（学生）</option>
            </select>
          </div>
          <div class="form-item">
            <label>所属班级</label>
            <select v-model="form.class_id">
              <option value="">未分配</option>
              <option v-for="c in classOptions" :key="c.id" :value="c.id">
                {{ c.class_name }}
              </option>
            </select>
          </div>
          <div class="form-item" v-if="!isEdit">
            <label>初始密码</label>
            <input v-model="form.password" placeholder="默认 123456，可手动修改" />
          </div>
        </div>
        <div class="modal-actions">
          <button class="btn-primary" @click="submitForm">提交</button>
          <button @click="showForm = false">取消</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import {
  createUserApi,
  deleteUserApi,
  listUsersApi,
  resetPasswordApi,
  setUserActiveApi,
  updateUserApi
} from "../api/user";
import { listClassesApi } from "../api/class";
import SimplePager from "../components/SimplePager.vue";

const list = ref([]);
const query = reactive({ student_no: "", name: "", role: "" });
const pager = reactive({ page: 1, page_size: 8, total: 0, pages: 1 });
const loading = ref(false);
const toast = reactive({ show: false, type: "ok", text: "" });
const classOptions = ref([]);

const showForm = ref(false);
const isEdit = ref(false);
const currentId = ref(null);
const form = reactive({
  username: "",
  student_no: "",
  name: "",
  role: "student",
  phone: "",
  class_id: "",
  password: ""
});

const enabledCount = computed(
  () => list.value.filter((item) => item.is_active).length
);
const disabledCount = computed(
  () => list.value.filter((item) => !item.is_active).length
);

function showToast(text, type = "ok") {
  toast.show = true;
  toast.type = type;
  toast.text = text;
  setTimeout(() => {
    toast.show = false;
  }, 1800);
}

async function fetchList() {
  loading.value = true;
  try {
    const [res, clsRes] = await Promise.all([
      listUsersApi({
        ...query,
        page: pager.page,
        page_size: pager.page_size
      }),
      listClassesApi()
    ]);
    list.value = res.data.items;
    pager.total = res.data.total;
    pager.pages = res.data.pages || 1;
    classOptions.value = clsRes.data || [];
  } finally {
    loading.value = false;
  }
}

function search() {
  pager.page = 1;
  fetchList();
}

function resetQuery() {
  query.student_no = "";
  query.name = "";
  query.role = "";
  search();
}

function changePage(page) {
  pager.page = page;
  fetchList();
}

function resetForm() {
  form.username = "";
  form.student_no = "";
  form.name = "";
  form.role = "student";
  form.phone = "";
  form.class_id = "";
  form.password = "";
}

function openCreate() {
  isEdit.value = false;
  currentId.value = null;
  resetForm();
  showForm.value = true;
}

function openEdit(item) {
  isEdit.value = true;
  currentId.value = item.id;
  form.username = item.username;
  form.student_no = item.student_no || "";
  form.name = item.name || "";
  form.role = item.role;
  form.phone = item.phone || "";
  form.class_id = item.class_id || "";
  form.password = "";
  showForm.value = true;
}

async function submitForm() {
  if (!form.username || !form.role) {
    showToast("用户名和角色必填", "bad");
    return;
  }
  if (isEdit.value) {
    await updateUserApi(currentId.value, {
      username: form.username,
      student_no: form.student_no,
      name: form.name,
      role: form.role,
      phone: form.phone,
      class_id: form.class_id || null
    });
  } else {
    await createUserApi({
      username: form.username,
      student_no: form.student_no,
      name: form.name,
      role: form.role,
      phone: form.phone,
      class_id: form.class_id || null,
      password: form.password || "123456"
    });
  }
  showForm.value = false;
  showToast(isEdit.value ? "编辑成功" : "新增成功");
  await fetchList();
}

async function handleDelete(item) {
  if (!window.confirm(`确认删除用户 ${item.username} 吗？`)) return;
  await deleteUserApi(item.id);
  showToast("删除成功");
  await fetchList();
}

async function handleResetPwd(item) {
  if (!window.confirm(`重置 ${item.username} 密码为 123456？`)) return;
  await resetPasswordApi(item.id, "123456");
  showToast("重置成功，默认密码 123456");
}

async function toggleActive(item) {
  await setUserActiveApi(item.id, !item.is_active);
  showToast(item.is_active ? "账号已禁用" : "账号已启用");
  await fetchList();
}

onMounted(fetchList);
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.sub {
  margin: 4px 0 0;
  color: #64748b;
}
.summary {
  margin-top: 12px;
  display: grid;
  grid-template-columns: repeat(3, minmax(120px, 1fr));
  gap: 10px;
}
.stat {
  padding: 12px 14px;
}
.stat span {
  color: #64748b;
  font-size: 13px;
}
.stat strong {
  display: block;
  margin-top: 5px;
  font-size: 22px;
}
.filter {
  margin-top: 12px;
  padding: 14px;
  display: grid;
  grid-template-columns: repeat(5, minmax(120px, 1fr));
  gap: 10px;
}
.filter input,
.filter select,
.filter button:not(.btn-primary),
.op-btn,
.modal-actions button:not(.btn-primary) {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 8px 10px;
  background: #fff;
}
.table-wrap {
  margin-top: 14px;
  padding: 14px;
  overflow-x: auto;
}
table {
  width: 100%;
  border-collapse: collapse;
}
th,
td {
  border-bottom: 1px solid #e2e8f0;
  padding: 10px;
  text-align: left;
  font-size: 14px;
}
.ops {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.op-btn {
  border: 1px solid #cbd5e1;
  border-radius: 7px;
  background: #fff;
  padding: 4px 8px;
  cursor: pointer;
}
.op-btn:hover {
  background: #f8fafc;
}
.danger {
  color: #b91c1c;
}
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
}
.role-admin {
  background: #fee2e2;
  color: #991b1b;
}
.role-teacher {
  background: #dbeafe;
  color: #1e3a8a;
}
.role-student {
  background: #dcfce7;
  color: #166534;
}
.ok {
  background: #dcfce7;
  color: #166534;
}
.bad {
  background: #fee2e2;
  color: #991b1b;
}
.state {
  color: #64748b;
  text-align: center;
  padding: 30px 0;
}
.mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
}
.modal {
  width: 720px;
  padding: 20px;
}
.modal-sub {
  margin: 6px 0 14px;
  color: #64748b;
  font-size: 13px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(200px, 1fr));
  gap: 12px;
}
.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.form-item label {
  font-size: 13px;
  color: #475569;
}
.form-item em {
  color: #dc2626;
  font-style: normal;
}
.form-item input,
.form-item select {
  width: 100%;
}
.modal-actions {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
.modal-actions button {
  min-width: 88px;
}
.toast {
  position: fixed;
  right: 18px;
  bottom: 20px;
  color: #fff;
  padding: 10px 14px;
  border-radius: 8px;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.2);
}
.toast.ok {
  background: #16a34a;
}
.toast.bad {
  background: #dc2626;
}
@media (max-width: 760px) {
  .modal {
    width: min(92vw, 720px);
  }
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
