# AI 电池智能问答系统 MVP

这是面向面试展示的 AI 电池智能问答系统 MVP。当前版本已经打通前后端真实联动、本地 PDF RAG、引用展示、CSV SOH 预测、后端状态面板和可选 MySQL 持久化。CSV 寿命预测模块复用了 Task 1 的半经验 SOH 衰退算法。

## 技术栈

- Frontend: React + TypeScript + Vite
- Backend: FastAPI + NumPy/SciPy
- RAG: LangChain PDF processing + local NumPy vector store + BM25/Dense/Domain hybrid retrieval + OpenAI-compatible API
- Data: local vector store + optional MySQL persistence

## 当前目录

```text
backend/                 FastAPI 后端
frontend/                React 前端
data/papers/             本地 PDF 文献
data/uploads/            CSV 上传目录，不提交文件内容
storage/vectorstore/     本地向量库目录，不提交文件内容
docs/exploration-log.md  实现过程记录
docs/architecture.md     架构说明
docs/demo-checklist.md   面试演示流程
docs/mysql-setup.md      MySQL 本机启用说明
data/examples/           可提交的演示样例
```

`data/examples/retrieval_eval_questions.json` contains 20 fixed Chinese/English retrieval questions for regression checks and interview discussion.

## 后端启动

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

健康检查：

```powershell
Invoke-RestMethod http://localhost:8000/api/health
```

## 前端启动

本仓库已在 `.tools/node-v22.22.3-win-x64/` 安装便携版 Node.js 22。新终端里可以先把它放到当前会话 PATH 前面：

```powershell
$env:PATH=(Resolve-Path ".\.tools\node-v22.22.3-win-x64").Path + ";" + $env:PATH
node -v
```

```powershell
cd frontend
npm install
npm run dev
```

默认前端访问 `http://localhost:5173`，后端地址默认 `http://localhost:8000`。

## 大模型配置

复制 `.env.example` 为 `.env`，然后填写 OpenAI-compatible 服务：

```env
OPENAI_API_KEY=
OPENAI_BASE_URL=
CHAT_MODEL=
EMBEDDING_API_KEY=
EMBEDDING_BASE_URL=
EMBEDDING_MODEL=
MYSQL_HOST=
MYSQL_PORT=3306
MYSQL_USER=
MYSQL_PASSWORD=
MYSQL_DATABASE=
```

未填写 LLM / embedding 时，`/api/chat` 和 `/api/documents/ingest` 会返回配置缺失提示，框架仍可启动。未填写 MySQL 时，系统会使用内存日志并在 health 中显示 MySQL 未配置。

## MySQL 启用

如果本机已经安装 MySQL Server 8.x，可从项目根目录运行：

```powershell
.\scripts\setup_mysql.ps1 -WriteEnv
```

脚本会创建 `battery_qa` 数据库和 `battery_qa_user` 用户，并把连接信息写入本地 `.env`。详细步骤见 `docs/mysql-setup.md`。

## 面试演示

推荐按 `docs/demo-checklist.md` 走完整演示：

1. 启动后端和前端。
2. 确认右侧状态面板显示 10 篇 PDF、向量库 chunk 数和模型配置状态。
3. 使用页面里的示例问题测试 RAG 回答和引用。
4. 上传 `data/examples/soh_sample.csv` 测试 SOH 预测曲线。
5. 查看右侧最近日志，证明请求由后端真实处理。
