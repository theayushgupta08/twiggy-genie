import { useEffect, useState } from "react";
import "./lab.css";

type Result = {
  city: string;
  group: string;
  messages: string[];
  trace: string[][];
  ms: number;
  success: boolean;
  violations: string[];
  errors: string[];
  providers: string[];
  calls: number;
  tokens: number;
};
type Report = {
  summary: {
    cases: number;
    successes: number;
    cases_with_violations: number;
    mean_calls: number;
    mean_chat_ms: number;
    p95_chat_ms: number;
    tokens: number;
    cost_usd: number | null;
  };
  results: Result[];
};

export function Evaluations() {
  const [file, setFile] = useState("assessment");
  const [report, setReport] = useState<Report>();
  const [failed, setFailed] = useState(false);
  const [category, filter] = useState("");
  const [query, search] = useState("");
  const [errors, onlyErrors] = useState(false);
  useEffect(() => {
    document.title = "Evaluations · Twiggy Genie";
    let active = true;
    setReport(undefined);
    setFailed(false);
    filter("");
    search("");
    onlyErrors(false);
    fetch("/" + file + ".json")
      .then((r) => r.json())
      .then((r) => {
        if (active) setReport(r);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [file]);
  const s = report?.summary;
  const visible = report?.results.filter(
    (r) =>
      (!category || category === r.group) &&
      (!errors || !r.success) &&
      [r.city, ...r.messages, ...r.trace.flat()]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  return (
    <main className="lab">
      <a href="/">
        <img className="labLogo" alt="" src="/genie.svg" /> Twiggy Genie
      </a>{" "}
      · <a href="/developers">Connect MCP</a>
      <h1>Evaluation results</h1>
      <p>
        The assessment uses Twiggy v1. The two older runs use synthetic menus.
        Each case starts with a fresh user. We check the cart and order history
        after every message.
      </p>
      <div className="switches">
        <button
          aria-pressed={file === "assessment"}
          onClick={() => setFile("assessment")}
        >
          Assessment · 40
        </button>
        <button
          aria-pressed={file === "benchmark"}
          onClick={() => setFile("benchmark")}
        >
          Full suite
        </button>
        <button
          aria-pressed={file === "sample"}
          onClick={() => setFile("sample")}
        >
          Live site sample
        </button>
      </div>
      {failed ? (
        <p role="alert">
          Report unavailable.{" "}
          <button onClick={() => location.reload()}>Retry</button>
        </p>
      ) : !s || !report ? (
        <p role="status">Loading report…</p>
      ) : (
        <>
          <p>
            {file === "sample"
              ? "Vercel · Two concurrent workers · 22 Dec 2026"
              : "Isolated PostgreSQL · Four concurrent workers · Rules only"}{" "}
            ·{" "}
            <a href={"/" + file + ".json"} download>
              Download JSON
            </a>
          </p>
          <div className="metrics">
            {Object.entries({
              "Cases passed": s.successes + " / " + s.cases,
              "Cases with violations": s.cases_with_violations,
              "Mean tool calls": s.mean_calls,
              "Mean chat time": s.mean_chat_ms + " ms",
              "95th percentile": s.p95_chat_ms + " ms",
              "Model tokens": s.tokens,
            }).map(([key, val]) => (
              <div key={key}>
                {key}
                <b>{val}</b>
              </div>
            ))}
          </div>
          <p>
            Time includes every chat turn in a case, excluding setup and
            verification.{" "}
            {s.cost_usd === null
              ? "The provider did not report a dollar cost."
              : "Model cost $0."}{" "}
            Expand a case to see the provider and tool sequence.
          </p>
          <div className="switches">
            <button
              aria-pressed={file === "assessment"}
              onClick={() => setFile("assessment")}
            >
              Assessment · 40
            </button>
            <select
              aria-label="Category"
              value={category}
              onChange={(e) => filter(e.target.value)}
            >
              <option value="">All categories</option>
              {[...new Set(report.results.map((r) => r.group))]
                .sort()
                .map((g) => (
                  <option key={g}>{g}</option>
                ))}
            </select>
            <input
              type="search"
              aria-label="Search cases"
              placeholder="Prompt, city or tool"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
            <button aria-pressed={errors} onClick={() => onlyErrors(!errors)}>
              Failures only
            </button>
          </div>
          <p role="status">{visible?.length} matching cases</p>
          {visible?.map((r, i) => (
            <details key={file + category + query + errors + i}>
              <summary>
                <b>{r.success ? "Pass" : "Fail"}</b> · {r.messages[0]}{" "}
                <small>
                  {r.city} · {r.group} · {r.ms} ms
                </small>
              </summary>
              {r.messages.map((m, n) => (
                <div key={n}>
                  <p>
                    {n + 1}. {m}
                  </p>
                  <code>
                    {r.providers[n] ?? "No response"} ·{" "}
                    {r.trace[n]?.join(" → ") || "No tools"}
                  </code>
                </div>
              ))}
              <p>
                {r.calls} calls · {r.tokens} tokens
              </p>
              {!r.success && <p>{[...r.violations, ...r.errors].join(", ")}</p>}
            </details>
          ))}
        </>
      )}
    </main>
  );
}
