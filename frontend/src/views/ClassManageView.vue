<template>
  <section>
    <div class="head">
      <div>
        <h2>班级管理</h2>
        <p class="sub">支持创建、编辑、删除班级，并查看班级成员。</p>
      </div>
      <button class="btn-primary" @click="openCreate">创建班级</button>
    </div>

    <div class="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>班级名称</th>
            <th>专业</th>
            <th>年级</th>
            <th>成员数量</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in list" :key="item.id">
            <td>{{ item.id }}</td>
            <td>{{ item.class_name }}</td>
            <td>{{ item.major || "-" }}</td>
            <td>{{ item.grade || "-" }}</td>
            <td>{{ item.member_count }}</td>
            <td class="ops">
              <button class="op-btn" @click="openEdit(item)">修改</button>
              <button class="op-btn" @click="viewMembers(item)">查看成员</button>
              <button class="op-btn danger" @click="handleDelete(item)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showForm" class="mask" @click.self="showForm = false">
      <div class="card modal">
        <h3>{{ isEdit ? "修改班级" : "创建班级" }}</h3>
        <div class="form-grid">
          <div class="form-item">
            <label>班级名称 *</label>
            <input v-model="form.class_name" placeholder="例如 软件工程1班" />
          </div>
          <div class="form-item">
            <label>专业</label>
            <input v-model="form.major" placeholder="例如 软件工程" />
          </div>
          <div class="form-item">
            <label>年级</label>
            <input v-model="form.grade" placeholder="例如 2023级" />
          </div>
        </div>
        <div class="modal-actions">
          <button class="btn-primary" @click="submitForm">提交</button>
          <button @click="showForm = false">取消</button>
        </div>
      </div>
    </div>

    <div v-if="showMembers" class="mask" @click.self="showMembers = false">
      <div class="card modal members-modal">
        <h3>{{ memberTitle }}</h3>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>学号</th>
              <th>姓名</th>
              <th>用户名</th>
              <th>角色</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in members" :key="m.id">
              <td>{{ m.id }}</td>
              <td>{{ m.student_no }}</td>
              <td>{{ m.name }}</td>
              <td>{{ m.username }}</td>
              <td>{{ m.role }}</td>
            </tr>
            <tr v-if="members.length === 0">
              <td colspan="5" class="empty">暂无成员</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import {
  classMembersApi,
  createClassApi,
  deleteClassApi,
  listClassesApi,
  updateClassApi
} from "../api/class";

const list = ref([]);
const showForm = ref(false);
const isEdit = ref(false);
const currentId = ref(null);
const form = reactive({ class_name: "", major: "", grade: "" });

const showMembers = ref(false);
const members = ref([]);
const memberTitle = ref("班级成员");

function unwrapList(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
}

function resetForm() {
  form.class_name = "";
  form.major = "";
  form.grade = "";
}

async function fetchList() {
  const res = await listClassesApi();
  list.value = res.data || [];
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
  form.class_name = item.class_name;
  form.major = item.major || "";
  form.grade = item.grade || "";
  showForm.value = true;
}

async function submitForm() {
  if (!form.class_name.trim()) {
    window.alert("班级名称不能为空");
    return;
  }
  if (isEdit.value) {
    await updateClassApi(currentId.value, form);
  } else {
    await createClassApi(form);
  }
  showForm.value = false;
  fetchList();
}

async function handleDelete(item) {
  if (!window.confirm(`确认删除班级 ${item.class_name} 吗？`)) return;
  await deleteClassApi(item.id);
  fetchList();
}

async function viewMembers(item) {
  try {
    const res = await classMembersApi(item.id);
    members.value = unwrapList(res.data);
    memberTitle.value = `${item.class_name} - 班级成员`;
    showMembers.value = true;
  } catch (error) {
    window.alert(error?.response?.data?.message || error?.message || "加载班级成员失败");
  }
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
.table-wrap {
  margin-top: 12px;
  padding: 14px;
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
}
.ops {
  display: flex;
  gap: 8px;
}
.op-btn {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 4px 8px;
  background: #fff;
}
.danger {
  color: #b91c1c;
}
.mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.35);
  display: flex;
  justify-content: center;
  align-items: center;
}
.modal {
  width: 680px;
  padding: 18px;
}
.members-modal {
  width: 760px;
}
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(160px, 1fr));
  gap: 10px;
}
.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.form-item:last-child {
  grid-column: 1 / -1;
}
.form-item input {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 8px 10px;
}
.modal-actions {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
.empty {
  text-align: center;
  color: #64748b;
}
</style>
