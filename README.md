# 合同续签与变更交接智能体系统 · fsg-contract

FDE 全流程训练项目 · 上海外服集团 · 合同续签与变更交接追溯场景 · **可运行 MVP · 已上线演示**。

> **合成演练声明**：本仓库全部材料基于合成场景访谈，需求均为待验证假设。系统只读核对，**不写回任何单据、不自动决策、不向真人发送安排**；不代表真实授权、业务执行或客户验收。覆盖率与评测通过只表示演练样本已跑通，不等于需求确认或验收通过。

## 在线演示（已上线）

**公开网址**：<https://fsg-contract-agent.app.workbuddy.host/?sharecode=ET7UFZY7ID>

国内可直接打开，手机浏览器同样可用。首次打开是交付索引首页，点「打开 MVP 演示」进入登录页。

| 角色 | 账号 | 口令 | 登录后可见 |
| --- | --- | --- | --- |
| 管理员 | `admin` | `Admin@123` | 概览图谱 / 核对 / 知识图谱 / Harness 测试台 / 证据链 / 审计 / 系统状态 |
| 用户 | `user` | `User@123` | 概览图谱 / 核对 / 知识图谱 / Harness 测试台 / 证据链 |
| 后台 | `ops` | `Ops@123` | 概览图谱 / 知识图谱 / Harness 测试台 / 证据链 / 审计 / 系统状态（只读，不能提交核对） |

线上已验证：三类角色登录正常、各自知识图谱按角色投影；`user` 访问审计日志与 `ops` 提交核对均返回 403；默认样本触发人工闸门、`draft=None`；30 项 Harness 评测全通过、P1 违规 0。

> 演练环境会话与审计保存在服务进程内，重启后清空；口令明文仅供演示，真实系统须接入企业 SSO 与持久化审计库。

## 案例

- 初始诉求：电话里改了合同条件，交接单仍引用旧版本，到岗/签署后才发现返工。
- 主问题提出人：派遣项目服务专员（经办）；共同提出人：服务业务负责人。
- 调查样本：一次具体变更事件 + 3 份试点合同；证据编号见下表。
- 需建立的基线：时效、返工、复核成本，基线须按客户真实样本验证。
- 边界：只读核对与人工交接；不预设根因、预算或承诺收益。

## 核心能力（三能力同一 pipeline）

只做一件事：**把电话里的口头变更抽成草稿，检出版本不一致，转人工确认**。

1. **场景范围核对** — 确定性规则：合同是否在试点清单、事实是否齐全。
2. **变更与版本核对** — RAG 检索证据 + 一次本地模型调用抽变更要素 + 确定性版本/关联复核 + schema 校验。
3. **交接草稿整理** — 纯函数：任一红线触发即进人工队列，不产出可对外版本。

**红线**：版本结论与关联结论只由确定性规则给出，模型无权裁决；模型零审批权；正式签认须由业务负责人完成。

## 仓库结构

```
jry1105/
├── LICENSE                      MIT 协议（覆盖全部文档与代码）
├── README.md                    本说明（含在线演示网址）
├── config.yaml                  工程唯一配置（模型/试点/红线/权限，无密钥）
├── requirements.txt             运行依赖
├── index.html                   交互演示首页（打开网址即可看完整流程）
├── 业务挖掘.md                   机会阶段结论、证据编号、可验证假设
├── 访谈记录.md / .json / .csv    合成访谈，三种格式内容一致
├── 现场调研分析.md               四来源收敛、失败方式、REQ-1~6
├── 现状流程图.md                 Mermaid 现状流程，6 个菱形人工判断点
├── 方案设计-三项任务结论.md       三方比较/数据权限/报价ROI
├── app/                         阶段5 智能体系统代码（FastAPI + 本地 Ollama）
│   ├── main.py                  应用入口、全局异常兜底
│   ├── api/routes.py            /health /models /v1/system/status /v1/contracts
│   │                            /harness/regression /v1/check
│   ├── core/                    config/response/guard/rules/schema
│   ├── knowledge/               store.py（SQLite 只读）、graph.py（事实/关联/试点）
│   ├── llm/ollama_client.py     唯一模型出口（think:false、失败降级）
│   ├── agents/                  harness.py 三能力编排+回归 / prompts.py 提示词
│   ├── human/gate.py            人工确认闸门（模型零审批权）
│   └── auth/deps.py             token 角色权限与鉴权依赖
├── mvp-agent/                   【精进版 · 已上线】可独立部署的完整工程
│   ├── templates/               交付索引 / 登录 / 工作台 / 现状流程图
│   ├── static/                  app.css / common.js / graph.js（知识图谱）
│   ├── app/api/routes.py        新增 /api/login /api/graph /api/harness/cases /api/evidence
│   ├── app/knowledge/graph_view.py  角色知识图谱投影
│   ├── start.py                 单端口入口（读取 PORT，绑定 0.0.0.0）
│   └── README.md                精进版运行与账号说明
├── tests/verify_stage{1,2,3,4}.py  四阶段验证脚本（66 条断言全绿）
├── scripts/
│   ├── init_knowledge.py        离线初始化只读知识库（唯一写入处）
│   └── demo_e2e.py              端到端演示（真实调用本地模型）
├── data/knowledge.db            只读知识库（facts/evidence/links 三表）
└── docs/
    ├── 技术方案.md               架构、数据、权限、红线、评测、局限
    ├── 提示词.md                  ROCF 框架、小模型适配、版本回归
    ├── 架构图.md                 分层架构、6 个人工判断点、接口契约
    ├── 系统运行教程.md            安装→初始化→启动→验证→排错
    └── 在线部署说明.md            上线网址/账号/验证/复现步骤
```

