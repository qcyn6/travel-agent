# 山海拾光｜AI 旅游助手

一个可以“聊旅游，也能排行程”的 Web 项目。

用户既可以询问路线、天气、附近餐厅和旅行注意事项，也可以告诉系统想去哪、玩几天、喜欢什么，在确认需求后获得按天安排的旅游方案。

项目采用 Vue 3 + FastAPI 开发。大语言模型负责理解需求、选择工具和组织回答；景点筛选、路线查询和时间安排由检索服务、地图工具及后端程序配合完成，不是让模型直接编写一份攻略。

## 可以做什么？

- **旅游问答**：介绍目的地，解答旅行准备、安全等问题。
- **信息查询**：查询路线、天气和指定地点附近的设施，展示相应卡片。
- **行程规划**：通过多轮对话收集需求，确认后生成每日景点和时间安排。
- **方案查看**：查看每日路线、酒店参考、可查询的天气及旅行建议。
- **历史记录**：返回查看自己的会话和旅行方案。
- **后台管理**：管理员可查看用户资料、对话和方案，维护景点资料和旅行指南。

## 两种模式，分别解决什么问题？

### 普通模式：解决一个具体问题

例如：

> 从杭州东站到雷峰塔，公共交通怎么走？
>
> 西湖附近有哪些餐厅？
>
> 去高原旅行需要准备什么？

普通模式由一个 LangChain ReAct Agent 处理。可以把 Agent 理解为“会根据问题选择工具的 AI 助手”：能直接回答就回答，需要外部信息时再查询。

它可以使用四类工具：**路线查询、天气查询、附近地点搜索、旅行指南检索**。工具设置了超时、重试和调用次数限制，避免无限等待或反复请求。每个会话独立保存消息和摘要。

同一条消息可以查询同一地点附近的多个类别，例如「上海外滩附近有哪些酒店和饭店」。查询结果按类别展示。

### 规划模式：把旅行想法整理成每日行程

例如：

> 我想去厦门玩三天，喜欢海边风光，节奏轻松一点。

系统会继续补充出发日期、每日游玩时间等条件。用户也可以修改需求，**只有确认需求后才开始正式规划**。

需求中的“兴趣”和“偏好”分开收集：兴趣回答想看什么类型的景点，提问选项来自数据库实际标签；偏好回答希望怎么玩，例如轻松少走路、强度高多逛一些或多留时间拍照。只说“海边风光”不会自动被视为喜欢轻松节奏；一句话明确提供两项时可以同时记录。

```text
用户描述旅行想法
    ↓
对话 Agent 收集需求，后端检查条件
    ↓
用户确认本次需求
    ↓
解析目的地 → 筛选景点并安排顺序 → 补路线、酒店和天气 → 检查并补充说明
    ↓
展示每日行程，并保存方案
```

正式规划由 LangGraph 串联四个阶段：

| 阶段 | 通俗说明 |
| --- | --- |
| 需求与目的地解析 | 整理确认过的条件，确定城市和停留天数 |
| 城市排程 | 找出符合兴趣的景点，结合偏好、距离、路线和开放信息安排游览 |
| 行程补全 | 组装每日计划，补充酒店参考、天气、交通和时间表 |
| 质量检查与内容增强 | 检查时间及路线风险，再补充景点介绍和旅行建议 |

当前支持 **1～3 天单城旅行、4～7 天同省 2～3 城旅行，最多 3 城**。出发日期从明天起，每日游玩时间需要明确提供。普通模式的闲聊不会自动变成规划条件。

## AI 和程序各自负责什么？

**AI 负责理解与表达**：理解问题和旅行偏好、选择问答工具、引导需求对话，以及补充行程介绍和建议。

**程序负责关键规则与安排**：检查日期、天数和省市关系，筛选景点，计算路线与时间，并检查行程风险。内容增强 Agent 不直接改写景点顺序和时间表。

景点候选来自本地景点库，先按城市和兴趣筛选，再结合 BM25 关键词检索和 Chroma 向量检索匹配文字偏好。旅行指南是另一类资料，用于注意事项等知识问答，不会直接作为景点加入行程。

加入住宿衔接后，如果原定景点无法排入当天时间段，系统会尝试后续景点及同城未安排的候选，并重新校验路线、营业时间和每日游玩时段。

景点入选后，系统使用其名称和所在城市向高德查询图片，不再与本地名称或坐标二次匹配。只有缓存里有可用图片地址才直接复用，无图结果不写入缓存；遇到超时或限流会有限重试。打开历史方案时，页面会自动补查缺失图片，图片加载失败会尝试备用地址。外部图片全部不可用时显示本地绘制、明确标注“非实拍”的旅行插画，不用无关照片冒充景点。图片仅用于展示，不改变景点及排程。

