import { Sparkles } from "lucide-react";
import { useState } from "react";
import { Button, Card, Empty, ErrorNote, PageHeader, Pill } from "../components/ui";
import { api, dateTime, useApi, type Gap } from "../lib/api";

function GapRow({ gap, onSaved }: { gap: Gap; onSaved: () => void }) {
  const [answer, setAnswer] = useState("");
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function save() {
    setSaving(true);
    setErr(null);
    try {
      await api(`/api/gaps/${gap.id}/answer`, { method: "POST", body: JSON.stringify({ answer }) });
      onSaved();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="px-6 py-4">
      <div className="flex items-start justify-between gap-4">
        <p className="font-serif text-[18px] leading-snug">“{gap.question}”</p>
        <Pill value={gap.status === "answered" ? "answered_gap" : gap.status} />
      </div>
      <p className="mt-1 text-[12px] text-muted">
        Asked {dateTime(gap.created_at)}
        {gap.call_id ? ` · call #${gap.call_id}` : ""}
      </p>
      {gap.status === "answered" ? (
        <p className="mt-3 rounded-lg bg-cream px-3 py-2 text-[13.5px]">
          <span className="font-medium">Maya now says:</span> {gap.answer}
        </p>
      ) : (
        <div className="mt-3 flex gap-2">
          <input
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder="Type the correct answer. Maya will use it on every new call."
            className="flex-1 rounded-lg border border-line bg-paper px-3 py-2 text-[13.5px] outline-none focus:border-olive"
          />
          <Button onClick={save} disabled={saving || answer.trim().length < 2}>
            <Sparkles className="h-4 w-4" /> Teach Maya
          </Button>
        </div>
      )}
      {err && <p className="mt-2 text-[12.5px] text-red-600">{err}</p>}
    </div>
  );
}

export default function KnowledgeGaps() {
  const [tab, setTab] = useState<"open" | "all">("open");
  const { data, error, reload } = useApi<Gap[]>(`/api/gaps?status=${tab}`);

  return (
    <>
      <PageHeader
        eyebrow="Needs you"
        title="Knowledge gaps"
        subtitle="Questions Maya refused to guess. Answer one here and it goes into her instructions for every new call."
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
      <Card className="divide-y divide-line">
        {!data?.length ? <Empty>No open gaps.</Empty> : data.map((g) => <GapRow key={g.id} gap={g} onSaved={reload} />)}
      </Card>
    </>
  );
}
