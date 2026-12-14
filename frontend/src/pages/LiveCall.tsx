import { BookOpen, Copy, PhoneCall, PhoneOff, UserRound, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { InventoryPanel } from "../components/InventoryPanel";
import { Transcript } from "../components/Transcript";
import { Button, Card, ErrorNote, PageHeader } from "../components/ui";
import { useCall } from "../hooks/useCall";

function Timer({ since }: { since: number | null }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  if (!since) return null;
  const s = Math.floor((now - since) / 1000);
  return <span className="tabular-nums">{`${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`}</span>;
}

export function VoiceBars({ active }: { active: boolean }) {
  return (
    <span className="flex h-4 items-end gap-[3px]">
      {[0, 1, 2, 3].map((i) => (
        <span
          key={i}
          className={`w-[3px] rounded-full bg-olive ${active ? "voice-bar" : "h-1"}`}
          style={active ? { height: 16, animationDelay: `${i * 0.12}s` } : undefined}
        />
      ))}
    </span>
  );
}

export default function LiveCall() {
  const call = useCall("browser");
  const live = call.status === "live" || call.status === "connecting";
  const [copied, setCopied] = useState(false);
  const shareUrl = `${location.origin}/call`;

  return (
    <>
      <PageHeader
        eyebrow="Live call"
        title="Live call"
        subtitle="Maya looks up floors, facing, sizes and prices in Nestora Homes' live flats table while you talk."
      />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[360px_1fr]">
        <div className="space-y-6">
          <Card className="p-6">
            <div className="flex gap-4">
              <div className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-sand text-sand-ink ${call.status === "live" ? "pulse-ring" : ""}`}>
                <PhoneCall className="h-5 w-5" />
              </div>
              <div>
                <div className="eyebrow">Nestora Homes · Sales line</div>
                <h2 className="mt-1 font-serif text-[30px] leading-tight font-medium">Talk to Maya</h2>
                <p className="mt-1.5 text-[13.5px] leading-relaxed text-muted">
                  Ask about any flat. Maya answers from the live inventory, never from memory.
                </p>
              </div>
            </div>

            <div className="mt-5">
              {!live ? (
                <Button className="w-full py-2.5" onClick={call.start}>
                  <PhoneCall className="h-4 w-4" /> {call.status === "ended" ? "Call again" : "Connect a call"}
                </Button>
              ) : (
                <Button variant="danger" className="w-full py-2.5" onClick={call.stop}>
                  <PhoneOff className="h-4 w-4" /> End call
                </Button>
              )}
            </div>

            {live && (
              <div className="mt-4 flex items-center justify-between rounded-lg bg-cream px-3 py-2 text-[12.5px] text-muted">
                <span className="flex items-center gap-2">
                  <span className="h-2 w-2 rounded-full bg-red-500" />
                  {call.status === "connecting" ? "Connecting…" : <>Live · <Timer since={call.startedAt} /></>}
                </span>
                <span className="flex items-center gap-2">
                  {call.speaking ? "Maya speaking" : "Listening"} <VoiceBars active={call.speaking} />
                </span>
              </div>
            )}
            {call.latency != null && (
              <p className="mt-2 text-[12px] text-muted">Last response time: {(call.latency / 1000).toFixed(2)} s</p>
            )}
          </Card>

          <ErrorNote message={call.error} />

          {call.notices.length > 0 && (
            <Card className="divide-y divide-line">
              {call.notices.map((n, i) => {
                const Icon = n.kind === "lead" ? Users : n.kind === "handoff" ? UserRound : BookOpen;
                return (
                  <div key={i} className="flex items-start gap-2.5 px-4 py-3 text-[13px]">
                    <Icon className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
                    {n.text}
                  </div>
                );
              })}
            </Card>
          )}

          <Card className="p-5">
            <div className="eyebrow mb-3">Conversation</div>
            <div className="max-h-[360px] overflow-y-auto pr-1">
              <Transcript turns={call.turns} interim={call.interim} empty="Connect a call and say something like “Do you have a 3 BHK in Gurgaon with a gym?”" />
            </div>
          </Card>

          <Card className="p-5">
            <div className="eyebrow mb-2">Customer call link</div>
            <p className="text-[12.5px] leading-relaxed text-muted">
              No phone number needed: customers open this link and tap “Call Maya”. On a phone it needs https (see README: free Cloudflare tunnel).
            </p>
            <div className="mt-3 flex items-center gap-2">
              <code className="flex-1 truncate rounded-md bg-cream px-2.5 py-1.5 text-[12px]">{shareUrl}</code>
              <Button
                variant="ghost"
                className="px-2.5 py-1.5"
                onClick={() => {
                  navigator.clipboard?.writeText(shareUrl);
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1500);
                }}
              >
                <Copy className="h-3.5 w-3.5" /> {copied ? "Copied" : "Copy"}
              </Button>
            </div>
          </Card>
        </div>

        <div>
          <InventoryPanel search={call.search} />
        </div>
      </div>
    </>
  );
}
