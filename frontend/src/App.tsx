import { FormEvent, useEffect, useMemo, useState } from "react";

type Health = {
  status: string;
  paper_count: number;
  papers_dir: string;
  llm_configured: boolean;
  embedding_configured: boolean;
  mysql_configured: boolean;
};

type Citation = {
  id: string;
  file_name: string;
  page: number | null;
  snippet: string;
};

type ChatResponse = {
  answer: string;
  citations: Citation[];
  retrieved_chunks: Citation[];
};

type Point = {
  cycle: number;
  soh: number;
};

type PredictionResponse = {
  file_name: string;
  method: string;
  observed_points: Point[];
  predicted_points: Point[];
  key_predictions: Point[];
};

type LogEvent = {
  id: string;
  timestamp: string;
  type: string;
  message: string;
  payload: Record<string, unknown>;
};

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [logs, setLogs] = useState<LogEvent[]>([]);
  const [question, setQuestion] = useState("请分析适用于 600 Wh/kg 锂金属液态电池的电解液设计思路。");
  const [chat, setChat] = useState<ChatResponse | null>(null);
  const [chatError, setChatError] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null);
  const [predictError, setPredictError] = useState("");
  const [predictLoading, setPredictLoading] = useState(false);

  async function refreshHealth() {
    const response = await fetch(`${API_BASE}/api/health`);
    setHealth(await response.json());
  }

  async function refreshLogs() {
    const response = await fetch(`${API_BASE}/api/logs/recent`);
    const payload = await response.json();
    setLogs(payload.events || []);
  }

  useEffect(() => {
    refreshHealth().catch(() => setHealth(null));
    refreshLogs().catch(() => setLogs([]));
    const timer = window.setInterval(() => {
      refreshLogs().catch(() => setLogs([]));
    }, 5000);
    return () => window.clearInterval(timer);
  }, []);

  async function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setChatLoading(true);
    setChatError("");
    setChat(null);

    try {
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, top_k: 5 })
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "问答请求失败");
      }
      setChat(payload);
      await refreshLogs();
    } catch (error) {
      setChatError(error instanceof Error ? error.message : "问答请求失败");
    } finally {
      setChatLoading(false);
    }
  }

  async function submitCsv(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("csv") as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) {
      setPredictError("请选择 CSV 文件");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    setPredictLoading(true);
    setPredictError("");
    setPrediction(null);

    try {
      const response = await fetch(`${API_BASE}/api/predict`, {
        method: "POST",
        body: formData
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "预测请求失败");
      }
      setPrediction(payload);
      await refreshLogs();
    } catch (error) {
      setPredictError(error instanceof Error ? error.message : "预测请求失败");
    } finally {
      setPredictLoading(false);
    }
  }

  return (
    <main className="shell">
      <section className="workspace">
        <header className="topbar">
          <div>
            <p className="eyebrow">Battery RAG + SOH Prediction</p>
            <h1>AI 电池智能问答系统</h1>
          </div>
          <StatusPills health={health} />
        </header>

        <section className="band">
          <div className="section-title">
            <h2>文献问答</h2>
            <span>{health ? `${health.paper_count} 篇本地 PDF` : "后端未连接"}</span>
          </div>
          <form className="qa-form" onSubmit={submitQuestion}>
            <textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={5} />
            <button type="submit" disabled={chatLoading}>
              {chatLoading ? "检索中" : "提交问题"}
            </button>
          </form>
          {chatError && <p className="error">{chatError}</p>}
          {chat && (
            <div className="answer-layout">
              <article className="answer-panel">
                <h3>回答</h3>
                <p>{chat.answer}</p>
              </article>
              <aside className="citation-panel">
                <h3>引用来源</h3>
                {chat.citations.map((citation) => (
                  <div className="citation" key={`${citation.id}-${citation.file_name}-${citation.page}`}>
                    <strong>{citation.id} {citation.file_name}</strong>
                    <span>page {citation.page ?? "unknown"}</span>
                    <p>{citation.snippet}</p>
                  </div>
                ))}
              </aside>
            </div>
          )}
        </section>

        <section className="band">
          <div className="section-title">
            <h2>寿命预测</h2>
            <span>CSV: cycle, soh</span>
          </div>
          <form className="upload-form" onSubmit={submitCsv}>
            <input type="file" name="csv" accept=".csv,text/csv" />
            <button type="submit" disabled={predictLoading}>
              {predictLoading ? "预测中" : "上传并预测"}
            </button>
          </form>
          {predictError && <p className="error">{predictError}</p>}
          {prediction && <PredictionView prediction={prediction} />}
        </section>
      </section>

      <aside className="log-panel">
        <div className="section-title">
          <h2>后端状态</h2>
          <button type="button" onClick={() => { refreshHealth(); refreshLogs(); }}>刷新</button>
        </div>
        <pre>{health ? JSON.stringify(health, null, 2) : "Backend disconnected"}</pre>
        <h3>最近日志</h3>
        <div className="logs">
          {logs.map((log) => (
            <div className="log-row" key={log.id}>
              <span>{new Date(log.timestamp).toLocaleTimeString()}</span>
              <strong>{log.type}</strong>
              <p>{log.message}</p>
            </div>
          ))}
        </div>
      </aside>
    </main>
  );
}

