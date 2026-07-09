const { request, uploadFile } = require("../utils/request");

function ensureTempFile() {
  const fs = wx.getFileSystemManager();
  const temp = `${wx.env.USER_DATA_PATH}/_empty.txt`;
  try {
    fs.writeFileSync(temp, " ", "utf8");
  } catch (_e) {}
  return temp;
}

module.exports = {
  listTasks: () => request({ url: "/api/tasks" }),
  submitTask: (taskId, content, filePath) => {
    const path = filePath || ensureTempFile();
    return uploadFile(`/api/tasks/${taskId}/submit`, path, { content: content || "" }, "files");
  },
  withdrawTask: (taskId) => request({ url: `/api/tasks/${taskId}/withdraw`, method: "POST" })
};
