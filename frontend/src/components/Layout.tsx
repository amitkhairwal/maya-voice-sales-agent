import {
  AudioWaveform,
  BarChart3,
  BookOpen,
  LayoutGrid,
  PhoneCall,
  PhoneIncoming,
  Settings,
  UserRound,
  Users,
} from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useApi } from "../lib/api";

type Summary = { human_queue: number; knowledge_gaps: number; calls_today: number; in_follow_up: number };

function Item({
  to,
  icon: Icon,
  children,
  badge,
  badgeTone = "red",
}: {
  to: string;
  icon: ComponentType<{ className?: string }>;
  children: ReactNode;
  badge?: number;
  badgeTone?: "red" | "gray";
}) {
  return (
    <NavLink
      to={to}
      end={to === "/"}
      className={({ isActive }) =>
        `group relative flex items-center gap-3 rounded-lg px-3 py-2 text-[13.5px] transition ${
          isActive ? "bg-side-2 text-white" : "text-side-ink hover:bg-side-2/60 hover:text-white"
        }`
      }
    >
      {({ isActive }) => (
        <>
          {isActive && <span className="absolute top-1.5 bottom-1.5 -left-3 w-[3px] rounded-r bg-olive" />}
          <Icon className="h-[17px] w-[17px] shrink-0" />
          <span className="flex-1">{children}</span>
          {!!badge && (
            <span
              className={`min-w-5 rounded-full px-1.5 text-center text-[11px] leading-5 font-semibold ${
                badgeTone === "red" ? "bg-red-600 text-white" : "bg-white/10 text-side-ink"
              }`}
            >
              {badge}
            </span>
          )}
        </>
      )}
    </NavLink>
  );
}

function Group({ label, children }: { label?: string; children: ReactNode }) {
  return (
    <div className="mt-5">
      {label && <div className="mb-1.5 px-3 text-[10.5px] font-semibold tracking-[0.14em] text-side-ink/60 uppercase">{label}</div>}
      <div className="space-y-0.5">{children}</div>
    </div>
  );
}

export function Layout() {
  const { data } = useApi<Summary>("/api/summary", 8000);
  return (
    <div className="flex h-full">
      <aside className="flex w-[248px] shrink-0 flex-col bg-side px-3 py-5">
        <div className="flex items-center gap-2.5 px-3">
          <div className="grid h-8 w-8 place-items-center rounded-lg bg-olive font-serif text-[17px] text-white">N</div>
          <div>
            <div className="font-serif text-[15px] leading-tight text-white">Nestora Homes</div>
            <div className="text-[11px] text-side-ink">Sales console</div>
          </div>
        </div>

        <nav className="mt-3 flex-1 overflow-y-auto">
          <Group>
            <Item to="/" icon={LayoutGrid}>Overview</Item>
          </Group>
          <Group label="Needs you">
            <Item to="/queue" icon={UserRound} badge={data?.human_queue}>Human queue</Item>
            <Item to="/gaps" icon={BookOpen} badge={data?.knowledge_gaps} badgeTone="gray">Knowledge gaps</Item>
          </Group>
          <Group label="The record">
            <Item to="/leads" icon={Users}>Leads</Item>
            <Item to="/calls" icon={PhoneIncoming}>Call log</Item>
            <Item to="/reports" icon={BarChart3}>Reports</Item>
          </Group>
          <Group label="Maya">
            <Item to="/live" icon={PhoneCall}>Live call</Item>
            <Item to="/testing" icon={AudioWaveform}>Call testing</Item>
            <Item to="/settings" icon={Settings}>Settings</Item>
          </Group>
        </nav>

        <div className="mt-4 rounded-lg bg-side-2 px-3 py-2.5">
          <div className="flex items-center gap-2.5">
            <div className="relative grid h-7 w-7 place-items-center rounded-full bg-sand text-[12px] font-semibold text-sand-ink">
              M<span className="absolute -right-0.5 -bottom-0.5 h-2.5 w-2.5 rounded-full border-2 border-side-2 bg-emerald-500" />
            </div>
            <span className="flex-1 text-[13px] font-medium text-white">Maya</span>
            <span className="text-[10.5px] font-semibold tracking-wider text-emerald-400">ACTIVE</span>
          </div>
          <div className="mt-1.5 text-[11.5px] text-side-ink">
            {data?.calls_today ?? 0} calls today · {data?.in_follow_up ?? 0} in follow-up
          </div>
        </div>
        <div className="mt-3 flex items-center gap-2.5 border-t border-white/5 px-2 pt-3">
          <div className="grid h-8 w-8 place-items-center rounded-full bg-white/10 text-[12px] font-semibold text-white">AM</div>
          <div>
            <div className="text-[13px] text-white">Aarav Mehta</div>
            <div className="text-[11px] text-side-ink">Sales Head</div>
          </div>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[1180px] px-10 py-9">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
