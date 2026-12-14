import { CheckCircle2, XCircle } from "lucide-react";
import { Card, ErrorNote, PageHeader, Td } from "../components/ui";
import { useApi } from "../lib/api";

type SettingsData = {
  agent_name: string;
  company_name: string;
  groq_model: string;
  groq_fallback_model: string;
  stt_model: string;
  stt_language: string;
  tts_model: string;
  embedding_model: string;
  deepgram_key_set: boolean;
  groq_key_set: boolean;
};
type Project = { name: string; city: string; locality: string; available: number; total: number };

function KeyStatus({ ok, name }: { ok: boolean; name: string }) {
  return (
    <div className="flex items-center gap-2 text-[13.5px]">
      {ok ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <XCircle className="h-4 w-4 text-red-600" />}
      <code>{name}</code> <span className="text-muted">{ok ? "set" : "missing: add it to .env and restart the backend"}</span>
    </div>
  );
}

export default function SettingsPage() {
  const { data, error } = useApi<SettingsData>("/api/settings");
  const { data: projects } = useApi<Project[]>("/api/inventory/stats");

  const rows: [string, string, string][] = data
    ? [
        ["Speech to text", `Deepgram ${data.stt_model}`, `language: ${data.stt_language}`],
        ["Brain (LLM)", `Groq ${data.groq_model}`, `fallback: ${data.groq_fallback_model}`],
        ["Voice", `Deepgram Aura · ${data.tts_model}`, "mp3, sentence by sentence"],
        ["Embeddings", data.embedding_model, "runs locally, free (fastembed)"],
        ["Vector search", "PostgreSQL + pgvector", "SQL filters + cosine similarity"],
      ]
    : [];

  return (
    <>
      <PageHeader eyebrow="Maya" title="Settings" subtitle="How Maya is wired. Change models in the .env file, then restart the backend." />
      <ErrorNote message={error} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 font-serif text-[17px] font-medium">API keys</div>
          {data && (
            <div className="space-y-2">
              <KeyStatus ok={data.deepgram_key_set} name="DEEPGRAM_API_KEY" />
              <KeyStatus ok={data.groq_key_set} name="GROQ_API_KEY" />
            </div>
          )}
          <p className="mt-4 text-[12.5px] leading-relaxed text-muted">
            Only these two keys are needed. Everything else (Postgres, pgvector, embeddings, the UI) is free and runs on your machine.
          </p>
        </Card>
        <Card className="overflow-hidden">
          <div className="px-5 pt-5 pb-2 font-serif text-[17px] font-medium">Pipeline</div>
          <table className="w-full">
            <tbody className="divide-y divide-line">
              {rows.map(([k, v, n]) => (
                <tr key={k}>
                  <Td className="text-muted">{k}</Td>
                  <Td>
                    <div className="font-medium">{v}</div>
                    <div className="text-[12px] text-muted">{n}</div>
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card className="overflow-hidden lg:col-span-2">
          <div className="px-5 pt-5 pb-2 font-serif text-[17px] font-medium">Inventory</div>
          <table className="w-full">
            <tbody className="divide-y divide-line">
              {(projects ?? []).map((p) => (
                <tr key={p.name}>
                  <Td className="font-medium">{p.name}</Td>
                  <Td className="text-muted">
                    {p.locality}, {p.city}
                  </Td>
                  <Td right>
                    {p.available} of {p.total} available
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
    </>
  );
}
