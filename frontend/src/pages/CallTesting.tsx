import { RotateCcw, Send } from "lucide-react";
import { useState, type FormEvent } from "react";
import { InventoryPanel } from "../components/InventoryPanel";
import { Transcript } from "../components/Transcript";
import { Button, Card, ErrorNote, PageHeader } from "../components/ui";
import { api, type SearchEvent, type Turn } from "../lib/api";

type ChatOut = { session_id: string; reply: string; greeting: string; events: ({ type: string } & Record<string, any>)[] };

const SAMPLES = [
  "Do you have a 3 BHK in Gurgaon with a gym?",
  "2 BHK on Dwarka Expressway under 1.5 crore",
  "Anything in Vasant Kunj near the metro?",
  "Is there a home loan tie-up?",
  "I want to talk to a person",
];

/** Text-only chat with the same agent: test prompts without a microphone or Deepgram. */
export default function CallTesting() {
  const [session, setSession] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [search, setSearch] = useState<SearchEvent | null>(null);
  const [notes, setNotes] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ms, setMs] = useState<number | null>(null);

  async function send(message: string) {
    if (!message.trim() || busy) return;
    setBusy(true);
    setError(null);
    setText("");
    setTurns((t) => [...t, { role: "caller", text: message }]);
    const t0 = performance.now();
    try {
      const out = await api<ChatOut>("/api/test/chat", { method: "POST", body: JSON.stringify({ message, session_id: session }) });
      setMs(Math.round(performance.now() - t0));
      if (!session) setTurns((t) => [{ role: "maya", text: out.greeting }, ...t]);
      setSession(out.session_id);
      setTurns((t) => [...t, { role: "maya", text: out.reply }]);
      for (const e of out.events) {
        if (e.type === "search") setSearch(e as unknown as SearchEvent);
        if (e.type === "lead") setNotes((n) => [...n, `Lead saved: ${e.name}`]);
        if (e.type === "handoff") setNotes((n) => [...n, `Human queue: ${e.reason}`]);
        if (e.type === "gap") setNotes((n) => [...n, `Knowledge gap: ${e.question}`]);
      }
    } catch (e) {
      setError((e as Error).message);
      setTurns((t) => t.slice(0, -1));
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setSession(null);
    setTurns([]);
    setSearch(null);
    setNotes([]);
    setMs(null);
  }

  return (
    <>
      <PageHeader
        eyebrow="Maya"
        title="Call testing"
        subtitle="Type instead of talking. Same brain, same tools, same database: the quickest way to check Maya's answers."
        right={
          <Button variant="ghost" onClick={reset}>
            <RotateCcw className="h-4 w-4" /> New test
          </Button>
        }
      />
      <ErrorNote message={error} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[400px_1fr]">
        <Card className="flex h-[620px] flex-col">
          <div className="flex-1 overflow-y-auto p-5">
            <Transcript turns={turns} empty="Pick a sample below or type a question." />
            {busy && <p className="mt-3 text-[13px] text-muted">Maya is thinking…</p>}
          </div>
          {notes.length > 0 && (
            <div className="border-t border-line px-5 py-2.5 text-[12.5px] text-olive">
              {notes.map((n, i) => (
                <div key={i}>• {n}</div>
              ))}
            </div>
          )}
          <div className="border-t border-line p-3">
            <div className="mb-2 flex flex-wrap gap-1.5">
              {SAMPLES.map((s) => (
                <button key={s} onClick={() => send(s)} disabled={busy} className="rounded-full border border-line px-2.5 py-1 text-[11.5px] text-muted hover:bg-cream disabled:opacity-50">
                  {s}
                </button>
              ))}
            </div>
            <form
              className="flex gap-2"
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                send(text);
              }}
            >
              <input
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Ask like a caller would…"
                className="flex-1 rounded-lg border border-line px-3 py-2 text-[13.5px] outline-none focus:border-olive"
              />
              <Button type="submit" disabled={busy || !text.trim()}>
                <Send className="h-4 w-4" />
              </Button>
            </form>
            {ms != null && <p className="mt-1.5 text-[11.5px] text-muted">Last reply in {(ms / 1000).toFixed(2)} s (full text, no voice)</p>}
          </div>
        </Card>
        <div>
          <InventoryPanel search={search} />
        </div>
      </div>
    </>
  );
}