function StatusPills({ health }: { health: Health | null }) {
  return (
    <div className="status-pills">
      <span className={health?.status === "ok" ? "ok" : "bad"}>API</span>
      <span className={health?.embedding_configured ? "ok" : "warn"}>Embedding</span>
      <span className={health?.llm_configured ? "ok" : "warn"}>LLM</span>
      <span className={health?.mysql_configured ? "ok" : "warn"}>MySQL</span>
    </div>
  );
}

function PredictionView({ prediction }: { prediction: PredictionResponse }) {
  return (
    <div className="prediction-grid">
      <div>
        <h3>{prediction.file_name}</h3>
        <p className="muted">Method: {prediction.method}</p>
        <SohChart observed={prediction.observed_points} predicted={prediction.predicted_points} />
      </div>
      <div>
        <h3>关键循环点</h3>
        <table>
          <thead>
            <tr>
              <th>Cycle</th>
              <th>SOH</th>
            </tr>
          </thead>
          <tbody>
            {prediction.key_predictions.map((point) => (
              <tr key={point.cycle}>
                <td>{point.cycle}</td>
                <td>{point.soh}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function SohChart({ observed, predicted }: { observed: Point[]; predicted: Point[] }) {
  const view = useMemo(() => {
    const points = [...observed, ...predicted];
    const minX = Math.min(...points.map((point) => point.cycle));
    const maxX = Math.max(...points.map((point) => point.cycle));
    const minY = Math.min(70, ...points.map((point) => point.soh));
    const maxY = Math.max(100, ...points.map((point) => point.soh));
    const mapPoint = (point: Point) => {
      const x = 40 + ((point.cycle - minX) / Math.max(1, maxX - minX)) * 520;
      const y = 240 - ((point.soh - minY) / Math.max(1, maxY - minY)) * 200;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    };
    return {
      observedPath: observed.map(mapPoint).join(" "),
      predictedPath: predicted.map(mapPoint).join(" "),
      minX,
      maxX,
      minY,
      maxY
    };
  }, [observed, predicted]);

  return (
    <svg className="chart" viewBox="0 0 600 280" role="img" aria-label="SOH prediction curve">
      <line x1="40" y1="240" x2="560" y2="240" />
      <line x1="40" y1="40" x2="40" y2="240" />
      <polyline className="predicted" points={view.predictedPath} />
      <polyline className="observed" points={view.observedPath} />
      <text x="42" y="30">{view.maxY.toFixed(0)} SOH</text>
      <text x="42" y="264">{view.minY.toFixed(0)} SOH</text>
      <text x="40" y="276">{view.minX.toFixed(0)}</text>
      <text x="520" y="276">{view.maxX.toFixed(0)} cycles</text>
    </svg>
  );
}

export default App;

