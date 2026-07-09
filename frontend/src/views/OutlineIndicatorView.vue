<template>
  <section>
    <div class="page-head">
      <h2>{{ pageTitle }}</h2>
      <p>{{ pageDesc }}</p>
    </div>
    <div v-if="showOutlineEdit">
      <article class="card box outline-edit-box">
        <h3>{{ props.readonly ? "课程大纲" : "在线编辑课程大纲" }}</h3>
        <p v-if="showReadonlyEmptyHint" class="helper">
          当前未选择课题，暂无可展示的课程大纲。
        </p>
        <template v-else>
        <div v-if="!props.readonly" class="actions head-actions">
          <button class="op-btn" @click="startCreateOutline">新建课程大纲</button>
        </div>
        <div class="outline-form-grid">
          <div class="field">
            <label>课程名称</label>
            <input v-model="outline.course_name" :disabled="props.readonly" placeholder="请输入课程名称" />
          </div>
          <div class="field">
            <label>课程代码</label>
            <input v-model="outline.course_code" :disabled="props.readonly" placeholder="请输入课程代码" />
          </div>
          <div class="field">
            <label>学分</label>
            <input
              v-model.number="outline.credits"
              :disabled="props.readonly"
              type="number"
              step="0.5"
              placeholder="如：3"
            />
          </div>
          <div class="field">
            <label>总学时</label>
            <input
              v-model.number="outline.total_hours"
              :disabled="props.readonly"
              type="number"
              placeholder="如：48"
            />
          </div>
        </div>
        <label>课程简介</label>
        <textarea
          v-model="outline.course_intro"
          :disabled="props.readonly"
          rows="6"
          placeholder="请输入课程简介"
        ></textarea>
        <div v-if="!props.readonly" class="actions">
          <button class="btn-primary" @click="saveOutline">保存大纲</button>
        </div>
        <div v-if="!props.readonly" class="outline-import-block">
          <div class="section-divider"></div>
          <h3>导入课程大纲</h3>
          <div class="import-row">
            <div class="field import-file">
              <label>Excel 文件</label>
              <input type="file" accept=".xlsx" @change="pickExcel" />
            </div>
            <button class="op-btn" @click="downloadOutlineTemplate">模板下载</button>
            <button class="btn-primary" :disabled="!outlineExcel" @click="importExcel">预览导入</button>
          </div>
          <div class="import-row">
            <div class="field import-file">
              <label>Word 文件（DeepSeek AI 导入）</label>
              <input type="file" accept=".docx" @change="pickWord" />
            </div>
            <button class="btn-primary" :disabled="!outlineWord || importingWord" @click="previewWord">
              {{ importingWord ? "AI 解析中..." : "AI 解析预览" }}
            </button>
          </div>
          <div v-if="wordImportPreview.token" class="preview-box">
            <p class="helper">
              AI 识别完成：课程「{{ wordImportPreview.outline.course_name }}」，指标点
              {{ wordImportPreview.indicator_count }} 项，权重合计 {{ wordImportPreview.total_weight }}%。
              请确认后再导入。
            </p>
            <button class="btn-primary" @click="commitWordImport">确认导入</button>
            <button class="op-btn" @click="cancelWordImport">取消</button>
            <h4 class="preview-subtitle">课程大纲</h4>
            <table>
              <thead>
                <tr>
                  <th>课程名称</th>
                  <th>课程代码</th>
                  <th>学分</th>
                  <th>总学时</th>
                  <th>课程简介</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>{{ wordImportPreview.outline.course_name }}</td>
                  <td>{{ wordImportPreview.outline.course_code || "-" }}</td>
                  <td>{{ wordImportPreview.outline.credits ?? "-" }}</td>
                  <td>{{ wordImportPreview.outline.total_hours ?? "-" }}</td>
                  <td>{{ wordImportPreview.outline.course_intro_preview || "-" }}</td>
                </tr>
              </tbody>
            </table>
            <h4 class="preview-subtitle">指标点</h4>
            <table v-if="wordImportPreview.indicators.length">
              <thead>
                <tr>
                  <th>序号</th>
                  <th>指标点编号</th>
                  <th>指标点描述</th>
                  <th>所属课程目标</th>
                  <th>关联能力维度</th>
                  <th>权重(%)</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, idx) in wordImportPreview.indicators" :key="`wi-${idx}`">
                  <td>{{ idx + 1 }}</td>
                  <td>{{ row.indicator_no || "-" }}</td>
                  <td>{{ row.description }}</td>
                  <td>{{ row.course_objective || "-" }}</td>
                  <td>{{ row.capability_dimension || "-" }}</td>
                  <td>{{ row.weight }}</td>
                </tr>
              </tbody>
            </table>
            <p v-else class="helper">未识别到指标点，确认导入后将只创建课程大纲。</p>
          </div>
          <div v-if="outlineImportPreview.token" class="preview-box">
            <p class="helper">
              预览结果：总计 {{ outlineImportPreview.total }} 行，可导入
              {{ outlineImportPreview.valid_count }} 行，错误 {{ outlineImportPreview.error_count }} 行。
            </p>
            <button
              class="btn-primary"
              :disabled="outlineImportPreview.valid_count === 0"
              @click="commitOutlineImport"
            >
              确认导入
            </button>
            <button class="op-btn" @click="cancelOutlineImport">不导入</button>
            <table v-if="outlineImportPreview.valid_rows.length">
              <thead>
                <tr>
                  <th>行号</th>
                  <th>课程名称</th>
                  <th>课程代码</th>
                  <th>学分</th>
                  <th>总学时</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in outlineImportPreview.valid_rows" :key="`ov-${row.row_no}`">
                  <td>{{ row.row_no }}</td>
                  <td>{{ row.course_name }}</td>
                  <td>{{ row.course_code || "-" }}</td>
                  <td>{{ row.credits ?? "-" }}</td>
                  <td>{{ row.total_hours ?? "-" }}</td>
                </tr>
              </tbody>
            </table>
            <table v-if="outlineImportPreview.error_rows.length">
              <thead><tr><th>行号</th><th>课程名称</th><th>错误</th></tr></thead>
              <tbody>
                <tr v-for="row in outlineImportPreview.error_rows" :key="`oe-${row.row_no}`">
                  <td>{{ row.row_no }}</td>
                  <td>{{ row.course_name || "-" }}</td>
                  <td class="danger">{{ row.error }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        </template>
      </article>
      <div
        v-if="props.readonly && outline.id"
        class="card box indicator-readonly-box"
      >
        <div class="weight-head">
          <h3>本课程大纲关联指标点</h3>
          <span v-if="readonlyIndicators.length" class="weight-tag">
            共 {{ readonlyIndicators.length }} 项 · 合计权重 {{ readonlyTotalWeight }}%
          </span>
        </div>
        <p class="helper">
          以下为您所选课题对应的课程大纲下的指标点，便于对照课程目标与成果评价维度。
        </p>
        <table v-if="readonlyIndicators.length">
          <thead>
            <tr>
              <th>指标点编号</th>
              <th>指标点描述</th>
              <th>所属课程目标</th>
              <th>关联能力维度</th>
              <th>权重(%)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in readonlyIndicators" :key="item.id">
              <td>{{ item.indicator_no || "—" }}</td>
              <td>{{ item.description || item.name }}</td>
              <td>{{ item.course_objective || "—" }}</td>
              <td>{{ item.capability_dimension || "—" }}</td>
              <td>{{ item.weight }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="helper">教师尚未维护该大纲下的指标点。</p>
      </div>
    </div>
    <div v-if="showOutlineList" class="card box outline-list-box">
      <div class="weight-head">
        <h3>课程大纲列表</h3>
        <span class="weight-tag">共 {{ outlineListTotal }} 条</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>课程名称</th>
            <th>课程代码</th>
            <th>学分</th>
            <th>总学时</th>
            <th>来源</th>
            <th v-if="!props.readonly && !isAdminViewer">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in outlines" :key="item.id">
            <td>{{ item.course_name || item.title }}</td>
            <td>{{ item.course_code || "-" }}</td>
            <td>{{ item.credits ?? "-" }}</td>
            <td>{{ item.total_hours ?? "-" }}</td>
            <td>{{ item.source_type || "-" }}</td>
            <td v-if="!props.readonly && !isAdminViewer">
              <button class="op-btn" @click="openOutlineEdit(item)">编辑</button>
              <button class="op-btn danger" @click="removeOutline(item.id)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
      <div class="pager" v-if="outlineListTotal > outlineListPageSize">
        <button class="op-btn" :disabled="outlineListPage <= 1" @click="changeOutlineListPage(outlineListPage - 1)">
          上一页
        </button>
        <span>第 {{ outlineListPage }} / {{ outlineListPages }} 页，共 {{ outlineListTotal }} 条</span>
        <button
          class="op-btn"
          :disabled="outlineListPage >= outlineListPages"
          @click="changeOutlineListPage(outlineListPage + 1)"
        >
          下一页
        </button>
        <select v-model.number="outlineListPageSize" @change="changeOutlineListPage(1)">
          <option :value="5">5 条/页</option>
          <option :value="10">10 条/页</option>
          <option :value="20">20 条/页</option>
          <option :value="50">50 条/页</option>
        </select>
      </div>
    </div>

    <div v-if="showIndicator && isAdminViewer" class="card box indicator-readonly-box">
      <div class="weight-head">
        <h3>课程指标</h3>
        <span v-if="indicators.length" class="weight-tag">当前大纲合计权重 {{ totalWeight }}%</span>
      </div>
      <div class="field outline-pick">
        <label>当前课程大纲</label>
        <select v-model="selectedOutlineId">
          <option value="">请选择课程大纲</option>
          <option v-for="o in outlines" :key="o.id" :value="o.id">
            {{ o.course_name || o.title }}
          </option>
        </select>
      </div>
      <p class="helper">仅浏览，不可修改或删除。</p>
      <table v-if="indicators.length">
        <thead>
          <tr>
            <th>指标点编号</th>
            <th>指标点描述</th>
            <th>所属课程目标</th>
            <th>关联能力维度</th>
            <th>权重(%)</th>
            <th>排序</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in indicators" :key="item.id">
            <td>{{ item.indicator_no || "—" }}</td>
            <td>{{ item.description || item.name }}</td>
            <td>{{ item.course_objective || "—" }}</td>
            <td>{{ item.capability_dimension || "—" }}</td>
            <td>{{ item.weight }}</td>
            <td>{{ item.sort_order }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="helper">请先选择课程大纲，或该大纲下尚无指标点。</p>
    </div>

    <div v-if="showIndicator && !props.readonly && !isAdminViewer" class="card box">
      <div class="weight-head">
        <h3>指标点管理</h3>
        <span class="weight-tag">当前大纲总权重：{{ totalWeight }}%</span>
      </div>
      <div class="field outline-pick">
        <label>当前课程大纲</label>
        <select v-model="selectedOutlineId">
          <option value="">请选择课程大纲</option>
          <option v-for="o in outlines" :key="o.id" :value="o.id">
            {{ o.course_name || o.title }}
          </option>
        </select>
      </div>
      <p class="helper">
        指标点归属课程大纲；同一课程大纲下各指标点权重合计不超过 100%。导入模板字段：指标点编号、指标点描述、所属课程目标、权重、关联能力维度；其中描述和权重必填。
      </p>
      <div class="indicator-form-card">
        <div class="indicator-form-grid">
        <div class="field grow">
          <label>指标点编号</label>
          <input v-model="indicator.indicator_no" placeholder="如：1-1" />
        </div>
        <div class="field grow">
          <label>指标点描述</label>
          <input v-model="indicator.description" placeholder="例如：能够完成需求分析并形成规范文档" />
        </div>
        <div class="field grow">
          <label>所属课程目标</label>
          <input v-model="indicator.course_objective" placeholder="如：课程目标1" />
        </div>
        <div class="field grow">
          <label>关联能力维度</label>
          <input v-model="indicator.capability_dimension" placeholder="如：工程知识, 问题分析" />
        </div>
        <div class="field small">
          <label>权重（%）</label>
          <input v-model.number="indicator.weight" type="number" min="0" max="100" placeholder="如 20" />
        </div>
        <div class="field small">
          <label>显示顺序</label>
          <input v-model.number="indicator.sort_order" type="number" min="0" placeholder="如 1" />
        </div>
        </div>
        <div class="indicator-toolbar">
        <button class="btn-primary" @click="addIndicator">新增</button>
          <div class="indicator-upload">
            <label>导入文件</label>
            <input type="file" accept=".xlsx" @change="pickIndicatorExcel" />
          </div>
        <button class="op-btn" @click="downloadTemplate">模板下载</button>
        <button class="op-btn" :disabled="!indicatorExcel" @click="previewIndicator">预览导入</button>
        </div>
      </div>
      <div v-if="importPreview.token" class="preview-box">
        <p class="helper">
          预览结果：总计 {{ importPreview.total }} 行，可导入 {{ importPreview.valid_count }} 行，错误
          {{ importPreview.error_count }} 行。
        </p>
        <button
          class="btn-primary"
          :disabled="importPreview.valid_count === 0"
          @click="commitIndicatorImport"
        >
          确认导入
        </button>
        <button class="op-btn" @click="cancelIndicatorImport">不导入</button>
        <table v-if="importPreview.valid_rows.length">
          <thead>
            <tr>
              <th>行号</th>
              <th>编号</th>
              <th>描述</th>
              <th>所属课程目标</th>
              <th>关联能力维度</th>
              <th>权重</th>
              <th>排序</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in importPreview.valid_rows" :key="`v-${row.row_no}`">
              <td>{{ row.row_no }}</td>
              <td>{{ row.indicator_no || "-" }}</td>
              <td>{{ row.description || row.name }}</td>
              <td>{{ row.course_objective || "-" }}</td>
              <td>{{ row.capability_dimension || "-" }}</td>
              <td>{{ row.weight }}</td>
              <td>{{ row.sort_order }}</td>
            </tr>
          </tbody>
        </table>
        <table v-if="importPreview.error_rows.length">
          <thead><tr><th>行号</th><th>名称</th><th>错误</th></tr></thead>
          <tbody>
            <tr v-for="row in importPreview.error_rows" :key="`e-${row.row_no}`">
              <td>{{ row.row_no }}</td>
              <td>{{ row.name || "-" }}</td>
              <td class="danger">{{ row.error }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <table>
        <thead>
          <tr>
            <th>指标点编号</th>
            <th>指标点描述</th>
            <th>所属课程目标</th>
            <th>关联能力维度</th>
            <th>权重(%)</th>
            <th>排序</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in indicators" :key="item.id">
            <td>{{ item.indicator_no || "-" }}</td>
            <td>{{ item.description || item.name }}</td>
            <td>{{ item.course_objective || "-" }}</td>
            <td>{{ item.capability_dimension || "-" }}</td>
            <td>{{ item.weight }}</td>
            <td>{{ item.sort_order }}</td>
            <td>
              <button class="op-btn" @click="openEdit(item)">编辑</button>
              <button class="op-btn danger" @click="removeIndicator(item.id)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showEdit && !isAdminViewer" class="mask" @click.self="showEdit = false">
      <div class="card modal">
        <h3>编辑指标点</h3>
        <div class="edit-grid">
          <div class="field full">
            <label>所属课程大纲</label>
            <select v-model="editForm.outline_id">
              <option v-for="o in outlines" :key="`e-${o.id}`" :value="o.id">
                {{ o.course_name || o.title }}
              </option>
            </select>
          </div>
          <div class="field">
            <label>指标点编号</label>
            <input v-model="editForm.indicator_no" placeholder="请输入指标点编号" />
          </div>
          <div class="field">
            <label>指标点描述</label>
            <input v-model="editForm.description" placeholder="请输入指标点描述" />
          </div>
          <div class="field">
            <label>所属课程目标</label>
            <input v-model="editForm.course_objective" placeholder="请输入所属课程目标" />
          </div>
          <div class="field">
            <label>关联能力维度</label>
            <input v-model="editForm.capability_dimension" placeholder="请输入关联能力维度" />
          </div>
          <div class="field">
            <label>权重（%）</label>
            <input v-model.number="editForm.weight" type="number" min="0" max="100" />
          </div>
          <div class="field">
            <label>显示顺序</label>
            <input v-model.number="editForm.sort_order" type="number" min="0" />
          </div>
        </div>
        <div class="actions">
          <button class="btn-primary" @click="saveEdit">保存</button>
          <button class="op-btn" @click="showEdit = false">取消</button>
        </div>
      </div>
    </div>
    <div v-if="showOutlineEditModal && !isAdminViewer" class="mask" @click.self="showOutlineEditModal = false">
      <div class="card modal">
        <h3>编辑课程大纲</h3>
        <label>课程名称</label>
        <input v-model="outline.course_name" placeholder="请输入课程名称" />
        <label>课程代码</label>
        <input v-model="outline.course_code" placeholder="请输入课程代码" />
        <label>学分</label>
        <input v-model.number="outline.credits" type="number" step="0.5" placeholder="如：3" />
        <label>总学时</label>
        <input v-model.number="outline.total_hours" type="number" placeholder="如：48" />
        <label>课程简介</label>
        <textarea v-model="outline.course_intro" rows="6" placeholder="请输入课程简介"></textarea>
        <div class="actions">
          <button class="btn-primary" @click="saveOutlineFromModal">保存</button>
          <button class="op-btn" @click="showOutlineEditModal = false">取消</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useAuthStore } from "../store/auth";
import {
  addIndicatorApi,
  commitOutlineImportApi,
  commitIndicatorImportApi,
  deleteOutlineApi,
  delIndicatorApi,
  editIndicatorApi,
  downloadIndicatorTemplateApi,
  downloadOutlineTemplateApi,
  previewIndicatorExcelApi,
  importOutlineExcelApi,
  previewOutlineWordApi,
  commitOutlineWordImportApi,
  listIndicatorsApi,
  mySelectedOutlineApi,
  listOutlinesApi,
  saveOutlineApi
} from "../api/topic";

const props = defineProps({
  mode: {
    type: String,
    default: ""
  },
  readonly: {
    type: Boolean,
    default: false
  }
});
const route = useRoute();
const authStore = useAuthStore();
const isAdminViewer = computed(() => authStore.role === "admin");

const outline = reactive({
  id: null,
  course_name: "",
  course_code: "",
  credits: "",
  total_hours: "",
  course_intro: ""
});
const outlines = ref([]);
const outlineListPage = ref(1);
const outlineListPageSize = ref(5);
const outlineListTotal = ref(0);
const outlineListPages = computed(() => Math.max(1, Math.ceil(outlineListTotal.value / outlineListPageSize.value)));
const selectedOutlineId = ref("");
const indicator = reactive({
  indicator_no: "",
  description: "",
  course_objective: "",
  capability_dimension: "",
  weight: 0,
  sort_order: 0
});
const indicators = ref([]);
const readonlyIndicators = ref([]);
const outlineExcel = ref(null);
const outlineWord = ref(null);
const importingWord = ref(false);
const indicatorExcel = ref(null);
const importPreview = reactive({
  token: "",
  total: 0,
  valid_count: 0,
  error_count: 0,
  valid_rows: [],
  error_rows: []
});
const outlineImportPreview = reactive({
  token: "",
  total: 0,
  valid_count: 0,
  error_count: 0,
  valid_rows: [],
  error_rows: []
});
const wordImportPreview = reactive({
  token: "",
  outline: {
    course_name: "",
    course_code: "",
    credits: null,
    total_hours: null,
    course_intro_preview: ""
  },
  indicators: [],
  indicator_count: 0,
  total_weight: 0
});
const showEdit = ref(false);
const showOutlineEditModal = ref(false);
const editForm = reactive({
  id: null,
  outline_id: "",
  indicator_no: "",
  description: "",
  course_objective: "",
  capability_dimension: "",
  weight: 0,
  sort_order: 0
});
const totalWeight = computed(() =>
  indicators.value.reduce((sum, i) => sum + Number(i.weight || 0), 0).toFixed(2)
);
const readonlyTotalWeight = computed(() =>
  readonlyIndicators.value.reduce((sum, i) => sum + Number(i.weight || 0), 0).toFixed(2)
);
const showOutlineEdit = computed(() => props.mode === "outline");
const showOutlineList = computed(() => props.mode === "outline-list");
const showIndicator = computed(() => props.mode === "indicator");
const showReadonlyEmptyHint = computed(() => props.readonly && outlines.value.length === 0);
const pageTitle = computed(() => {
  if (props.mode === "indicator") {
    return isAdminViewer.value ? "课程指标" : "指标点";
  }
  if (props.mode === "outline-list") return "课程大纲列表";
  return "课程大纲";
});
const pageDesc = computed(() => {
  if (props.readonly) {
    return "查看当前选题关联的课程大纲正文，以及该大纲下的课程指标点。";
  }
  if (isAdminViewer.value && props.mode === "outline-list") {
    return "管理员仅可查看全校课程大纲列表，不可编辑或删除。";
  }
  if (isAdminViewer.value && props.mode === "indicator") {
    return "管理员仅可查看各课程大纲下的课程指标点，不可新增、导入、编辑或删除。";
  }
  if (props.mode === "indicator") {
    return "指标点挂在课程大纲下；发布课题时选择大纲后，成果审核将按该大纲的指标点评分。";
  }
  if (props.mode === "outline-list") {
    return "支持查看、编辑和删除已上传课程大纲。";
  }
  return "支持课程大纲在线编辑、Excel 导入及 Word AI 识别预览导入。";
});

function extractList(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
}

async function loadIndicators() {
  if (!selectedOutlineId.value) {
    indicators.value = [];
    return;
  }
  const res = await listIndicatorsApi({ outline_id: selectedOutlineId.value });
  indicators.value = res.data || [];
}

async function loadReadonlyIndicators() {
  if (!props.readonly) {
    readonlyIndicators.value = [];
    return;
  }
  const oid = outline.id;
  if (!oid) {
    readonlyIndicators.value = [];
    return;
  }
  const res = await listIndicatorsApi({ outline_id: oid });
  readonlyIndicators.value = res.data || [];
}

watch(selectedOutlineId, () => {
  if (showIndicator.value) {
    loadIndicators();
  }
});

async function saveOutline() {
  await saveOutlineApi({
    ...outline,
    title: outline.course_name,
    content: outline.course_intro
  });
  await loadOutlines();
  window.alert("大纲保存成功");
}

function pickExcel(e) {
  cancelOutlineImport();
  outlineExcel.value = e.target.files?.[0] || null;
}
function pickWord(e) {
  cancelWordImport();
  outlineWord.value = e.target.files?.[0] || null;
}
function pickIndicatorExcel(e) {
  indicatorExcel.value = e.target.files?.[0] || null;
}

async function importExcel() {
  const res = await importOutlineExcelApi(outlineExcel.value);
  Object.assign(outlineImportPreview, res.data || {});
}

async function commitOutlineImport() {
  await commitOutlineImportApi(outlineImportPreview.token);
  cancelOutlineImport();
  await loadOutlines();
  window.alert("课程大纲导入成功");
}

async function previewWord() {
  if (!outlineWord.value) {
    window.alert("请先选择 Word 文件");
    return;
  }
  importingWord.value = true;
  try {
    const res = await previewOutlineWordApi(outlineWord.value);
    const data = res.data || {};
    Object.assign(wordImportPreview, {
      token: data.token || "",
      outline: data.outline || {},
      indicators: data.indicators || [],
      indicator_count: data.indicator_count || 0,
      total_weight: data.total_weight || 0
    });
  } catch (error) {
    const msg = error?.response?.data?.message;
    if (msg) {
      window.alert(msg);
    } else if (error?.code === "ECONNABORTED") {
      window.alert("AI 识别超时，请稍后重试或精简 Word 文档内容");
    } else {
      window.alert("AI 识别失败，请检查网络、DeepSeek 配置及 Word 文档格式（仅支持 .docx）");
    }
  } finally {
    importingWord.value = false;
  }
}

async function commitWordImport() {
  if (!wordImportPreview.token) return;
  try {
    const res = await commitOutlineWordImportApi(wordImportPreview.token);
    cancelWordImport();
    outlineWord.value = null;
    await loadOutlines();
    const created = res.data?.outline;
    if (created) {
      pickOutline(created);
      selectedOutlineId.value = created.id;
      await loadIndicators();
    }
    window.alert(`导入成功，新增指标点 ${res.data?.indicator_count || 0} 个`);
  } catch (error) {
    window.alert(error?.response?.data?.message || "导入失败");
  }
}

function cancelWordImport() {
  Object.assign(wordImportPreview, {
    token: "",
    outline: {
      course_name: "",
      course_code: "",
      credits: null,
      total_hours: null,
      course_intro_preview: ""
    },
    indicators: [],
    indicator_count: 0,
    total_weight: 0
  });
}

function cancelOutlineImport() {
  Object.assign(outlineImportPreview, {
    token: "",
    total: 0,
    valid_count: 0,
    error_count: 0,
    valid_rows: [],
    error_rows: []
  });
  outlineExcel.value = null;
}

function startCreateOutline() {
  outline.id = null;
  outline.course_name = "";
  outline.course_code = "";
  outline.credits = "";
  outline.total_hours = "";
  outline.course_intro = "";
}

function pickOutline(item) {
  outline.id = item.id || null;
  outline.course_name = item.course_name || item.title || "";
  outline.course_code = item.course_code || "";
  outline.credits = item.credits ?? "";
  outline.total_hours = item.total_hours ?? "";
  outline.course_intro = item.course_intro || item.content || "";
}

function openOutlineEdit(item) {
  pickOutline(item);
  showOutlineEditModal.value = true;
}

async function saveOutlineFromModal() {
  await saveOutline();
  showOutlineEditModal.value = false;
}

async function removeOutline(id) {
  if (!window.confirm("确认删除该课程大纲吗？")) return;
  await deleteOutlineApi(id);
  await loadOutlines();
  if (!outlines.value.length && outlineListTotal.value > 0 && outlineListPage.value > 1) {
    outlineListPage.value -= 1;
    await loadOutlines();
  }
  if (outline.id === id) {
    startCreateOutline();
  }
}

async function downloadOutlineTemplate() {
  const blob = await downloadOutlineTemplateApi();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "outline_template.xlsx";
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

async function addIndicator() {
  if (!selectedOutlineId.value) {
    window.alert("请先选择课程大纲");
    return;
  }
  await addIndicatorApi({
    ...indicator,
    outline_id: Number(selectedOutlineId.value)
  });
  indicator.indicator_no = "";
  indicator.description = "";
  indicator.course_objective = "";
  indicator.capability_dimension = "";
  indicator.weight = 0;
  indicator.sort_order = 0;
  await loadIndicators();
}

async function removeIndicator(id) {
  await delIndicatorApi(id);
  await loadIndicators();
}

function openEdit(item) {
  editForm.id = item.id;
  editForm.outline_id = item.outline_id || "";
  editForm.indicator_no = item.indicator_no || "";
  editForm.description = item.description || item.name || "";
  editForm.course_objective = item.course_objective || "";
  editForm.capability_dimension = item.capability_dimension || "";
  editForm.weight = Number(item.weight || 0);
  editForm.sort_order = Number(item.sort_order || 0);
  showEdit.value = true;
}

async function saveEdit() {
  await editIndicatorApi(editForm.id, {
    indicator_no: editForm.indicator_no,
    description: editForm.description,
    course_objective: editForm.course_objective,
    capability_dimension: editForm.capability_dimension,
    weight: editForm.weight,
    sort_order: editForm.sort_order,
    outline_id: editForm.outline_id ? Number(editForm.outline_id) : null
  });
  showEdit.value = false;
  await loadIndicators();
}

async function downloadTemplate() {
  const blob = await downloadIndicatorTemplateApi();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "indicator_template.xlsx";
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

async function previewIndicator() {
  if (!selectedOutlineId.value) {
    window.alert("请先选择课程大纲");
    return;
  }
  if (!indicatorExcel.value) {
    window.alert("请先选择 Excel 文件");
    return;
  }
  const res = await previewIndicatorExcelApi(indicatorExcel.value, selectedOutlineId.value);
  Object.assign(importPreview, res.data);
}

async function commitIndicatorImport() {
  await commitIndicatorImportApi(importPreview.token);
  cancelIndicatorImport();
  await loadIndicators();
  window.alert("指标点导入成功");
}

function cancelIndicatorImport() {
  Object.assign(importPreview, {
    token: "",
    total: 0,
    valid_count: 0,
    error_count: 0,
    valid_rows: [],
    error_rows: []
  });
  indicatorExcel.value = null;
}

async function loadOutlines() {
  if (props.readonly) {
    const res = await mySelectedOutlineApi();
    const selectedOutline = res.data || null;
    outlines.value = selectedOutline ? [selectedOutline] : [];
    if (selectedOutline) {
      pickOutline(selectedOutline);
    } else {
      startCreateOutline();
    }
    await loadReadonlyIndicators();
    return;
  }
  const res = await listOutlinesApi(
    showOutlineList.value
      ? { page: outlineListPage.value, page_size: outlineListPageSize.value }
      : {}
  );
  outlines.value = extractList(res.data);
  if (showOutlineList.value) {
    const pagination = res.pagination || {};
    outlineListPage.value = pagination.page || outlineListPage.value;
    outlineListPageSize.value = pagination.page_size || outlineListPageSize.value;
    outlineListTotal.value = pagination.total ?? outlines.value.length;
  } else {
    outlineListTotal.value = outlines.value.length;
  }
  if (!outlines.value.length) {
    startCreateOutline();
    return;
  }
  const queryId = Number(route.query?.id || 0);
  if (queryId) {
    const target = outlines.value.find((x) => Number(x.id) === queryId);
    if (target) {
      pickOutline(target);
      return;
    }
  }
  if (!outline.id && showOutlineEdit.value) {
    pickOutline(outlines.value[0]);
  }
}

async function changeOutlineListPage(nextPage) {
  outlineListPage.value = Math.min(Math.max(1, nextPage), outlineListPages.value);
  await loadOutlines();
}
onMounted(async () => {
  await loadOutlines();
  if (showIndicator.value && outlines.value.length) {
    selectedOutlineId.value = outlines.value[0].id;
  }
  await loadIndicators();
});
</script>

<style scoped>
.page-head h2 {
  margin: 0;
}
.page-head p {
  margin: 6px 0 0;
  color: #64748b;
}
.outline-edit-box {
  margin-top: 12px;
}
.indicator-readonly-box {
  margin-top: 12px;
}
.indicator-readonly-box h3 {
  margin: 0;
}
.outline-form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 12px;
}
.box {
  padding: 16px;
}
.box h3 {
  margin: 0 0 12px;
}
label {
  font-size: 13px;
  color: #475569;
}
input, textarea {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 8px 10px;
  margin-top: 6px;
  margin-bottom: 10px;
}
.actions {
  display: flex;
  justify-content: flex-end;
}
.head-actions {
  justify-content: flex-start;
  margin-bottom: 8px;
}
.import-row {
  display: flex;
  align-items: end;
  justify-content: flex-start;
  gap: 10px;
  margin-bottom: 0;
}
.import-file {
  min-width: 320px;
}
.outline-import-block {
  margin-top: 8px;
}
.section-divider {
  height: 1px;
  background: #e2e8f0;
  margin: 8px 0 12px;
}
.weight-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.weight-tag {
  padding: 4px 10px;
  border-radius: 999px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: 12px;
}
.indicator-form-card {
  margin: 12px 0;
  padding: 12px;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #f8fafc;
}
.indicator-form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 12px;
}
.indicator-toolbar {
  margin-top: 10px;
  display: flex;
  gap: 10px;
  align-items: end;
  flex-wrap: wrap;
}
.indicator-upload {
  min-width: 240px;
}
.indicator-upload input {
  margin: 6px 0 0;
}
.helper {
  margin: 8px 0 2px;
  color: #64748b;
  font-size: 13px;
}
.grow {
  min-width: 300px;
  flex: 1;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.field.small {
  min-width: 130px;
}
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; color: #475569; font-weight: 600; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 4px 8px; }
.danger { color: #b91c1c; }
.pager {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  color: #475569;
  font-size: 13px;
  flex-wrap: wrap;
}
.pager select {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 5px 8px;
  color: #334155;
  background: #fff;
}
.preview-box {
  margin: 10px 0 14px;
  padding: 10px;
  border: 1px dashed #cbd5e1;
  border-radius: 10px;
}
.preview-subtitle {
  margin: 12px 0 8px;
  font-size: 14px;
  color: #334155;
}
.outline-list-box {
  margin-top: 12px;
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
  width: 560px;
  padding: 16px;
}
.edit-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.edit-grid .field.full {
  grid-column: 1 / -1;
}
.outline-pick select {
  width: 100%;
  max-width: 420px;
}
@media (max-width: 980px) {
  .edit-grid { grid-template-columns: 1fr; }
  .indicator-form-grid { grid-template-columns: 1fr; }
  .outline-form-grid { grid-template-columns: 1fr; }
  .import-file { min-width: 100%; }
}
</style>
