import { ArrowRight, BookOpen, UserRound } from "lucide-react";
import { Link } from "react-router-dom";
import { Card, Empty, ErrorNote, PageHeader, Pill } from "../components/ui";
import { timeAgo, useApi, type Call } from "../lib/api";

type OverviewData = {
  kpis: {
    calls_today: number;
    calls_7d: number;
    avg_latency_ms: number | null;
    leads_7d: number;
    open_handoffs: number;
    open_gaps: number;
    available_flats: number;
    resolution_rate: number | null;
  };
  recent_calls: Call[];
  queue: { id: number; reason: string; caller_name: string | null; created_at: string }[];
  gaps: { id: number; question: string; created_at: string }[];
};

function Kpi({ label, value, note }: { label: string; value: string | number; note?: string }) {
  return (
    <Card className="px-5 py-4">
      <div className="eyebrow">{label}</div>
      <div className="mt-2 font-serif text-[30px] leading-none font-medium">{value}</div>
      {note && <div className="mt-2 text-[12px] text-muted">{note}</div>}
    </Card>
  );
}

export default function Overview() {
  const { data, error } = useApi<OverviewData>("/api/overview", 10000);
  const k = data?.kpis;
  const greeting = new Date().getHours() < 12 ? "Good morning" : new Date().getHours() < 17 ? "Good afternoon" : "Good evening";

  return (
    <>
      <PageHeader eyebrow="Overview" title={`${greeting}, Aarav`} subtitle="What Maya handled, and what needs a human." />
      <ErrorNote message={error} />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Calls today" value={k?.calls_today ?? "—"} note={`${k?.calls_7d ?? 0} in the last 7 days`} />
        <Kpi label="Resolved by Maya" value={k?.resolution_rate != null ? `${k.resolution_rate}%` : "—"} note="answered or became a lead" />
        <Kpi label="New leads" value={k?.leads_7d ?? "—"} note="last 7 days" />
        <Kpi
          label="Response time"
          value={k?.avg_latency_ms ? `${(k.avg_latency_ms / 1000).toFixed(1)} s` : "—"}
          note="caller stops → Maya speaks"
        />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-[1fr_380px]">
        <Card>
          <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
            <span className="font-serif text-[18px] font-medium">Recent calls</span>
            <Link to="/calls" className="flex items-center gap-1 text-[12.5px] text-olive hover:underline">
              Call log <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {!data?.recent_calls.length ? (
            <Empty>No calls yet. Try one from Live call.</Empty>
          ) : (
            <div className="divide-y divide-line">
              {data.recent_calls.map((c) => (
                <div key={c.id} className="flex items-start gap-4 px-5 py-3.5">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-[13.5px] font-medium">{c.caller_name || "Unknown caller"}</span>
                      <Pill value={c.outcome} />
                    </div>
                    <p className="mt-0.5 truncate text-[12.5px] text-muted">{c.summary || "No summary"}</p>
                  </div>
                  <span className="shrink-0 text-[12px] text-muted">{timeAgo(c.started_at)}</span>
                </div>
              ))}
            </div>
          )}
        </Card>

        <div className="space-y-6">
          <Card>
            <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
              <span className="flex items-center gap-2 font-serif text-[18px] font-medium">
                <UserRound className="h-4 w-4 text-muted" /> Human queue
              </span>
              <span className="rounded-full bg-red-600 px-2 text-[11px] leading-5 font-semibold text-white">{k?.open_handoffs ?? 0}</span>
            </div>
            {!data?.queue.length ? (
              <Empty>Nobody waiting.</Empty>
            ) : (
              <div className="divide-y divide-line">
                {data.queue.map((h) => (
                  <Link to="/queue" key={h.id} className="block px-5 py-3 hover:bg-cream/60">
                    <div className="text-[13.5px] font-medium">{h.caller_name || "Unknown caller"}</div>
                    <div className="text-[12.5px] text-muted">{h.reason}</div>
                  </Link>
                ))}
              </div>
            )}
          </Card>
          <Card>
            <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
              <span className="flex items-center gap-2 font-serif text-[18px] font-medium">
                <BookOpen className="h-4 w-4 text-muted" /> Knowledge gaps
              </span>
              <span className="text-[12px] text-muted">{k?.open_gaps ?? 0} open</span>
            </div>
            {!data?.gaps.length ? (
              <Empty>Maya knew every answer.</Empty>
            ) : (
              <div className="divide-y divide-line">
                {data.gaps.map((g) => (
                  <Link to="/gaps" key={g.id} className="block px-5 py-3 text-[13px] hover:bg-cream/60">
                    “{g.question}”
                  </Link>
                ))}
              </div>
            )}
          </Card>
          <p className="px-1 text-[12px] text-muted">{k?.available_flats ?? 0} flats available across Gurgaon and Delhi.</p>
        </div>
      </div>
    </>
  );
}
