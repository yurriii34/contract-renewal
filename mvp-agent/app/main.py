# SPDX-License-Identifier: MIT
"""FastAPI 应用入口：登录页 / 角色工作台 / API / 全局异常兜底。"""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from app.core.config import ROOT, get
from app.core.response import fail
from app.api.routes import router as api_router
from app.auth.deps import AuthError

app = FastAPI(title=get("app", "name"), version=get("app", "version"))
app.include_router(api_router)
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")


def _html(name):
    p = ROOT / "templates" / name
    if p.exists():
        return HTMLResponse(p.read_text(encoding="utf-8"))
    return HTMLResponse("<h2>页面缺失，请访问 /docs 查看接口</h2>", status_code=404)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index():
    return _html("index.html")


@app.get("/login", response_class=HTMLResponse, include_in_schema=False)
def login_page():
    return _html("login.html")


@app.get("/app", response_class=HTMLResponse, include_in_schema=False)
def dashboard_page():
    return _html("dashboard.html")


@app.get("/flow", response_class=HTMLResponse, include_in_schema=False)
def flow_page():
    return _html("flow.html")


@app.exception_handler(AuthError)
async def auth_error_handler(request: Request, exc: AuthError):
    return fail("FORBIDDEN", exc.msg, 403)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return fail("BAD_REQUEST", "请求参数不合法", 422)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # 安全：对外只暴露异常类型，不返回堆栈/路径/配置
    return fail("INTERNAL", "内部错误：" + type(exc).__name__, 500)
