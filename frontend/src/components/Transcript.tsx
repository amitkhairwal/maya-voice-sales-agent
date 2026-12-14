import { useEffect, useRef } from "react";
import type { Turn } from "../lib/api";

export function Transcript({ turns, interim, empty }: { turns: Turn[]; interim?: string; empty?: string }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Braces matter: newer browsers return a Promise here, and React would treat it as a cleanup function.
    end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [turns, interim]);

  if (!turns.length && !interim) {
    return <p className="py-8 text-center text-[13.5px] text-muted">{empty ?? "The conversation will appear here."}</p>;
  }
  return (
    <div className="space-y-3">
      {turns.map((t, i) => (
        <div key={i} className={`flex ${t.role === "caller" ? "justify-end" : "justify-start"}`}>
          <div
            className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-[13.5px] leading-relaxed ${
              t.role === "caller" ? "rounded-br-sm bg-[#2a2a28] text-white" : "rounded-bl-sm bg-sand text-ink"
            }`}
          >
            <div className={`mb-0.5 text-[10.5px] font-semibold tracking-wide uppercase ${t.role === "caller" ? "text-white/50" : "text-sand-ink/70"}`}>
              {t.role === "caller" ? "Caller" : "Maya"}
            </div>
            {t.text}
          </div>
        </div>
      ))}
      {interim && (
        <div className="flex justify-end">
          <div className="max-w-[85%] rounded-2xl rounded-br-sm border border-dashed border-line bg-paper px-3.5 py-2 text-[13.5px] text-muted italic">
            {interim}…
          </div>
        </div>
      )}
      <div ref={end} />
    </div>
  );
}
