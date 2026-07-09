const { tokenKey, userKey } = require("../config/index");

function saveSession(token, user) {
  wx.setStorageSync(tokenKey, token);
  wx.setStorageSync(userKey, user || {});
}

function clearSession() {
  wx.removeStorageSync(tokenKey);
  wx.removeStorageSync(userKey);
}

function getUser() {
  return wx.getStorageSync(userKey) || null;
}

function isLoggedIn() {
  return !!wx.getStorageSync(tokenKey);
}

function redirectToLogin() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1];
  if (current && current.route === "pages/login/login") return;
  wx.reLaunch({ url: "/pages/login/login" });
}

function ensureStudent() {
  if (!isLoggedIn()) {
    redirectToLogin();
    return false;
  }
  const user = getUser();
  if (!user || user.role !== "student") {
    redirectToLogin();
    return false;
  }
  return true;
}

module.exports = {
  saveSession,
  clearSession,
  getUser,
  isLoggedIn,
  ensureStudent
};
