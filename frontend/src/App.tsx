import { useEffect, useMemo, useState } from "react";

type Source = {
  id: string;
  name: string;
  type: string;
  status: string;
  note?: string;
};

type HistoryItem = {
  topic: string;
  created_at: string;
  zip_filename?: string;
  primary_language?: string;
  status?: string;
};

type DashboardData = {
  generated_at?: string;
  pipeline_status: string;
  schedule: { enabled: boolean; target: string };
  latest_pack: null | {
    topic: string;
    created_at: string;
    zip_filename: string;
    zip_url?: string;
    feed_preview?: string;
    story_preview?: string;
    language: string;
  };
  research_leads: number;
  history: HistoryItem[];
};

type Page = "overview" | "research" | "content" | "history" | "automation";

const pages: { id: Page; label: string; short: string }[] = [
  { id: "overview", label: "Overview", short: "01" },
  { id: "research", label: "Research", short: "02" },
  { id: "content", label: "Content preview", short: "03" },
  { id: "history", label: "History & downloads", short: "04" },
  { id: "automation", label: "Automation", short: "05" },
];

const emptyData: DashboardData = {
  pipeline_status: "manual_only",
  schedule: { enabled: false, target: "07:00 Asia/Kolkata" },
  latest_pack: null,
  research_leads: 0,
  history: [],
};

