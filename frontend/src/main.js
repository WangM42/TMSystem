/**
 * 前端单页应用入口：挂载根组件、全局状态（Pinia）与 Vue Router。
 */
import { createApp } from "vue";
import { createPinia } from "pinia";

import App from "./App.vue";
import router from "./router";
import "./style.css";
import "./styles/student-theme.css";
import "./styles/teacher-theme.css";
import "./styles/admin-theme.css";

const app = createApp(App);
app.use(createPinia());
app.use(router);
app.mount("#app");
