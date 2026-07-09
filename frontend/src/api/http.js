/**
 * 全局 Axios 实例：请求头附带 Bearer Token；响应直接返回 data 字段；401 清登录态并跳转登录页。
 */
import axios from "axios";
import { useAuthStore } from "../store/auth";

const http = axios.create({
  baseURL: "/",
  timeout: 12000
});

http.interceptors.request.use((config) => {
  const authStore = useAuthStore();
  if (authStore.token) {
    config.headers.Authorization = `Bearer ${authStore.token}`;
  }
  return config;
});

http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const authStore = useAuthStore();
    const status = error?.response?.status;
    if (status === 401) {
      authStore.logout();
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export default http;