function formatDate(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function StatusPill({ children, muted = false }: { children: string; muted?: boolean }) {
  return <span className={`status-pill ${muted ? "muted" : ""}`}>{children}</span>;
}

function App() {
  const [page, setPage] = useState<Page>("overview");
  const [data, setData] = useState<DashboardData>(emptyData);
  const [sources, setSources] = useState<Source[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      fetch("./data/dashboard.json").then((response) => {
        if (!response.ok) throw new Error("Dashboard data is unavailable");
        return response.json() as Promise<DashboardData>;
      }),
      fetch("./data/sources.json").then((response) => {
        if (!response.ok) throw new Error("Source registry snapshot is unavailable");
        return response.json() as Promise<{ sources: Source[] }>;
      }),
    ])
      .then(([dashboard, sourceData]) => {
        if (!active) return;
        setData({ ...emptyData, ...dashboard });
        setSources(sourceData.sources ?? []);
        setLoadError("");
      })
      .catch((error: unknown) => {
        if (!active) return;
        setLoadError(error instanceof Error ? error.message : "Could not load dashboard data");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const readySources = useMemo(
    () => sources.filter((source) => source.status === "feed_ready").length,
    [sources],
  );

  const latest = data.latest_pack;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-lockup">
          <div className="brand-mark">V</div>
          <div>
            <div className="brand-name">VFX FOREX</div>
            <div className="brand-subtitle">PREMIUM CONTENT MANAGER</div>
          </div>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Dashboard sections">
          {pages.map((item) => (
            <button
              className={page === item.id ? "nav-item active" : "nav-item"}
              key={item.id}
              onClick={() => setPage(item.id)}
              type="button"
            >
              <span className="nav-number">{item.short}</span>
              <span>{item.label}</span>
              {page === item.id && <span className="nav-indicator" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="avatar">DW</div>
          <div>
            <div className="profile-name">DR.WOLF</div>
            <div className="profile-role">AI editorial identity</div>
          </div>
          <span className="profile-dot" />
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">VFX FOREX <span>/</span> {pages.find((item) => item.id === page)?.label}</div>
          <div className="topbar-right">
            <span className="timezone">IST · UTC+5:30</span>
            <StatusPill muted>Publishing disabled</StatusPill>
          </div>
        </header>

        <div className="page-content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">RESEARCH-LED CONTENT STUDIO</div>
              <h1>{pages.find((item) => item.id === page)?.label}</h1>
              <p className="page-description">
                Verified market context, premium editorial design and controlled publishing.
              </p>
            </div>
            <div className="heading-meta">
              <span className="live-dot" />
              <span>MANUAL REVIEW MODE</span>
            </div>
          </div>

          {loadError && <div className="notice">{loadError}. Showing the safe empty state.</div>}
          {loading && <div className="loading-line">Loading dashboard data…</div>}

          {page === "overview" && (
            <>
              <section className="hero-panel">
                <div className="hero-copy">
                  <div className="hero-kicker">DAILY EDITORIAL SYSTEM</div>
                  <h2>Market clarity.<br /><em>Premium storytelling.</em></h2>
                  <p>
                    One researched feed post and one connected story, built from verified facts
                    and reviewed before publishing.
                  </p>
                  <div className="hero-tags">
                    <span>01 · FEED POST</span><span>02 · STORY</span><span>03 · RESEARCH NOTES</span>
                  </div>
                </div>
                <div className="hero-visual" aria-hidden="true">
                  <div className="orbit orbit-one" />
                  <div className="orbit orbit-two" />
                  <div className="hero-monogram">VFX</div>
                  <div className="hero-visual-caption">FOREX INTELLIGENCE</div>
                </div>
              </section>

              <section className="metric-grid">
                <article className="metric-card">
                  <div className="metric-label">LATEST DAILY PACK</div>
                  <div className="metric-value">{latest ? "Ready" : "—"}</div>
                  <div className="metric-note">{latest ? formatDate(latest.created_at) : "No pack generated yet"}</div>
                </article>
                <article className="metric-card">
                  <div className="metric-label">RESEARCH LEADS</div>
                  <div className="metric-value">{data.research_leads}</div>
                  <div className="metric-note">Unverified leads are not publishable</div>
                </article>
                <article className="metric-card">
                  <div className="metric-label">FEED ADAPTERS</div>
                  <div className="metric-value">{readySources}<span className="metric-total">/{sources.length}</span></div>
                  <div className="metric-note">Official feeds ready; API credentials still required</div>
                </article>
                <article className="metric-card">
                  <div className="metric-label">AUTOMATION</div>
                  <div className="metric-value">Off</div>
                  <div className="metric-note">Target: {data.schedule.target}</div>
                </article>
              </section>

              <section className="content-grid">
                <article className="panel latest-panel">
                  <div className="panel-heading">
                    <div><div className="eyebrow">CONTENT OUTPUT</div><h3>Latest daily pack</h3></div>
                    <StatusPill muted>{latest ? "Generated" : "Awaiting first run"}</StatusPill>
                  </div>
                  {latest ? (
                    <div className="latest-content">
                      <div className="latest-topic">{latest.topic}</div>
                      <div className="latest-meta">{formatDate(latest.created_at)} · {latest.language}</div>
                      {latest.zip_url && <a className="text-link" href={latest.zip_url}>Download daily ZIP ↗</a>}
                    </div>
                  ) : (
                    <div className="empty-state">
                      <div className="empty-icon">＋</div>
                      <strong>No daily content yet</strong>
                      <p>Add the Gemini API key once; scheduled generation then creates the daily content pack automatically.</p>
                      <button className="quiet-button" onClick={() => setPage("automation")} type="button">
                        View generation requirements
                      </button>
                    </div>
                  )}
                </article>
                <article className="panel system-panel">
                  <div className="panel-heading"><div><div className="eyebrow">SYSTEM HEALTH</div><h3>Production gates</h3></div></div>
                  <div className="gate-row"><span>Research verification</span><StatusPill>Implemented</StatusPill></div>
                  <div className="gate-row"><span>Copy and language variants</span><StatusPill>Implemented</StatusPill></div>
                  <div className="gate-row"><span>Gemini automatic visual generation</span><StatusPill muted>API key setup required</StatusPill></div>
                  <div className="gate-row"><span>ZIP and QA</span><StatusPill>Implemented</StatusPill></div>
                  <div className="gate-row"><span>Auto publishing</span><StatusPill muted>Disabled</StatusPill></div>
                </article>
              </section>
            </>
          )}

          {page === "research" && (
            <section className="panel">
              <div className="panel-heading"><div><div className="eyebrow">SOURCE REGISTRY</div><h3>Research connectors</h3></div><StatusPill>Discovery only</StatusPill></div>
              <p className="section-intro">Feeds and APIs provide research leads. A lead is not a verified claim until its source, timestamp and supporting evidence are checked.</p>
              <div className="source-list">
                {sources.map((source) => (
                  <div className="source-row" key={source.id}>
                    <div className="source-icon">{source.name.slice(0, 1)}</div>
                    <div className="source-main"><strong>{source.name}</strong><small>{source.type}</small></div>
                    <div className="source-note">{source.note}</div>
                    <StatusPill muted={source.status !== "feed_ready"}>{source.status.replaceAll("_", " ")}</StatusPill>
                  </div>
                ))}
                {!sources.length && <div className="empty-state"><strong>No source snapshot</strong><p>Source registry data will appear here when the dashboard data is refreshed.</p></div>}
              </div>
            </section>
          )}

          {page === "content" && (
            <section className="preview-grid">
              <article className="panel preview-panel">
                <div className="panel-heading"><div><div className="eyebrow">INSTAGRAM FEED</div><h3>4:5 · 1080 × 1350</h3></div></div>
                {latest?.feed_preview ? <img src={latest.feed_preview} alt="Latest feed post preview" /> : <div className="preview-placeholder"><span>VFX FOREX</span><strong>FEED POST</strong><small>1080 × 1350</small></div>}
              </article>
              <article className="panel preview-panel">
                <div className="panel-heading"><div><div className="eyebrow">INSTAGRAM STORY</div><h3>9:16 · 1080 × 1920</h3></div></div>
                {latest?.story_preview ? <img src={latest.story_preview} alt="Latest story preview" /> : <div className="preview-placeholder story-placeholder"><span>VFX FOREX</span><strong>STORY</strong><small>1080 × 1920</small></div>}
              </article>
              <div className="preview-footnote">Previews appear after a daily pack is generated and the dashboard snapshot is updated.</div>
            </section>
          )}

          {page === "history" && (
            <section className="panel">
              <div className="panel-heading"><div><div className="eyebrow">ARCHIVE</div><h3>Generated content history</h3></div><StatusPill muted>{`${data.history.length} packs`}</StatusPill></div>
              {data.history.length ? (
                <div className="history-list">
                  {data.history.map((item, index) => (
                    <div className="history-row" key={item.zip_filename ?? `${item.topic}-${index}`}>
                      <div><strong>{item.topic}</strong><small>{formatDate(item.created_at)} · {item.primary_language ?? "—"}</small></div>
                      <div className="history-actions">
                        <StatusPill muted>{item.status ?? "generated"}</StatusPill>
                        {item.zip_filename && <span className="file-name">{item.zip_filename}</span>}
                      </div>
                    </div>
                  ))}
                </div>
              ) : <div className="empty-state"><div className="empty-icon">↗</div><strong>Archive is empty</strong><p>Validated daily ZIP files and their history will be listed here.</p></div>}
            </section>
          )}

          {page === "automation" && (
            <section className="automation-grid">
              <article className="panel">
                <div className="eyebrow">SCHEDULE STATUS</div>
                <h3 className="large-status">{data.schedule.enabled ? "Scheduled" : "Manual only"}</h3>
                <p className="section-intro">Target delivery: {data.schedule.target}. The recurring job remains disabled until credentials, approved DR.WOLF assets, multilingual fonts and end-to-end QA are complete.</p>
                <div className="gate-row"><span>Daily schedule</span><StatusPill muted>{data.schedule.enabled ? "Enabled" : "Disabled"}</StatusPill></div>
                <div className="gate-row"><span>Instagram publishing</span><StatusPill muted>Disabled</StatusPill></div>
              </article>
              <article className="panel">
                <div className="eyebrow">REQUIRED BEFORE AUTOMATION</div>
                <h3>Production checklist</h3>
                <ul className="check-list">
                  <li>Approved DR.WOLF reference stored in <code>brand/</code></li>
                  <li>Licensed Tamil, English and Hindi fonts installed</li>
                  <li>Required research API credentials configured as GitHub Secrets (where applicable)</li>
                  <li>Live source checks and first daily pack reviewed</li>
                  <li>ZIP archive and history persistence verified</li>
                </ul>
              </article>
            </section>
          )}

          <footer className="footer">
            <span>VFX FOREX · RESEARCH FIRST</span>
            <span>Educational content only · Not financial advice</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;
