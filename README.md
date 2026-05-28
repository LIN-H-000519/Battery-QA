# AI 电池智能问答系统 MVP

这是面向面试展示的简化版 AI 电池智能问答系统框架。当前版本先搭好前后端真实联动、PDF 文献扫描、RAG 接口占位、CSV 寿命预测基线和过程文档。

## 技术栈

- Frontend: React + TypeScript + Vite
- Backend: FastAPI
- RAG: LangChain PDF processing + local NumPy vector store + OpenAI-compatible API
- Data: MySQL 配置预留，当前 MVP 使用内存日志和本地文件

## 当前目录

```text
backend/                 FastAPI 后端
frontend/                React 前端
data/papers/             本地 PDF 文献
data/uploads/            CSV 上传目录，不提交文件内容
storage/vectorstore/     本地向量库目录，不提交文件内容
docs/exploration-log.md  实现过程记录
docs/architecture.md     架构说明
```

## 后端启动

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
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
```

未填写时，`/api/chat` 和 `/api/documents/ingest` 会返回配置缺失提示，框架仍可启动。