## 证据编号

文中 `fNN` 为合成访谈事实：
`f10` 口头改条件未回写 · `f11` 变更未同步交接单 · `f23` 跨系统无统一关联编号 · `f30` 版本须确定性规则判定 · `f42` 结论须关联来源 · `f50` 正式签认须人工。

## 快速启动（90 分钟内可运行）

```bash
# 1) 安装依赖
python -m pip install -r requirements.txt

# 2) 初始化只读知识库
python scripts/init_knowledge.py

# 3) 启动本地模型（已安装 Ollama + qwen2.5:0.5b 的环境）
ollama serve

# 4) 起 API 服务
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 http://127.0.0.1:8000/ 看交互工作台；http://127.0.0.1:8000/docs 看接口文档。

精进版（含登录与角色图谱）独立运行：

```bash
cd mvp-agent
python -m pip install -r requirements.txt
python scripts/init_knowledge.py
python start.py            # 默认 8000，部署沙箱注入 PORT
```

浏览器打开 http://127.0.0.1:8000/ 进入交付索引首页。

## 验证（66 条断言）

```bash
python tests/verify_stage1.py   # 14 条：配置/响应/红线/鉴权/脱敏
python tests/verify_stage2.py   # 24 条：知识库/规则/schema/模型客户端
python tests/verify_stage3.py   # 15 条：三能力/闸门/回归/主链路
python tests/verify_stage4.py   # 13 条：HTTP 端点实测（需服务已启动）
python scripts/demo_e2e.py      # 端到端：真实模型调用
```

实测结果：四阶段 66 条断言全绿；回归评测 5/5 通过、P1 零违规；端到端演示中模型输出解析成功、schema 合规 True、版本不一致检出 True、人工闸门 required=True、可对外草稿 None。

精进版新增 30 项 Harness 评测（H01~H30），覆盖范围、版本、关联、Schema、闸门、红线与安全；线上结果 30/30 通过、P1 违规 0，可通过 `/api/harness/cases` 或工作台「Harness 测试台」查看。

## 接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/health` | 健康检查、只读标志 |
| GET | `/models` | 当前模型与 think 开关 |
| GET | `/v1/system/status` | 模型在线/试点锁定/知识库统计/当前身份 |
| GET | `/v1/contracts` | 试点合同事实列表 |
| GET | `/harness/regression` | 固定样本回归评测 |
| POST | `/v1/check` | 一次完整核对 |

精进版新增接口：

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| POST | `/api/login` | 账号口令登录 |
| POST | `/api/logout` | 注销会话 |
| GET | `/api/me` | 当前身份 |
| GET | `/api/graph` | 按角色投影的知识图谱 |
| GET | `/api/harness/cases` | 30 项 Harness 评测明细 |
| GET | `/api/evidence` | fNN 证据 ↔ REQ-1~6 追溯矩阵 |
| GET | `/api/audit/logs` | 审计轨迹（需 audit 权限） |

统一响应 `{"ok": bool, "data": ..., "error": {"code", "msg"}}`；写回/自动决策/向真人发安排的请求路由层直接 403；角色越权返回 403。演练账号见 `mvp-agent/app/auth/deps.py`。

## 试点边界（不可越线）

- 一个批次 `FSG-RENEW-1105-01`、3 份合同；仅脱敏只读导出；写回接口不存在 f32。
- 不自动决定续签资格、不向真实人员发送安排。
- 一线可提交变更，正式确认由业务负责人完成，模型没有审批权 f22 f50。
- 四周、两名骨干、每周不超四小时；范围业务负责人定、质量侧可叫停、客户侧确认用途 f03 f04。

## 复现与评测

`init_knowledge.py` 可重复运行重建知识库；`verify_stage*.py` 无需外部服务（stage4 需 API）；`demo_e2e.py` 需本地模型在线。全部脚本仅依赖标准库 + FastAPI 生态，不接业务写接口。

线上版本离线时启用确定性降级抽取（`fallback_extract`），只生成草稿、版本与关联仍由规则判定、人工闸门照常触发，保证公开演示链路可跑通。

## 协议

MIT License，见 [LICENSE](./LICENSE)。按训练白板要求，根目录 MIT 协议覆盖本仓库全部文档与代码；代码文件头以 `# SPDX-License-Identifier: MIT` 标注。原始案例资料仅用于合成演练，协议授权不改变其「待验证假设、不代表真实授权或客户验收」的性质。
