import { X } from "lucide-react";
import { useState } from "react";
import { Transcript } from "../components/Transcript";
import { Card, Empty, ErrorNote, PageHeader, Pill, Tag, Td, Th } from "../components/ui";
import { dateTime, useApi, type Call, type Turn } from "../lib/api";

type CallDetail = Call & {
  transcript: Turn[];
  searches: { query: string; filters: Record<string, unknown>; result_count: number; ms: number }[];
};

const duration = (s: number | null) => (s == null ? "—" : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`);

function Detail({ id, onClose }: { id: number; onClose: () => void }) {
  const { data } = useApi<CallDetail>(`/api/calls/${id}`);
  return (
    <div className="fixed inset-0 z-20 flex justify-end bg-black/20" onClick={onClose}>
      <div className="h-full w-full max-w-[520px] overflow-y-auto bg-cream p-7 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between">
          <div>
            <div className="eyebrow">Call #{id}</div>
            <h2 className="mt-1 font-serif text-[26px] font-medium">{data?.caller_name || "Unknown caller"}</h2>
          </div>
          <button onClick={onClose} className="rounded-md p-1 text-muted hover:bg-line">
            <X className="h-5 w-5" />
          </button>
        </div>
        {data && (
          <>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[12.5px] text-muted">
              <Pill value={data.outcome} /> {dateTime(data.started_at)} · {duration(data.duration_s)}
              {data.avg_latency_ms ? ` · ${(data.avg_latency_ms / 1000).toFixed(1)} s response` : ""}
            </div>
            {data.summary && <p className="mt-4 text-[14px] leading-relaxed">{data.summary}</p>}
            {data.searches.length > 0 && (
              <Card className="mt-5 p-4">
                <div className="eyebrow mb-2">Inventory searches</div>
                <div className="space-y-2.5">
                  {data.searches.map((s, i) => (
                    <div key={i} className="text-[13px]">
                      “{s.query}” <span className="text-muted">→ {s.result_count} flats · {s.ms} ms</span>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {Object.entries(s.filters).map(([k, v]) => (
                          <Tag key={k}>
                            {k}: {Array.isArray(v) ? v.join(", ") : String(v)}
                          </Tag>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            )}
            <Card className="mt-5 p-4">
              <div className="eyebrow mb-3">Transcript</div>
              <Transcript turns={data.transcript} />
            </Card>
          </>
        )}
      </div>
    </div>
  );
}

export default function CallLog() {
  const [tests, setTests] = useState(false);
  const { data, error } = useApi<Call[]>(`/api/calls?include_tests=${tests}`, 10000);
  const [open, setOpen] = useState<number | null>(null);

  return (
    <>
      <PageHeader
        eyebrow="The record"
        title="Call log"
        subtitle="Every conversation, with transcript, searches and outcome."
        right={
          <label className="flex items-center gap-2 text-[13px] text-muted">
            <input type="checkbox" checked={tests} onChange={(e) => setTests(e.target.checked)} className="accent-olive" />
            Show test chats
          </label>
        }
      />
      <ErrorNote message={error} />
      <Card className="overflow-hidden">
        {!data?.length ? (
          <Empty>No calls yet.</Empty>
        ) : (
          <table className="w-full">
            <thead className="border-b border-line bg-cream/70">
              <tr>
                <Th>When</Th>
                <Th>Caller</Th>
                <Th>Summary</Th>
                <Th>Outcome</Th>
                <Th right>Length</Th>
                <Th right>Response</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.map((c) => (
                <tr key={c.id} onClick={() => setOpen(c.id)} className="cursor-pointer hover:bg-cream/60">
                  <Td className="whitespace-nowrap text-muted">{dateTime(c.started_at)}</Td>
                  <Td className="whitespace-nowrap font-medium">
                    {c.caller_name || "Unknown"}
                    {c.channel === "test" && <span className="ml-1.5 text-[11px] text-muted">(test)</span>}
                  </Td>
                  <Td className="max-w-[380px] truncate text-muted">{c.summary || "—"}</Td>
                  <Td>
                    <Pill value={c.outcome} />
                  </Td>
                  <Td right>{duration(c.duration_s)}</Td>
                  <Td right>{c.avg_latency_ms ? `${(c.avg_latency_ms / 1000).toFixed(1)} s` : "—"}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {open != null && <Detail id={open} onClose={() => setOpen(null)} />}
    </>
  );
}
