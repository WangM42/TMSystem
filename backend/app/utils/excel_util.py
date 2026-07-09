"""Excel工具：读取、导出、模板生成等。"""
import io
import os
from datetime import datetime

import pandas as pd

# 读取Excel行数据
def read_excel_rows(file_path):
    # 读取Excel文件
    df = pd.read_excel(file_path, engine="openpyxl")
    # 填充空值
    df = df.fillna("")
    return df.to_dict(orient="records")

# 导出错误行到Excel
def export_error_rows_to_excel(error_rows, output_dir):
    # 创建目录
    os.makedirs(output_dir, exist_ok=True)
    # 生成文件名
    filename = f"import_errors_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
    # 生成完整路径
    full_path = os.path.join(output_dir, filename)
    # 导出Excel文件
    pd.DataFrame(error_rows).to_excel(full_path, index=False, engine="openpyxl")
    return full_path, filename

# 导出错误行到字节流
def export_error_rows_to_bytes(error_rows):
    # 创建字节流
    buffer = io.BytesIO()
    # 导出Excel文件
    pd.DataFrame(error_rows).to_excel(buffer, index=False, engine="openpyxl")
    # 设置指针到开始
    buffer.seek(0)
    return buffer

# 导出模板到字节流
def export_template_bytes():
    # 创建字节流
    buffer = io.BytesIO()
    # 模板行数据
    template_rows = [
        {
            "student_no": "22201501",
            "name": "张三",
            "phone": "13800000000",
            "class_name": "222015",
        }
    ]
    # 导出Excel文件
    pd.DataFrame(template_rows).to_excel(buffer, index=False, engine="openpyxl")
    # 设置指针到开始
    buffer.seek(0)
    return buffer
