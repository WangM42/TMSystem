/** 三端系统品牌文案 */
export const ROLE_BRANDING = {
  teacher: {
    shortTitle: "TMSystem（Teacher）",
    fullTitle: "实训项目管理系统（教师端）",
    documentTitle: "TMSystem（Teacher） 实训项目管理系统（教师端）"
  },
  student: {
    shortTitle: "TMSystem（Student）",
    fullTitle: "实训项目管理系统（学生端）",
    documentTitle: "TMSystem（Student） 实训项目管理系统（学生端）"
  },
  admin: {
    shortTitle: "TMSystem（Admin）",
    fullTitle: "实训项目管理系统（管理员端）",
    documentTitle: "TMSystem（Admin） 实训项目管理系统（管理员端）"
  }
};

export const DEFAULT_BRANDING = {
  shortTitle: "TMSystem",
  fullTitle: "实训项目管理系统",
  documentTitle: "TMSystem 实训项目管理系统"
};

export function getBranding(role) {
  return ROLE_BRANDING[role] || DEFAULT_BRANDING;
}

export function buildDocumentTitle(role, pageTitle) {
  const branding = getBranding(role);
  if (!pageTitle) {
    return branding.documentTitle;
  }
  return `${pageTitle} - ${branding.documentTitle}`;
}
