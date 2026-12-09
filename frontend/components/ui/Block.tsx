"use client";
import { ChevronDown, ExternalLink, Lightbulb } from "lucide-react";
import { useId, useState } from "react";
import { COPY, EXPLAIN, type BlockId } from "@/lib/explain";
import { tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { SourceInfo } from "@/lib/types";
import { Badge, Card, cx } from "./primitives";

/**
 * Report block: title + one-line plain meaning + «Как это читать» disclosure (what / how / where from).
 * The disclosure sits right under the heading so the explanation is next to the thing it explains.
 */
export function Block({ id, title, lead, actions, children, sources = [], flat, className, explain, quietTitle }: {
  id?: string; title: string; quietTitle?: boolean; lead?: React.ReactNode; actions?: React.ReactNode; children: React.ReactNode;
  sources?: SourceInfo[]; flat?: boolean; className?: string; explain?: BlockId;
}) {
  const [open, setOpen] = useState(false);
  const { lang } = usePrefs();
  const c = COPY[lang];
  const panelId = useId();
  const Wrap = flat ? "section" : Card;
  return (
    <Wrap id={id} className={cx(!flat && "p-4 sm:p-6", "scroll-mt-32", className)}>
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 max-w-[62ch]">
          <h3 className={quietTitle ? "sr-only" : "text-lg font-semibold leading-snug"}>{title}</h3>
          {lead && <p className="mt-1 text-pretty text-sm leading-relaxed text-muted text-pretty">{lead}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {actions}
          {explain && (
            <button onClick={() => setOpen(!open)} aria-expanded={open} aria-controls={panelId}
              className={cx("inline-flex h-8 items-center gap-1.5 rounded-pill border px-3 text-xs font-medium transition-colors duration-fast",
                open ? "border-accent/50 bg-accent/10 text-accent-ink" : "border-line text-muted hover:border-ink/30 hover:text-ink")}>
              {c.howToRead}<ChevronDown size={14} aria-hidden className={cx("transition-transform duration-base", open && "rotate-180")} />
            </button>
          )}
        </div>
      </div>
      {explain && open && <ExplainPanel id={panelId} block={explain} sources={sources} />}
      <div className="mt-5">{children}</div>
    </Wrap>
  );
}

export function ExplainPanel({ id, block, sources }: { id?: string; block: BlockId; sources: SourceInfo[] }) {
  const { lang } = usePrefs();
  const ex = EXPLAIN[lang][block];
  const c = COPY[lang];
  const linked = sources.filter((s) => ex.sources.includes(s.kind) || ex.sources.includes(s.id));
  return (
    <div id={id} className="explain-in mt-4 grid gap-5 rounded border border-line bg-sunken/60 p-4 text-sm leading-relaxed sm:p-5 lg:grid-cols-[1fr_1.4fr_1fr]">
      <div>
        <h4 className="mb-1.5 font-sans text-xs font-semibold text-muted">{c.whatShows}</h4>
        <p className="text-pretty">{ex.what}</p>
        {ex.read && <p className="mt-3 flex gap-2 text-pretty text-muted"><Lightbulb size={15} className="mt-0.5 shrink-0 text-warning" aria-hidden />{ex.read}</p>}
      </div>
      <div>
        <h4 className="mb-1.5 font-sans text-xs font-semibold text-muted">{c.howBuilt}</h4>
        <ul className="flex flex-col gap-1.5">
          {ex.how.map((h, i) => <li key={i} className="relative pl-4 text-pretty before:absolute before:left-0 before:top-[0.6em] before:h-1 before:w-2 before:rounded-pill before:bg-accent/60">{h}</li>)}
        </ul>
      </div>
      <div>
        <h4 className="mb-1.5 font-sans text-xs font-semibold text-muted">{c.whereFrom}</h4>
        {linked.length ? <SourceLinks sources={linked} /> : <p className="text-muted">{c.noLinkedSources}</p>}
      </div>
    </div>
  );
}

export function SourceLinks({ sources, compact }: { sources: SourceInfo[]; compact?: boolean }) {
  const { lang } = usePrefs();
  const c = COPY[lang];
  return (
    <ul className={cx("flex flex-col", compact ? "gap-1" : "gap-2")}>
      {sources.map((s) => (
        <li key={s.id} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
          {s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-accent-ink underline decoration-accent/30 underline-offset-2 hover:decoration-accent">
            {tr(s.title, lang) || s.name}<ExternalLink size={12} aria-hidden /></a> : <span>{tr(s.title, lang) || s.name}</span>}
          {s.demo && <Badge tone="demo">{c.demoSrc}</Badge>}
          {s.error && <Badge tone="warning">{c.failed}</Badge>}
        </li>
      ))}
    </ul>
  );
}

/** Small stat used in history / sources: label above, value below, optional trend colouring done by caller. */
export function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-0.5 font-display text-xl font-semibold num leading-tight">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-muted">{hint}</div>}
    </div>
  );
}
