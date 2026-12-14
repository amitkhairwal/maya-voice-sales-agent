import type { ReactNode } from "react";

export function PageHeader({ eyebrow, title, subtitle, right }: { eyebrow?: string; title: string; subtitle?: string; right?: ReactNode }) {
  return (
    <div className="mb-7 flex items-end justify-between gap-6">
      <div>
        {eyebrow && <div className="eyebrow mb-2">{eyebrow}</div>}
        <h1 className="font-serif text-[32px] leading-tight font-medium">{title}</h1>
        {subtitle && <p className="mt-1.5 max-w-2xl text-[14px] text-muted">{subtitle}</p>}
      </div>
      {right}
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-xl border border-line bg-paper shadow-[0_1px_2px_rgba(0,0,0,0.03)] ${className}`}>{children}</div>;
}

export function Tag({ children }: { children: ReactNode }) {
  return <span className="inline-flex items-center rounded-md bg-sand px-2 py-0.5 text-[12px] font-medium text-sand-ink">{children}</span>;
}

const OUTCOME_STYLE: Record<string, string> = {
  lead: "bg-emerald-50 text-emerald-700",
  answered: "bg-sky-50 text-sky-700",
  handoff: "bg-amber-50 text-amber-700",
  no_speech: "bg-stone-100 text-stone-500",
  in_progress: "bg-violet-50 text-violet-700",
  new: "bg-sky-50 text-sky-700",
  follow_up: "bg-amber-50 text-amber-700",
  site_visit: "bg-violet-50 text-violet-700",
  closed: "bg-emerald-50 text-emerald-700",
  lost: "bg-stone-100 text-stone-500",
  open: "bg-red-50 text-red-700",
  resolved: "bg-emerald-50 text-emerald-700",
  answered_gap: "bg-emerald-50 text-emerald-700",
};

export function Pill({ value }: { value: string }) {
  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-[11.5px] font-medium capitalize ${OUTCOME_STYLE[value] ?? "bg-stone-100 text-stone-600"}`}>
      {value.replace("_", " ")}
    </span>
  );
}

export function Button({
  children,
  onClick,
  variant = "primary",
  disabled,
  className = "",
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "ghost" | "danger";
  disabled?: boolean;
  className?: string;
  type?: "button" | "submit";
}) {
  const styles = {
    primary: "bg-olive text-white hover:bg-olive-dark",
    ghost: "border border-line bg-paper text-ink hover:bg-cream",
    danger: "bg-[#2a2a28] text-white hover:bg-black",
  }[variant];
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-[13.5px] font-medium transition disabled:opacity-50 ${styles} ${className}`}
    >
      {children}
    </button>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="px-6 py-14 text-center text-[14px] text-muted">{children}</div>;
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-[13px] text-red-700">{message}</div>;
}

export function Th({ children, right }: { children?: ReactNode; right?: boolean }) {
  return <th className={`px-5 py-2.5 text-[11px] font-semibold tracking-[0.08em] text-muted uppercase ${right ? "text-right" : "text-left"}`}>{children}</th>;
}

export function Td({ children, right, className = "" }: { children?: ReactNode; right?: boolean; className?: string }) {
  return <td className={`px-5 py-3 text-[13.5px] ${right ? "text-right tabular-nums" : ""} ${className}`}>{children}</td>;
}
