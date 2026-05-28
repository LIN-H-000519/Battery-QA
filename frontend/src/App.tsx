import { FormEvent, useEffect, useMemo, useState } from "react";

type Health = {
  status: string;
  paper_count: number;
  papers_dir: string;
  vectorstore_chunk_count: number;
  embedding_dimensions: number;
  llm_configured: boolean;
  embedding_configured: boolean;
  mysql_configured: boolean;
  mysql_available: boolean;
  mysql_message: string;
};

type Citation = {
  id: string;
  chunk_id?: string;
  file_name: string;
  page: number | null;
  score?: number;
  dense_score?: number;
  sparse_score?: number;
  domain_score?: number;
  rrf_score?: number;
  routes?: string[];
  matched_terms?: string[];
  snippet: string;
};

type ChatResponse = {
  answer: string;
  citations: Citation[];
  retrieved_chunks: Citation[];
};

type SearchResponse = {
  question: string;
  expanded_terms: string[];
  search_strategy?: {
    dense_top_k: number;
    sparse_top_k: number;
    domain_top_k: number;
    fusion: string;
    context_max_chunks_per_source: number;
  };
  results: Citation[];
};

type Point = {
  cycle: number;
  soh: number;
};

type PredictionResponse = {
  file_name: string;
  method: string;
  model_note: string;
  metrics: {
    mae: number;
    rmse: number;
    r2: number | null;
    eol_cycle_at_80_soh: number | null;
    hampel_outliers: number;
    smoothing_window: number;
  };
  model_parameters: {
    s0: number;
    a: number;
    tau: number;
    b: number;
    c: number;
  };
  observed_points: Point[];
  smoothed_points: Point[];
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

type DatabaseSummary = {
  status: {
    configured: boolean;
    available: boolean;
    message: string;
  };
  counts: Record<string, number>;
  recent_events: Array<{ event_type: string; message: string; created_at: string }>;
  recent_chats: Array<{ id: number; created_at: string; question: string; citation_count: number }>;
  recent_predictions: Array<{ id: number; created_at: string; file_name: string; method: string }>;
};

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const EXAMPLE_QUESTIONS = [
  "为什么锂枝晶会导致锂金属电池循环效率差和安全风险？",
  "优化未来电池生产过程最多可以节省多少能耗？",
  "学术研究和产业市场需求之间为什么会存在明显差距？",
  "钝化表面层为什么会影响锂离子跨界面传输和电池循环寿命？",
  "What holistic approach is needed to improve energy density while maintaining lifetime and safety?",
  "高镍 NMC 与锂金属负极组合时，哪些因素会限制容量利用和循环寿命？",
  "为什么正极材料限制了锂离子电池能量密度并主导电池成本？",
  "电解液的离子传输和锂离子溶剂化为什么会影响电池性能？",
  "一个有前景的锂金属电池电解液需要同时满足哪些要求？",
  "非水电解液中稳定锂金属负极有哪些主要策略？"
];

const RETRIEVAL_SCORE_NOTES = [
  "Dense：向量语义相似度，越高表示片段语义越接近问题。",
  "BM25：关键词稀疏检索分数，越高表示问题词和扩展词命中更强。",
  "Domain：电池领域术语匹配分，例如 dendrite、SEI、electrolyte、solvation。",
  "RRF：多路召回排名融合分，表示 Dense、BM25、Domain 综合排名贡献。"
];

function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [logs, setLogs] = useState<LogEvent[]>([]);
  const [database, setDatabase] = useState<DatabaseSummary | null>(null);
  const [question, setQuestion] = useState("请分析适用于 600 Wh/kg 锂金属液态电池的电解液设计思路。");
  const [chat, setChat] = useState<ChatResponse | null>(null);
  const [search, setSearch] = useState<SearchResponse | null>(null);
  const [chatError, setChatError] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [searchLoading, setSearchLoading] = useState(false);
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null);
  const [predictError, setPredictError] = useState("");
  const [predictLoading, setPredictLoading] = useState(false);
  const [ingestLoading, setIngestLoading] = useState(false);
  const [ingestMessage, setIngestMessage] = useState("");

  async function refreshHealth() {
    const response = await fetch(`${API_BASE}/api/health`);
    setHealth(await response.json());
  }

  async function refreshLogs() {
    const response = await fetch(`${API_BASE}/api/logs/recent`);
    const payload = await response.json();
    setLogs(payload.events || []);
  }

  async function refreshDatabase() {
    const response = await fetch(`${API_BASE}/api/database/summary`);
    setDatabase(await response.json());
  }

  useEffect(() => {
    refreshHealth().catch(() => setHealth(null));
    refreshLogs().catch(() => setLogs([]));
    refreshDatabase().catch(() => setDatabase(null));
    const timer = window.setInterval(() => {
      refreshLogs().catch(() => setLogs([]));
      refreshDatabase().catch(() => setDatabase(null));
    }, 5000);
    return () => window.clearInterval(timer);
  }, []);

  async function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setChatLoading(true);
    setChatError("");
    setChat(null);
    setSearch(null);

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
      await refreshDatabase();
    } catch (error) {
      setChatError(error instanceof Error ? error.message : "问答请求失败");
    } finally {
      setChatLoading(false);
    }
  }

  async function searchEvidence() {
    setSearchLoading(true);
    setChatError("");
    setSearch(null);
    try {
      const response = await fetch(`${API_BASE}/api/documents/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, top_k: 8 })
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "检索请求失败");
      }
      setSearch(payload);
      await refreshLogs();
      await refreshDatabase();
    } catch (error) {
      setChatError(error instanceof Error ? error.message : "检索请求失败");
    } finally {
      setSearchLoading(false);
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
      await refreshDatabase();
    } catch (error) {
      setPredictError(error instanceof Error ? error.message : "预测请求失败");
    } finally {
      setPredictLoading(false);
    }
  }

  async function runIngest() {
    setIngestLoading(true);
    setIngestMessage("");
    try {
      const response = await fetch(`${API_BASE}/api/documents/ingest`, { method: "POST" });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "文献导入失败");
      }
      setIngestMessage(`导入完成：${payload.paper_count} 篇 PDF，${payload.ingested_chunks} 个 chunks`);
      await refreshHealth();
      await refreshLogs();
      await refreshDatabase();
    } catch (error) {
      setIngestMessage(error instanceof Error ? error.message : "文献导入失败");
    } finally {
      setIngestLoading(false);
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
            <span>{health ? `${health.paper_count} 篇 PDF / ${health.vectorstore_chunk_count} chunks` : "后端未连接"}</span>
          </div>
          <div className="example-row">
            {EXAMPLE_QUESTIONS.map((example) => (
              <button type="button" className="ghost-button" key={example} onClick={() => setQuestion(example)}>
                {example.length > 34 ? `${example.slice(0, 34)}...` : example}
              </button>
            ))}
          </div>
          <form className="qa-form" onSubmit={submitQuestion}>
            <textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={5} />
            <div className="action-row">
              <button type="submit" disabled={chatLoading || searchLoading}>
              {chatLoading ? "检索中" : "提交问题"}
              </button>
              <button type="button" className="ghost-button" onClick={searchEvidence} disabled={chatLoading || searchLoading}>
                {searchLoading ? "检索证据中" : "只看检索证据"}
              </button>
            </div>
          </form>
          {chatError && <p className="error">{chatError}</p>}
          {search && (
            <div className="answer-layout">
              <article className="answer-panel">
                <h3>中文检索扩展词</h3>
                <p>{search.expanded_terms.length ? search.expanded_terms.join(", ") : "未触发额外术语扩展"}</p>
                {search.search_strategy && (
                  <div className="route-summary">
                    <span>Dense top {search.search_strategy.dense_top_k}</span>
                    <span>BM25 top {search.search_strategy.sparse_top_k}</span>
                    <span>Domain top {search.search_strategy.domain_top_k}</span>
                    <span>{search.search_strategy.fusion}</span>
                  </div>
                )}
                <RetrievalScoreGuide />
              </article>
              <aside className="citation-panel">
                <h3>Top-K 检索证据</h3>
                <RetrievalScoreGuide compact />
                {search.results.map((citation) => (
                  <CitationCard citation={citation} key={`search-${citation.id}-${citation.chunk_id}`} />
                ))}
              </aside>
            </div>
          )}
          {chat && (
            <div className="answer-layout">
              <article className="answer-panel">
                <h3>回答</h3>
                <MarkdownBlock text={chat.answer} />
              </article>
              <aside className="citation-panel">
                <h3>引用来源</h3>
                <RetrievalScoreGuide compact />
                {chat.citations.map((citation) => (
                  <CitationCard citation={citation} key={`${citation.id}-${citation.file_name}-${citation.page}`} />
                ))}
              </aside>
            </div>
          )}
        </section>

        <section className="band">
          <div className="section-title">
            <h2>寿命预测</h2>
            <span>CSV: cycle, soh / 示例见 data/examples/task1_soh.csv</span>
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
          <button type="button" onClick={() => { refreshHealth(); refreshLogs(); refreshDatabase(); }}>刷新</button>
        </div>
        {health && <StatusCards health={health} />}
        <DatabasePanel database={database} />
        <button className="wide-action" type="button" onClick={runIngest} disabled={ingestLoading}>
          {ingestLoading ? "导入中" : "重新导入文献"}
        </button>
        {ingestMessage && <p className="side-note">{ingestMessage}</p>}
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

function RetrievalScoreGuide({ compact = false }: { compact?: boolean }) {
  return (
    <div className={compact ? "score-guide compact" : "score-guide"}>
      <strong>检索指标说明</strong>
      {RETRIEVAL_SCORE_NOTES.map((note) => (
        <p key={note}>{note}</p>
      ))}
    </div>
  );
}

function CitationCard({ citation }: { citation: Citation }) {
  return (
    <div className="citation">
      <strong>{citation.id} {citation.file_name}</strong>
      <span>page {citation.page ?? "unknown"}{typeof citation.score === "number" ? ` / score ${citation.score.toFixed(4)}` : ""}</span>
      {citation.routes && citation.routes.length > 0 && (
        <div className="route-row">
          {citation.routes.map((route) => (
            <span key={route}>{route}</span>
          ))}
        </div>
      )}
      <div className="score-grid">
        {typeof citation.dense_score === "number" && <span>Dense {citation.dense_score.toFixed(4)}</span>}
        {typeof citation.sparse_score === "number" && <span>BM25 {citation.sparse_score.toFixed(4)}</span>}
        {typeof citation.domain_score === "number" && <span>Domain {citation.domain_score.toFixed(2)}</span>}
        {typeof citation.rrf_score === "number" && <span>RRF {citation.rrf_score.toFixed(4)}</span>}
      </div>
      {citation.matched_terms && citation.matched_terms.length > 0 && (
        <p className="matched-terms">Matched: {citation.matched_terms.join(", ")}</p>
      )}
      {citation.chunk_id && <code>{citation.chunk_id}</code>}
      <p>{citation.snippet}</p>
    </div>
  );
}

function MarkdownBlock({ text }: { text: string }) {
  return (
    <div className="markdown-answer">
      {text.split(/\n{2,}/).map((block, index) => {
        const trimmed = block.trim();
        if (!trimmed) {
          return null;
        }
        if (/^[-*]\s+/m.test(trimmed)) {
          return (
            <ul key={index}>
              {trimmed.split(/\n/).map((line) => line.replace(/^[-*]\s+/, "").trim()).filter(Boolean).map((item) => (
                <li key={item}><InlineMarkdown text={item} /></li>
              ))}
            </ul>
          );
        }
        if (/^\d+\.\s+/m.test(trimmed)) {
          return (
            <ol key={index}>
              {trimmed.split(/\n/).map((line) => line.replace(/^\d+\.\s+/, "").trim()).filter(Boolean).map((item) => (
                <li key={item}><InlineMarkdown text={item} /></li>
              ))}
            </ol>
          );
        }
        return <p key={index}><InlineMarkdown text={trimmed} /></p>;
      })}
    </div>
  );
}

function InlineMarkdown({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((part, index) => {
        if (part.startsWith("**") && part.endsWith("**")) {
          return <strong key={index}>{part.slice(2, -2)}</strong>;
        }
        return <span key={index}>{part}</span>;
      })}
    </>
  );
}

function DatabasePanel({ database }: { database: DatabaseSummary | null }) {
  if (!database) {
    return <p className="side-note">Database status loading...</p>;
  }
  return (
    <section className="db-panel">
      <div className="section-title compact">
        <h3>数据库实时记录</h3>
        <span>{database.status.available ? "connected" : "offline"}</span>
      </div>
      <div className="db-counts">
        {Object.entries(database.counts).map(([table, count]) => (
          <div key={table}>
            <span>{table}</span>
            <strong>{count}</strong>
          </div>
        ))}
        {!Object.keys(database.counts).length && <p>{database.status.message}</p>}
      </div>
      {database.recent_chats.length > 0 && (
        <>
          <h3>最近问答记录</h3>
          {database.recent_chats.slice(0, 3).map((chat) => (
            <div className="db-row" key={chat.id}>
              <strong>#{chat.id} / {chat.citation_count} citations</strong>
              <p>{chat.question}</p>
            </div>
          ))}
        </>
      )}
      {database.recent_predictions.length > 0 && (
        <>
          <h3>最近预测记录</h3>
          {database.recent_predictions.slice(0, 3).map((prediction) => (
            <div className="db-row" key={prediction.id}>
              <strong>{prediction.file_name}</strong>
              <p>{prediction.method}</p>
            </div>
          ))}
        </>
      )}
    </section>
  );
}

function StatusPills({ health }: { health: Health | null }) {
  return (
    <div className="status-pills">
      <span className={health?.status === "ok" ? "ok" : "bad"}>API</span>
      <span className={health?.embedding_configured ? "ok" : "warn"}>Embedding</span>
      <span className={health?.llm_configured ? "ok" : "warn"}>LLM</span>
      <span className={health?.mysql_available ? "ok" : "warn"}>MySQL</span>
    </div>
  );
}

function StatusCards({ health }: { health: Health }) {
  return (
    <div className="status-grid">
      <div>
        <span>PDF</span>
        <strong>{health.paper_count}</strong>
      </div>
      <div>
        <span>Chunks</span>
        <strong>{health.vectorstore_chunk_count}</strong>
      </div>
      <div>
        <span>Embedding</span>
        <strong>{health.embedding_dimensions || "N/A"}</strong>
      </div>
      <div>
        <span>MySQL</span>
        <strong>{health.mysql_available ? "ready" : health.mysql_configured ? "error" : "off"}</strong>
      </div>
    </div>
  );
}

function PredictionView({ prediction }: { prediction: PredictionResponse }) {
  return (
    <div className="prediction-grid">
      <div>
        <h3>{prediction.file_name}</h3>
        <p className="muted">Method: {prediction.method}</p>
        <p className="muted">{prediction.model_note}</p>
        <div className="metric-row">
          <span>MAE {prediction.metrics.mae}</span>
          <span>RMSE {prediction.metrics.rmse}</span>
          <span>R² {prediction.metrics.r2 ?? "N/A"}</span>
          <span>EOL@80% {prediction.metrics.eol_cycle_at_80_soh ?? "not reached"}</span>
          <span>outliers {prediction.metrics.hampel_outliers}</span>
        </div>
        <SohChart
          observed={prediction.observed_points}
          smoothed={prediction.smoothed_points}
          predicted={prediction.predicted_points}
        />
      </div>
      <div>
        <h3>关键循环点</h3>
        <p className="muted">
          S0 {prediction.model_parameters.s0} / A {prediction.model_parameters.a} / tau {prediction.model_parameters.tau}
        </p>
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

function SohChart({ observed, smoothed, predicted }: { observed: Point[]; smoothed: Point[]; predicted: Point[] }) {
  const view = useMemo(() => {
    const points = [...observed, ...smoothed, ...predicted];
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
      smoothedPath: smoothed.map(mapPoint).join(" "),
      predictedPath: predicted.map(mapPoint).join(" "),
      minX,
      maxX,
      minY,
      maxY
    };
  }, [observed, smoothed, predicted]);

  return (
    <svg className="chart" viewBox="0 0 600 280" role="img" aria-label="SOH prediction curve">
      <line x1="40" y1="240" x2="560" y2="240" />
      <line x1="40" y1="40" x2="40" y2="240" />
      <polyline className="predicted" points={view.predictedPath} />
      <polyline className="smoothed" points={view.smoothedPath} />
      <polyline className="observed" points={view.observedPath} />
      <text x="42" y="30">{view.maxY.toFixed(0)} SOH</text>
      <text x="42" y="264">{view.minY.toFixed(0)} SOH</text>
      <text x="40" y="276">{view.minX.toFixed(0)}</text>
      <text x="520" y="276">{view.maxX.toFixed(0)} cycles</text>
    </svg>
  );
}

export default App;
