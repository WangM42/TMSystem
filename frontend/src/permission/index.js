/**
 * 路由前置守卫：未登录跳转登录；已登录访问登录页则回首页；按 meta.roles 校验角色。
 */
import { useAuthStore } from "../store/auth";
import { buildDocumentTitle } from "../config/branding";

export function setupRouterGuards(router) {
  router.beforeEach((to, _from, next) => {
    const authStore = useAuthStore();

    // 无需登录的页面（如登录、无权限提示）
    if (to.meta.public) {
      if (to.path === "/login" && authStore.isLoggedIn) {
        return next("/");
      }
      return next();
    }

    if (!authStore.isLoggedIn) {
      return next("/login");
    }

    const allowedRoles = to.meta.roles;
    if (Array.isArray(allowedRoles) && allowedRoles.length > 0) {
      if (!allowedRoles.includes(authStore.role)) {
        return next("/unauthorized");
      }
    }

    next();
  });

  router.afterEach((to) => {
    const authStore = useAuthStore();
    const role = to.meta.public ? "" : authStore.role;
    document.title = buildDocumentTitle(role, to.meta?.title);
  });
}
