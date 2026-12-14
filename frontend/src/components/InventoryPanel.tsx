import { Database } from "lucide-react";
import { crore, type SearchEvent } from "../lib/api";
import { Card, Tag } from "./ui";

/** The "Inventory search" card: what the caller asked and the flats Maya found. */
export function InventoryPanel({ search }: { search: SearchEvent | null }) {
  return (
    <Card className="overflow-hidden">
      <div className="flex items-center justify-between border-b border-line px-6 py-4">
        <div className="flex items-center gap-2.5">
          <Database className="h-4 w-4 text-muted" />
          <span className="font-serif text-[18px] font-medium">Inventory search</span>
        </div>
        <span className="text-[12px] text-muted">
          Vector search · pgvector{search ? ` · ${(search.ms / 1000).toFixed(2)} s` : ""}
        </span>
      </div>

      {!search ? (
        <div className="px-6 py-16 text-center">
          <p className="font-serif text-[20px] text-ink/80">Waiting for a question</p>
          <p className="mt-2 text-[13.5px] text-muted">Ask Maya about a flat. Her live inventory lookup shows up here.</p>
        </div>
      ) : (
        <div>
          <div className="px-6 pt-5 pb-4">
            <div className="eyebrow mb-2">The caller asked</div>
            <p className="font-serif text-[26px] leading-snug font-medium">“{search.query}”</p>
            {search.tags.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {search.tags.map((t) => (
                  <Tag key={t}>{t}</Tag>
                ))}
              </div>
            )}
            <p className="mt-5 text-[13px] text-muted">
              <span className="font-semibold text-ink">{search.count}</span> open flats match.
              {search.count > 0 && " Closest first:"}
            </p>
          </div>
          {search.results.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px]">
                <thead className="border-y border-line bg-cream/70">
                  <tr className="text-left text-[11px] font-semibold tracking-[0.08em] text-muted uppercase">
                    <th className="px-6 py-2.5">Project</th>
                    <th className="px-3 py-2.5">Flat</th>
                    <th className="px-3 py-2.5 text-right">BHK</th>
                    <th className="px-3 py-2.5 text-right">Floor</th>
                    <th className="px-3 py-2.5">Facing</th>
                    <th className="px-3 py-2.5 text-right">Sq ft</th>
                    <th className="px-3 py-2.5 text-right">Price</th>
                    <th className="px-6 py-2.5 text-right">Parking</th>
                  </tr>
                </thead>
                <tbody>
                  {search.results.map((r) => (
                    <tr key={r.id} className="border-b border-line/70 last:border-0">
                      <td className="px-6 py-3">
                        <div className="text-[13.5px] font-medium whitespace-nowrap">{r.project.replace("Nestora ", "")}</div>
                        <div className="text-[11.5px] whitespace-nowrap text-muted">{r.locality.split(",")[0]}</div>
                      </td>
                      <td className="px-3 py-3 text-[13px] whitespace-nowrap text-muted">
                        {r.tower} · {r.flat_no}
                      </td>
                      <td className="px-3 py-3 text-right text-[13.5px] tabular-nums">{r.bhk}</td>
                      <td className="px-3 py-3 text-right text-[13.5px] tabular-nums">{r.floor === 0 ? "G" : r.floor}</td>
                      <td className="px-3 py-3 text-[13.5px] whitespace-nowrap">{r.facing}</td>
                      <td className="px-3 py-3 text-right text-[13.5px] tabular-nums">{r.sqft.toLocaleString("en-IN")}</td>
                      <td className="px-3 py-3 text-right text-[13.5px] font-semibold whitespace-nowrap tabular-nums">{crore(r.price_cr)}</td>
                      <td className="px-6 py-3 text-right text-[13.5px] tabular-nums">{r.parking}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="px-6 pb-6 text-[13.5px] text-muted">No flat matches every filter, so Maya will offer an alternative instead of guessing.</p>
          )}
        </div>
      )}
    </Card>
  );
}
