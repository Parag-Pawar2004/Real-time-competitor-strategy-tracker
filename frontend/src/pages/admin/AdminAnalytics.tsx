import { useEffect, useState } from "react";
import { Card } from "../../components/ui/card";
import { api, type AnalyticsSummary, type ModuleResult } from "../../lib/api";

const MODULES: { key: string; title: string; what: string }[] = [
  { key: "forecasting", title: "Forecast benchmark", what: "Naive, seasonal, ETS, SARIMAX, LightGBM and random forest on a rolling-origin backtest." },
  { key: "explainability", title: "Explainability (SHAP)", what: "Which signals drive each forecast." },
  { key: "elasticity", title: "Price elasticity & simulation", what: "Demand proxied by new ratings per day; revenue impact of candidate prices." },
  { key: "events", title: "Price-drop events", what: "Drops of 5%+ against the prior 7-day high, and a classifier for the next 7 days." },
  { key: "nlp", title: "Review sentiment & aspects", what: "VADER sentiment, aspect lexicon and NMF topics." },
  { key: "sql", title: "SQL analytics layer", what: "Star-schema warehouse and 18 documented business queries." },
];

type Finding = { finding: string; recommendation: string };
type Check = { check: string; status: "pass" | "warn" | "fail"; detail: string };

function ModuleCard({ title, what, result }: { title: string; what: string; result?: ModuleResult }) {
  const ready = result?.status === "ready";
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-semibold">{title}</h3>
        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${ready ? "bg-green-100 text-green-800" : "bg-amber-100 text-amber-800"}`}>
          {ready ? "● Live" : result?.status === "error" ? "✕ Error" : "◐ Collecting"}
        </span>
      </div>
      <p className="mt-1 text-sm text-gray-500">{what}</p>
      {ready ? (
        <p className="mt-3 text-sm">{(result?.interpretation as string) ?? "Results available in the data-science report."}</p>
      ) : (
        <>
          <div className="mt-3 h-1.5 overflow-hidden rounded bg-gray-100">
            <div className="h-full rounded bg-blue-600" style={{ width: `${result?.progress?.pct ?? 0}%` }} />
          </div>
          <p className="mt-2 text-sm text-gray-500">{result?.message}</p>
        </>
      )}
    </Card>
  );
}

export const AdminAnalytics = () => {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.analyticsSummary().then(setSummary).catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <Card className="p-6 text-sm text-gray-600">Analytics not available: {error}</Card>;
  if (!summary) return <p className="p-6 text-sm text-gray-500">Loading analytics…</p>;

  const quality = summary.modules.quality as ModuleResult & { score?: number; checks?: Check[] };
  const findings = ((summary.modules.insights?.findings as Finding[]) ?? []);
  const tiles: [string | number, string][] = [
    [summary.data.days, "days of real data"],
    [summary.data.listings, "listings"],
    [summary.data.readings, "price readings"],
    [summary.data.reviews, "review snippets"],
    [quality?.score != null ? `${quality.score}/100` : "–", "data-quality score"],
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Analytics</h1>
        <p className="text-sm text-gray-500">
          Computed from real scraped prices only · last run {new Date(summary.generated_at).toLocaleString("en-IN")} · commit {summary.git_commit}
        </p>
      </div>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        {tiles.map(([value, label]) => (
          <Card key={label} className="p-4">
            <div className="text-2xl font-semibold tabular-nums">{value}</div>
            <div className="text-xs text-gray-500">{label}</div>
          </Card>
        ))}
      </div>
      <Card className="p-5">
        <h2 className="mb-2 font-semibold">Key findings</h2>
        {findings.map((f) => (
          <div key={f.finding} className="border-b py-2 last:border-0">
            <p className="font-medium">{f.finding}</p>
            <p className="text-sm text-gray-500">{f.recommendation}</p>
          </div>
        ))}
      </Card>
      <Card className="p-5">
        <h2 className="mb-2 font-semibold">Data quality</h2>
        <table className="w-full text-sm">
          <tbody>
            {(quality?.checks ?? []).map((c) => (
              <tr key={c.check} className="border-b last:border-0">
                <td className="py-2 pr-4">{c.check}</td>
                <td className={`py-2 pr-4 font-semibold ${c.status === "pass" ? "text-green-700" : c.status === "warn" ? "text-amber-700" : "text-red-700"}`}>
                  {c.status === "pass" ? "✓ Pass" : c.status === "warn" ? "! Warn" : "✕ Fail"}
                </td>
                <td className="py-2 text-gray-500">{c.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {MODULES.map((m) => (
          <ModuleCard key={m.key} title={m.title} what={m.what} result={summary.modules[m.key]} />
        ))}
      </div>
    </div>
  );
};
