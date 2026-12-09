"use client";
import { AlertTriangle, ArrowDownRight, ArrowRight, ArrowUpRight, Info, X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { Direction } from "@/lib/types";

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");
export { cx };

/* ── Button ───────────────────────────────────────────── */
type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "quiet" | "ghost"; loading?: boolean; size?: "sm" | "md" };
export function Button({ variant = "quiet", loading, size = "md", className, children, disabled, ...p }: BtnProps) {
  return (
    <button
      {...p}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-pill font-medium transition-colors duration-fast ease-tide",
        "disabled:cursor-not-allowed disabled:opacity-50",
        size === "sm" ? "h-8 px-3 text-sm" : "h-10 px-4 text-sm",
        variant === "primary" && "bg-accent text-on-accent hover:bg-accent/90",
        variant === "quiet" && "border border-line bg-surface text-ink hover:border-ink/40",
        variant === "ghost" && "text-muted hover:bg-sunken hover:text-ink",
        className,
      )}
    >
      {loading && <span className="h-3 w-3 animate-spin rounded-full border-2 border-current border-r-transparent" aria-hidden />}
      {children}
    </button>
  );
}

/* ── SegmentedControl (radiogroup, arrow keys) ───────── */
export function SegmentedControl<T extends string>({ value, onChange, options, label, size = "md" }:
  { value: T; onChange: (v: T) => void; options: { value: T; label: string; disabled?: boolean; hint?: string }[]; label: string; size?: "sm" | "md" }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: React.KeyboardEvent, i: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const dir = e.key === "ArrowRight" ? 1 : -1;
    for (let k = 1; k <= options.length; k++) {
      const j = (i + dir * k + options.length) % options.length;
      if (!options[j].disabled) { onChange(options[j].value); refs.current[j]?.focus(); break; }
    }
  };
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-pill border border-line bg-sunken p-1">
      {options.map((o, i) => {
        const on = o.value === value;
        return (
          <button key={o.value} ref={(el) => { refs.current[i] = el; }} role="radio" aria-checked={on} tabIndex={on ? 0 : -1}
            disabled={o.disabled} title={o.hint} onClick={() => onChange(o.value)} onKeyDown={(e) => onKey(e, i)}
            className={cx("rounded-pill font-medium transition-all duration-base ease-tide num",
              size === "sm" ? "h-7 px-3 text-xs" : "h-9 px-4 text-sm",
              on ? "bg-surface text-ink shadow-lift" : "text-muted hover:text-ink",
              "disabled:cursor-not-allowed disabled:opacity-40")}>
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

/* ── Card: one surface level; hierarchy comes from padding & type, not from shadows ── */
export function Card({ as: Tag = "section", className, children, ...p }: { as?: React.ElementType; className?: string; children: React.ReactNode } & React.HTMLAttributes<HTMLElement>) {
  return <Tag {...p} className={cx("rounded-lg border border-line bg-surface", className)}>{children}</Tag>;
}

/* ── Badge ─────────────────────────────────────────────── */
export function Badge({ tone = "neutral", children, title, icon }: { tone?: "neutral" | "demo" | "estimate" | "warning" | "positive" | "negative" | "info"; children: React.ReactNode; title?: string; icon?: React.ReactNode }) {
  const tones = {
    neutral: "border-line text-muted",
    demo: "border-lantern/50 bg-lantern/10 text-warning",
    estimate: "border-dashed border-muted/60 text-muted",
    warning: "border-warning/40 bg-warning/10 text-warning",
    positive: "border-positive/30 bg-positive/10 text-positive",
    negative: "border-negative/30 bg-negative/10 text-negative",
    info: "border-info/30 bg-info/10 text-info",
  };
  const body = <span className={cx("inline-flex h-6 items-center gap-1 whitespace-nowrap rounded-pill border px-2 text-xs font-medium", tones[tone])}>{icon}{children}</span>;
  return title ? <Tooltip content={title}>{body}</Tooltip> : body;
}

/* ── Tooltip: hover + focus, Esc closes, aria-describedby ─ */
export function Tooltip({ content, children, side = "top" }: { content: React.ReactNode; children: React.ReactElement; side?: "top" | "bottom" }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [open]);
  return (
    <span className="relative inline-flex" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}>
      <span tabIndex={0} aria-describedby={open ? id : undefined} className="inline-flex rounded-pill">{children}</span>
      {open && (
        <span role="tooltip" id={id}
          className={cx("pointer-events-none absolute left-1/2 z-50 w-max max-w-[18rem] -translate-x-1/2 rounded border border-line bg-surface px-3 py-2 text-xs leading-relaxed text-ink shadow-lift",
            side === "top" ? "bottom-full mb-2" : "top-full mt-2")}>
          {content}
        </span>
      )}
    </span>
  );
}

export function InfoTip({ content, label = "?" }: { content: React.ReactNode; label?: string }) {
  return (
    <Tooltip content={content}>
      <span aria-label={typeof content === "string" ? content : label} className="inline-flex h-5 w-5 items-center justify-center rounded-pill text-faint hover:text-ink">
        <Info size={14} aria-hidden />
      </span>
    </Tooltip>
  );
}

/* ── Trend glyph: direction is never colour-only ───────── */
export function Trend({ value, direction, children, size = 16 }: { value?: number | null; direction?: Direction | null; children?: React.ReactNode; size?: number }) {
  const d: Direction = direction ?? (value == null ? "flat" : value > 3 ? "up" : value < -3 ? "down" : "flat");
  const Icon = d === "up" ? ArrowUpRight : d === "down" ? ArrowDownRight : ArrowRight;
  return (
    <span className={cx("inline-flex items-center gap-1 num", d === "up" && "text-positive", d === "down" && "text-negative", d === "flat" && "text-muted")}>
      <Icon size={size} strokeWidth={2.25} aria-hidden />{children}
    </span>
  );
}

/* ── KpiStat ───────────────────────────────────────────── */
export function KpiStat({ label, value, hint, trend, loading, state }: { label: string; value: React.ReactNode; hint?: string; trend?: number | null; loading?: boolean; state?: "empty" | "error" }) {
  return (
    <div className="flex min-w-0 flex-col gap-1 py-3">
      <span className="text-sm text-muted">{label}</span>
      {loading ? <Skeleton className="h-7 w-20" /> : state ? <span className="text-lg text-faint">—</span> : (
        <span className="font-display text-xl font-semibold num">{trend !== undefined ? <Trend value={trend}>{value}</Trend> : value}</span>
      )}
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <span aria-hidden className={cx("skeleton block", className)} />;
}

/* ── EmptyState: always offers the next step ─────────── */
export function EmptyState({ title, body, action, tone = "empty" }: { title: string; body?: string; action?: React.ReactNode; tone?: "empty" | "error" | "partial" }) {
  return (
    <div role={tone === "error" ? "alert" : undefined} className="flex flex-col items-start gap-3 rounded-lg border border-dashed border-line px-6 py-8">
      <TideMark tone={tone} />
      <h3 className="text-lg font-semibold">{title}</h3>
      {body && <p className="measure text-sm text-muted text-pretty">{body}</p>}
      {action}
    </div>
  );
}

function TideMark({ tone }: { tone: string }) {
  // three wave strokes; the error state breaks the middle one
  return (
    <svg width="44" height="22" viewBox="0 0 44 22" aria-hidden className={tone === "error" ? "text-negative" : "text-faint"}>
      <path d="M2 5c5-4 9 4 14 0s9 4 14 0 9 4 12 0" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      <path d={tone === "error" ? "M2 11c5-4 9 4 14 0M28 11c4-3 9 3 14 0" : "M2 11c5-4 9 4 14 0s9 4 14 0 9 4 12 0"} fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      <path d="M2 17c5-4 9 4 14 0s9 4 14 0 9 4 12 0" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" opacity=".5" />
    </svg>
  );
}

/* ── Toast ─────────────────────────────────────────────── */
export function Toast({ children, tone = "info", onClose }: { children: React.ReactNode; tone?: "info" | "warning" | "error"; onClose?: () => void }) {
  return (
    <div role="status" aria-live="polite" className={cx("flex items-start gap-3 rounded border bg-surface px-4 py-3 text-sm shadow-lift",
      tone === "warning" && "border-warning/40", tone === "error" && "border-negative/40", tone === "info" && "border-line")}>
      {tone !== "info" ? <AlertTriangle size={16} className={tone === "error" ? "text-negative" : "text-warning"} aria-hidden /> : <Info size={16} className="text-info" aria-hidden />}
      <div className="flex-1">{children}</div>
      {onClose && <button onClick={onClose} aria-label="Закрыть" className="text-muted hover:text-ink"><X size={16} /></button>}
    </div>
  );
}

/* ── Sparkline (12 points, no axes; last point marked) ── */
export function Sparkline({ values, width = 96, height = 28, estimate }: { values: number[]; width?: number; height?: number; estimate?: boolean }) {
  if (!values.length) return <span className="text-xs text-faint">—</span>;
  const min = Math.min(...values), max = Math.max(...values), r = max - min || 1;
  const pts = values.map((v, i) => [2 + (i * (width - 4)) / Math.max(values.length - 1, 1), height - 3 - ((v - min) / r) * (height - 6)]);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("");
  const [lx, ly] = pts[pts.length - 1];
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden className="overflow-visible">
      <path d={d} fill="none" stroke="rgb(var(--s1))" strokeWidth="1.75" strokeLinejoin="round" strokeDasharray={estimate ? "3 2" : undefined} />
      <circle cx={lx} cy={ly} r="2.5" fill="rgb(var(--s1))" stroke="rgb(var(--surface))" strokeWidth="1.5" />
    </svg>
  );
}
