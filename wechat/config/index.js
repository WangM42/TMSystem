/**
 * 后端 API 根地址
 *
 * 模拟器开发：
 * 1. 微信开发者工具 → 详情 → 本地设置
 * 2. 勾选「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」
 *
 * 真机预览/正式版：必须使用 HTTPS 且在微信公众平台配置 request 合法域名
 */

// 模拟器连本机后端（二选一，与后端端口一致）
const DEV_BASE_URL = "http://127.0.0.1:5000";
// const DEV_BASE_URL = "http://localhost:5000";

// 真机调试同局域网时，改为电脑局域网 IP，例如 "http://192.168.1.100:5000"
// 且须在公众平台配置该域名为合法域名（须 HTTPS，HTTP 仅模拟器+关闭校验可用）
const DEV_LAN_BASE_URL = "";

const PROD_BASE_URL = "https://your-domain.com";

let envVersion = "develop";
try {
  const accountInfo = wx.getAccountInfoSync ? wx.getAccountInfoSync() : null;
  envVersion = (accountInfo && accountInfo.miniProgram && accountInfo.miniProgram.envVersion) || "develop";
} catch (_e) {}
const isRelease = envVersion === "release";

function resolveDevBaseUrl() {
  if (DEV_LAN_BASE_URL) {
    return DEV_LAN_BASE_URL;
  }
  return DEV_BASE_URL;
}

module.exports = {
  baseUrl: isRelease ? PROD_BASE_URL : resolveDevBaseUrl(),
  tokenKey: "tms_token",
  userKey: "tms_user"
};
