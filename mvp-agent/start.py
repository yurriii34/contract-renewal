# SPDX-License-Identifier: MIT
"""单端口启动入口：兼容本地与部署沙箱的 PORT 环境变量。"""
import os
import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, log_level="info")
