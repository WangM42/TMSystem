const { baseUrl, tokenKey } = require("../config/index");

function formatRequestError(err) {
  const msg = (err && (err.errMsg || err.message)) || "网络错误";
  if (msg.includes("domain list") || msg.includes("url not in domain")) {
    return (
      "请求域名未加入合法域名列表。模拟器开发：请在微信开发者工具「详情 → 本地设置」" +
      "勾选「不校验合法域名、web-view、TLS 版本以及 HTTPS 证书」，并确认 config/index.js 中 API 地址正确。" +
      "真机预览须使用 HTTPS 并在微信公众平台配置 request 合法域名。"
    );
  }
  if (
    msg.includes("ERR_CONNECTION_REFUSED") ||
    msg.includes("errcode:-102") ||
    msg.includes("connect fail")
  ) {
    return (
      `无法连接后端 ${baseUrl}（连接被拒绝）。\n` +
      "1. 确认后端已启动：在 backend 目录执行 python run.py\n" +
      "2. 模拟器请使用 http://127.0.0.1:5000\n" +
      "3. 真机预览勿用 127.0.0.1（会指向手机本身），请在 config/index.js 设置 DEV_LAN_BASE_URL 为电脑局域网 IP，如 http://192.168.1.100:5000"
    );
  }
  if (msg.includes("timeout")) {
    return `连接后端 ${baseUrl} 超时，请检查网络与防火墙。`;
  }
  return msg;
}

function getToken() {
  return wx.getStorageSync(tokenKey) || "";
}

function request(options) {
  const { url, method = "GET", data, header = {} } = options;
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${baseUrl}${url}`,
      method,
      data,
      header: {
        "Content-Type": "application/json",
        Authorization: getToken() ? `Bearer ${getToken()}` : "",
        ...header
      },
      success(res) {
        const body = res.data || {};
        if (res.statusCode === 401) {
          wx.removeStorageSync(tokenKey);
          wx.reLaunch({ url: "/pages/login/login" });
          reject(new Error(body.message || "登录已过期"));
          return;
        }
        if (res.statusCode >= 200 && res.statusCode < 300) {
          if (body.code === 200 || body.code === 0 || body.success === true) {
            resolve(body);
            return;
          }
        }
        reject(new Error(body.message || "请求失败"));
      },
      fail(err) {
        reject(new Error(formatRequestError(err)));
      }
    });
  });
}

function uploadFile(url, filePath, formData = {}, name = "files") {
  return new Promise((resolve, reject) => {
    wx.uploadFile({
      url: `${baseUrl}${url}`,
      filePath,
      name,
      formData,
      header: {
        Authorization: getToken() ? `Bearer ${getToken()}` : ""
      },
      success(res) {
        let body = {};
        try {
          body = JSON.parse(res.data || "{}");
        } catch (_e) {
          reject(new Error("响应解析失败"));
          return;
        }
        if (res.statusCode === 401) {
          wx.reLaunch({ url: "/pages/login/login" });
          reject(new Error(body.message || "登录已过期"));
          return;
        }
        if (res.statusCode >= 200 && res.statusCode < 300) {
          if (body.code === 200 || body.code === 0 || body.success === true) {
            resolve(body);
            return;
          }
        }
        reject(new Error(body.message || "上传失败"));
      },
      fail(err) {
        reject(new Error(formatRequestError(err)));
      }
    });
  });
}

module.exports = { request, uploadFile, getToken };