排程采用综合偏好和距离的启发式方法，也就是按规则逐步寻找合适安排，**不承诺得到全局最优路线**。

## 技术组成

| 部分 | 使用的技术及作用 |
| --- | --- |
| 页面 | Vue 3、TypeScript、Pinia、Vite：聊天、行程展示与管理后台 |
| 后端接口 | Python、FastAPI、Pydantic：处理请求、校验参数和组织业务 |
| 数据保存 | MySQL、同步 SQLAlchemy / PyMySQL：保存用户、景点、会话、任务及方案 |
| AI 对话与规划流程 | LangChain、LangGraph：工具调用、需求对话和正式规划编排 |
| 检索 | BM25、Chroma：结合关键词与语义匹配偏好 |
| 后台任务 | Redis Streams、独立 worker：派发并执行耗时规划任务 |
| 进度与恢复 | SSE 推送进度，MySQL 保存执行事件，SQLite 保存规划检查点 |
| 外部信息 | 高德地图、和风天气、大语言模型和文本嵌入服务 |

启用登录后，后端通过身份认证、角色校验和数据归属检查限制访问。普通用户只能访问自己的会话和方案；管理员可在后台管理相关资料。

## 本地运行

以下使用 **Conda 环境 + Windows PowerShell**，只介绍本地启动。项目目录以 `D:\travel-agent` 为例，其他电脑请替换路径。

**已有环境和配置，直接看第 4、5 步。** 每个命令块都包含进入项目目录的步骤，可以从新打开的 PowerShell 窗口直接执行。

### 1. 准备环境和项目

- 已安装 Miniconda 或 Anaconda；下方以 Python 3.12 创建项目环境（项目支持 Python 3.11～3.14）。
- Node.js 20.19+（20 系列）或 22.12+。
- 已启动的 MySQL，并准备好项目数据库。
- 模型、地图、天气及默认文本嵌入服务的可用密钥。
- Redis：使用缓存或独立规划队列时需要。

尚未下载项目时执行；已有项目则直接进入现有目录，不必重复克隆：

```powershell
Set-Location D:\
git clone https://github.com/qcyn6/travel-agent.git
Set-Location D:\travel-agent
```

### 2. 创建 Conda 环境并安装依赖

首次运行时创建环境：

```powershell
Set-Location D:\travel-agent
conda create -n travel-agent python=3.12 -y
conda activate travel-agent
```

如果已经有 `travel-agent` 环境，**跳过创建，只执行激活**，不要重新创建或删除已有环境。

确认当前 Python 属于项目环境，再安装依赖：

```powershell
Set-Location D:\travel-agent
conda activate travel-agent
python -c "import sys; print(sys.executable)"
python --version
node --version
python -m pip install -e .
npm.cmd --prefix frontend ci
```

Python 路径应指向 Conda 的 `envs\travel-agent` 目录，而不是系统 Python。依赖安装通常只需在首次运行或依赖变更时执行。

如果 PowerShell 不识别 `conda`，可以先在 Miniconda / Anaconda Prompt 中运行 `conda init powershell`，再关闭并重新打开 PowerShell。暂时不想调整终端配置，也可以直接在 Miniconda / Anaconda Prompt 中激活环境并运行 Python、npm 命令；文件复制和健康检查等 PowerShell 命令仍在 PowerShell 中执行。

### 3. 填写配置

首次运行从示例创建 `.env`；下面的命令不会覆盖已有配置：

```powershell
Set-Location D:\travel-agent
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
notepad .env
```

重点检查以下配置，其他选项参考 [.env.example](.env.example)：

| 配置项 | 需要填写什么 |
| --- | --- |
| `APP_ENV` | 本地使用 `development` |
| `DATABASE_URL` | 自己的 MySQL 连接地址，包括账号、密码和数据库名 |
| `AUTH_REQUIRED`、`AUTH_SECRET` | 建议启用登录（`AUTH_REQUIRED=true`），并设置随机签名密钥 |
| `BOOTSTRAP_ADMIN_USERNAME`、`BOOTSTRAP_ADMIN_PASSWORD` | 首次创建管理员时使用的账号和强密码 |
| `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` | 模型服务密钥、接口地址及账号实际可用的模型名 |
| `AMAP_API_KEY` | 高德地图密钥 |
| `QWEATHER_API_KEY`、`QWEATHER_API_HOST` | 和风天气密钥及分配的服务地址 |
| `DASHSCOPE_API_KEY` | 默认文本嵌入服务的密钥 |
| `PLANNING_QUEUE_ENABLED` | 简单本地体验设为 `false`；使用独立 worker 设为 `true` |
| `REDIS_URL` | 自己的 Redis 连接地址；启用队列时必须配置 |

