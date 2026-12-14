import { Card, Empty, ErrorNote, PageHeader, Td, Th } from "../components/ui";
import { api, crore, dateTime, useApi, type Lead } from "../lib/api";

const STATUSES = ["new", "follow_up", "site_visit", "closed", "lost"];

export default function Leads() {
  const { data, error, reload } = useApi<Lead[]>("/api/leads", 15000);

  async function setStatus(id: number, status: string) {
    await api(`/api/leads/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
    reload();
  }

  return (
    <>
      <PageHeader eyebrow="The record" title="Leads" subtitle="Callers who shared their details with Maya." />
      <ErrorNote message={error} />
      <Card className="overflow-hidden">
        {!data?.length ? (
          <Empty>No leads yet.</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-line bg-cream/70">
                <tr>
                  <Th>Name</Th>
                  <Th>Phone</Th>
                  <Th>Looking for</Th>
                  <Th right>Budget</Th>
                  <Th>Created</Th>
                  <Th>Status</Th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.map((l) => (
                  <tr key={l.id}>
                    <Td className="font-medium">{l.name}</Td>
                    <Td className="tabular-nums">{l.phone || "—"}</Td>
                    <Td>
                      <div>{[l.bhk && `${l.bhk} BHK`, l.locality].filter(Boolean).join(" · ") || "—"}</div>
                      {l.notes && <div className="text-[12px] text-muted">{l.notes}</div>}
                    </Td>
                    <Td right>{l.budget_cr ? `up to ${crore(l.budget_cr)}` : "—"}</Td>
                    <Td className="text-muted">{dateTime(l.created_at)}</Td>
                    <Td>
                      <select
                        value={l.status}
                        onChange={(e) => setStatus(l.id, e.target.value)}
                        className="rounded-md border border-line bg-paper px-2 py-1 text-[13px] capitalize outline-none focus:border-olive"
                      >
                        {STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {s.replace("_", " ")}
                          </option>
                        ))}
                      </select>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
