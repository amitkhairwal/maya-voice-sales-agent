import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, ErrorNote, PageHeader } from "../components/ui";
import { useApi } from "../lib/api";

type ReportData = {
  per_day: { day: string; calls: number; leads: number; latency_ms: number | null }[];
  outcomes: { outcome: string; n: number }[];
  localities: { place: string; n: number }[];
  bhk: { bhk: string; n: number }[];
  search: { searches: number; avg_ms: number | null; zero_results: number };
};

const OLIVE = "#877826";
const INK = "#2a2a28";
const axis = { fontSize: 11, fill: "#77746b" };

function ChartCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Card className="p-5">
      <div className="mb-4 font-serif text-[17px] font-medium">{title}</div>
      <div className="h-[220px]">{children}</div>
    </Card>
  );
}

export default function Reports() {
  const { data, error } = useApi<ReportData>("/api/reports");
  const total = data?.outcomes.reduce((a, o) => a + o.n, 0) || 0;

  return (
    <>
      <PageHeader eyebrow="The record" title="Reports" subtitle="Call volume, outcomes and what buyers are asking for. Last 14 days." />
      <ErrorNote message={error} />
      <div className="mb-6 grid grid-cols-3 gap-4">
        <Card className="px-5 py-4">
          <div className="eyebrow">Inventory searches</div>
          <div className="mt-2 font-serif text-[28px]">{data?.search.searches ?? "—"}</div>
        </Card>
        <Card className="px-5 py-4">
          <div className="eyebrow">Avg search time</div>
          <div className="mt-2 font-serif text-[28px]">{data?.search.avg_ms != null ? `${data.search.avg_ms} ms` : "—"}</div>
        </Card>
        <Card className="px-5 py-4">
          <div className="eyebrow">Searches with no match</div>
          <div className="mt-2 font-serif text-[28px]">{data?.search.zero_results ?? "—"}</div>
          <div className="mt-1 text-[12px] text-muted">demand you do not have stock for</div>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard title="Calls and leads per day">
          <ResponsiveContainer>
            <BarChart data={data?.per_day ?? []}>
              <CartesianGrid vertical={false} stroke="#ece8dd" />
              <XAxis dataKey="day" tick={axis} tickLine={false} axisLine={false} interval={1} />
              <YAxis tick={axis} tickLine={false} axisLine={false} allowDecimals={false} width={28} />
              <Tooltip cursor={{ fill: "#f6f4ee" }} />
              <Bar dataKey="calls" name="Calls" fill={INK} radius={[3, 3, 0, 0]} />
              <Bar dataKey="leads" name="Leads" fill={OLIVE} radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Response time (seconds)">
          <ResponsiveContainer>
            <LineChart data={(data?.per_day ?? []).map((d) => ({ ...d, s: d.latency_ms ? d.latency_ms / 1000 : null }))}>
              <CartesianGrid vertical={false} stroke="#ece8dd" />
              <XAxis dataKey="day" tick={axis} tickLine={false} axisLine={false} interval={1} />
              <YAxis tick={axis} tickLine={false} axisLine={false} width={28} />
              <Tooltip />
              <Line dataKey="s" name="Seconds" stroke={OLIVE} strokeWidth={2} dot={{ r: 3 }} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Most asked-for places">
          <ResponsiveContainer>
            <BarChart data={data?.localities ?? []} layout="vertical" margin={{ left: 10 }}>
              <XAxis type="number" hide allowDecimals={false} />
              <YAxis type="category" dataKey="place" tick={axis} tickLine={false} axisLine={false} width={190} interval={0} />
              <Tooltip cursor={{ fill: "#f6f4ee" }} />
              <Bar dataKey="n" name="Searches" fill={OLIVE} radius={[0, 3, 3, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <Card className="p-5">
          <div className="mb-4 font-serif text-[17px] font-medium">Call outcomes</div>
          <div className="space-y-3">
            {(data?.outcomes ?? []).map((o) => (
              <div key={o.outcome}>
                <div className="mb-1 flex justify-between text-[13px]">
                  <span className="capitalize">{o.outcome.replace("_", " ")}</span>
                  <span className="text-muted tabular-nums">
                    {o.n} · {total ? Math.round((100 * o.n) / total) : 0}%
                  </span>
                </div>
                <div className="h-2 rounded-full bg-cream">
                  <div className="h-2 rounded-full bg-olive" style={{ width: `${total ? (100 * o.n) / total : 0}%` }} />
                </div>
              </div>
            ))}
          </div>
          <div className="mt-6 mb-2 font-serif text-[15px] font-medium">BHK demand</div>
          <div className="flex flex-wrap gap-2">
            {(data?.bhk ?? []).map((b) => (
              <span key={b.bhk} className="rounded-md bg-sand px-2.5 py-1 text-[12.5px] text-sand-ink">
                {b.bhk}: <b>{b.n}</b>
              </span>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}