**数据准备说明：** MySQL 数据库需提前创建。`DATABASE_AUTO_INITIALIZE=true` 时，后端会创建表并写入或更新基础省市目录，但不会自动恢复完整景点资料。完整规划和检索还需要相应的景点数据及匹配的向量索引。数据库备份、密钥和部分本地数据不随 Git 仓库提供。旅行指南索引可在管理后台同步，景点索引可通过管理员接口按城市刷新。

`.env` 只保存在本地，不要提交到版本库，也不要把包含真实密钥和密码的内容贴到公开材料中。

### 4. 启动后端与前端

先确保 MySQL 已运行。若 `.env` 中配置了 Redis，请确保 Redis 也已运行。

分别打开两个 PowerShell 窗口，执行下面的命令。

**终端 1：启动后端**

```powershell
cd D:\travel-agent
conda activate travel-agent
python -m uvicorn backend.main:app --port 8000
```

**终端 2：启动前端**

```powershell
cd D:\travel-agent
npm.cmd --prefix frontend run dev
```

启动后打开：

- 页面：<http://localhost:5173/>
- 开发环境接口文档：<http://127.0.0.1:8000/docs>

这两个终端需要保持运行。停止时在对应终端按 `Ctrl+C`。

### 5. 可选：让独立 worker 执行规划

worker 是一个单独运行的后台进程，专门处理耗时的行程生成。Redis 队列负责派发任务，MySQL 保存任务和执行事件；页面通过 SSE 接收进度。

- `PLANNING_QUEUE_ENABLED=false`：只需前端和后端，规划在后端进程内执行。
- `PLANNING_QUEUE_ENABLED=true`：还需 Redis 和独立 worker；仅启动后端不会自动启动 worker。

使用独立 worker 时，先启动自己安装的 Redis，在 `.env` 中填写 `REDIS_URL`，并新增或修改：

```dotenv
PLANNING_QUEUE_ENABLED=true
```

保存配置并重启后端，再打开第三个 PowerShell 窗口，从默认目录完整执行：

```powershell
cd D:\travel-agent
conda activate travel-agent
python scripts/run_planning_worker.py
```

Redis 的启动命令取决于安装方式（服务、WSL 或容器）。后端和 worker 应使用同一个 Conda 环境及同一份配置；修改后端代码或 `.env` 后，都需要在原终端按 `Ctrl+C` 停止，再重新执行启动命令，重复运行命令不会自动更新旧进程。

### 常见启动问题

| 提示或现象 | 先检查什么 |
| --- | --- |
| `Port 5173 is already in use` | 可能已有前端运行，先打开页面确认，不要重复启动 |
| `规划队列未启用` | worker 只在 `PLANNING_QUEUE_ENABLED=true` 时启动，改完需保存配置 |
| 找不到 Python 模块或依赖 | 是否使用 `travel-agent` Conda 环境的 Python，依赖是否安装在这个环境中 |
| `Could not import runpy` 或标准库导入异常 | 检查 Conda 环境是否缺少文件或混用了不同版本的标准库；这类问题需修复环境，不能靠更换启动命令解决 |
| 数据库连接失败 | MySQL 是否启动，数据库是否存在，连接地址及账号权限是否正确 |
| Redis 连接失败 | Redis 是否启动，`REDIS_URL` 的地址、端口、密码是否正确 |
| 页面能打开，但无法聊天 | 后端是否运行，模型配置、网络及服务额度是否可用 |
| 任务一直等待 | 队列开启时，检查 Redis 连接和 worker 是否正常运行 |

可在另一个终端检查后端存活状态：

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/health
```

这个检查只表示后端能响应，不代表模型、地图、天气和完整规划都已验证通过。

## 目录说明

```text
backend/       后端接口、AI 对话、规划流程、检索和数据库操作
frontend/      聊天页面、行程展示和管理后台
data/          旅行指南、图片及本地运行数据
scripts/       独立规划 worker 的启动脚本
.env.example   配置示例，不包含真实密钥
```

## 使用边界

项目用于辅助旅游咨询和行程决策，不提供酒店、门票预订，也不承诺跨省规划、完整城际交通安排或预算最优化。

开放时间缺失不代表全天开放，远期天气可能无法查询，路线估算也不等于实时查询结果。模型及外部服务均可能出错，出发前仍需核实景点开放情况、交通和酒店信息。
