# Battery QA

Battery QA 是一个电池领域的本地文献问答与 SOH 寿命预测系统。系统使用 React + TypeScript 构建前端，Python FastAPI 构建后端，基于 LangChain 组件完成 PDF 文献处理，并通过本地向量检索、BM25、领域术语匹配和 RRF 融合实现可追溯的 RAG 问答。

## 功能概览

- 本地 PDF 文献导入、切分、向量化和检索。
- Hybrid RAG：Dense 语义检索 + BM25 关键词检索 + 电池领域术语检索 + RRF 融合。
- 带引用来源的问答结果：文件名、页码、片段、检索路线和分数可见。
- CSV 电池 SOH 预测：上传 `cycle,soh` 数据后返回预测曲线和关键指标。
- 可选 MySQL 持久化：记录系统事件、问答记录、预测记录和文献导入记录。
- 前端状态面板：展示 API、PDF 数量、chunk 数量、模型配置和数据库状态。

## 技术路线

前端使用 **React / TypeScript / Vite** 实现交互界面；后端使用 **Python FastAPI** 提供 REST API。文献问答部分使用 **LangChain RAG 流程**：`PyPDFLoader` 读取 PDF，`RecursiveCharacterTextSplitter` 切分文本，`OpenAIEmbeddings` 生成 embedding，`ChatOpenAI` 调用 OpenAI-compatible 大模型。检索层使用本地 NumPy 向量库，同时结合 BM25 和电池领域术语匹配提升召回稳定性。MySQL 是可选持久化层，未配置时系统仍可用内存日志运行。

## 目录结构

```text
backend/                 FastAPI 后端
backend/app/api/         API 路由
backend/app/core/        配置、日志和数据库存储
backend/app/services/    文献处理、RAG、SOH 预测服务
backend/tests/           后端接口和检索测试
frontend/                React + TypeScript + Vite 前端
data/papers/             本地 PDF 文献库
data/examples/           检索测试问题和 SOH 示例 CSV
data/uploads/            运行时上传目录，仅保留 .gitkeep
docs/architecture.md     系统架构说明
docs/mysql-setup.md      MySQL 本地配置说明
scripts/setup_mysql.ps1  MySQL 初始化脚本
storage/vectorstore/     运行时向量库目录，仅保留 .gitkeep
```

## 环境要求

- Python 3.11 推荐
- Node.js 20 或更新版本
- 可选：MySQL Server 8.x
- OpenAI-compatible Chat 和 Embedding 服务

## 后端启动

创建虚拟环境并安装依赖：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

复制环境变量模板：

```powershell
Copy-Item .env.example .env
```

填写 `.env` 中的模型配置：

```env
OPENAI_API_KEY=
OPENAI_BASE_URL=
CHAT_MODEL=
EMBEDDING_API_KEY=
EMBEDDING_BASE_URL=
EMBEDDING_MODEL=
```

启动后端：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

健康检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

## 前端启动

```powershell
cd frontend
npm install
npm run dev
```

访问：

```text
http://127.0.0.1:5173
```

默认后端地址是 `http://localhost:8000`。如需修改，可设置 `VITE_API_BASE_URL`。

## 导入 PDF 文献

将 PDF 放入：

```text
data/papers/
```

调用导入接口：

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/documents/ingest
```

生成的向量库位于 `storage/vectorstore/`，该目录不提交到 Git。

## SOH 预测 CSV

CSV 至少包含：

```text
cycle,soh
```

示例文件在：

```text
data/examples/
```

## 可选 MySQL

系统不依赖 MySQL 才能运行。配置 MySQL 后，问答、预测、导入和系统事件会写入数据库。

初始化本地数据库：

```powershell
.\scripts\setup_mysql.ps1 -WriteEnv
```

重启后端后，通过 `/api/health` 检查 `mysql_available`。更多说明见 `docs/mysql-setup.md`。

## 测试

后端测试：

```powershell
.\.venv\Scripts\python.exe -m pytest
```

前端构建：

```powershell
cd frontend
npm run build
```

## 开发规范

### 配置与密钥

- 不提交 `.env`、真实 API Key、数据库密码或本地服务地址中的敏感信息。
- 新增配置项时，同步更新 `.env.example` 和相关文档。
- 本地运行数据、日志、上传文件、向量库、依赖目录和构建产物必须保持在 `.gitignore` 中。

### 数据与文献

- `data/papers/` 中的 PDF 文件名使用清晰可追溯格式，建议为 `第一作者姓氏-年份-期刊-文献名.pdf`。
- PDF 文件名变更后，需要重新调用 `/api/documents/ingest`，确保 `file_name`、`paper_id`、`chunk_id` 和向量库元数据一致。
- `storage/vectorstore/` 是运行时产物，不直接提交。

### RAG 修改

- 修改检索逻辑时，要同时考虑 Dense、BM25、Domain 和 RRF 的影响。
- 不直接把不同量纲的分数粗暴相加；需要解释排序策略和分数含义。
- 新增领域术语时，应更新相关测试问题或检索测试。
- 问答 prompt 必须保持“基于给定文献片段回答，不足则说明不足”的约束。

### API 与前端

- 后端返回结构变化时，同步更新前端 TypeScript 类型。
- 前端只展示后端真实返回的数据，不使用静态假结果模拟问答或预测。
- 用户可见的错误信息要说明缺少配置、缺少文献、上传格式错误等具体原因。

### SOH 预测

- CSV 输入应继续兼容 `soh` 百分数和 0-1 比例。
- 修改预测算法时，要保留关键输出：预测曲线、关键循环点、MAE、RMSE、R² 和 80% SOH EOL 估计。
- 新增算法前优先补测试，再改实现。

### 测试与提交

提交前至少运行：

```powershell
.\.venv\Scripts\python.exe -m pytest
cd frontend
npm run build
```

推荐提交前检查：

```powershell
git status --short
git diff --cached --name-status
```

确认没有 `.env`、日志、向量库、上传文件、个人说明文档或密钥进入暂存区。

## 说明

- 当前实现使用 LangChain 构建 RAG 流程，未引入 LangGraph Agent。
- MySQL 是增强项，不是系统启动的硬依赖。
- PDF 文献随仓库提供，便于复现实验；长期维护时可考虑 Git LFS 或外部下载链接。
