import { Check, Phone } from "lucide-react";
import { useState } from "react";
import { Button, Card, Empty, ErrorNote, PageHeader, Pill } from "../components/ui";
import { api, dateTime, useApi, type Handoff } from "../lib/api";

export default function HumanQueue() {
  const [tab, setTab] = useState<"open" | "all">("open");
  const { data, error, reload } = useApi<Handoff[]>(`/api/handoffs?status=${tab}`, 8000);
  const [busy, setBusy] = useState<number | null>(null);

  async function resolve(id: number) {
    setBusy(id);
    try {
      await api(`/api/handoffs/${id}/resolve`, { method: "POST" });
      await reload();
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Needs you"
        title="Human queue"
        subtitle="Callers Maya handed to the team: price negotiation, bookings, upset callers or technical trouble. Call them back, then mark done."
        right={
          <div className="flex rounded-lg border border-line bg-paper p-0.5 text-[13px]">
            {(["open", "all"] as const).map((t) => (
              <button key={t} onClick={() => setTab(t)} className={`rounded-md px-3 py-1 capitalize ${tab === t ? "bg-sand text-sand-ink" : "text-muted"}`}>
                {t}
              </button>
            ))}
          </div>
        }
      />
      <ErrorNote message={error} />
      <Card>
        {!data?.length ? (
          <Empty>{tab === "open" ? "Queue is empty. Maya handled everything." : "No handoffs yet."}</Empty>
        ) : (
          <div className="divide-y divide-line">
            {data.map((h) => (
              <div key={h.id} className="flex items-start gap-4 px-6 py-4">
                <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-sand text-[12px] font-semibold text-sand-ink">
                  {(h.caller_name || "?").split(" ").map((p) => p[0]).join("").slice(0, 2)}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-[14px] font-medium">{h.caller_name || "Unknown caller"}</span>
                    <Pill value={h.status} />
                  </div>
                  <p className="mt-0.5 text-[13.5px]">{h.reason}</p>
                  {h.call_summary && <p className="mt-1 text-[12.5px] text-muted">Call: {h.call_summary}</p>}
                  <p className="mt-1 text-[12px] text-muted">
                    {dateTime(h.created_at)}
                    {h.call_id ? ` · call #${h.call_id}` : ""}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  {h.caller_phone && (
                    <a href={`tel:${h.caller_phone}`} className="flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-[13px] hover:bg-cream">
                      <Phone className="h-3.5 w-3.5" /> {h.caller_phone}
                    </a>
                  )}
                  {h.status === "open" && (
                    <Button onClick={() => resolve(h.id)} disabled={busy === h.id} className="py-1.5">
                      <Check className="h-4 w-4" /> Done
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </>
  );
}
