"use client";
import { BarChart3, Table2 } from "lucide-react";
import { useState } from "react";
import { usePrefs } from "@/lib/prefs";
import { Card, EmptyState, cx } from "../ui/primitives";

/**
 * Every chart sits in a ChartFrame: title + unit, optional controls, chart/table switch (a11y),
 * skeleton while loading, a meaningful empty state, and a footnote line for sources/caveats.
 */
export function ChartFrame({ title, unit, actions, children, table, footnote, loading, empty, height = 320, className, flat }: {
  title: string; unit?: string; actions?: React.ReactNode; children: React.ReactNode; table?: React.ReactNode; footnote?: React.ReactNode;
  loading?: boolean; empty?: { title: string; body?: string } | null; height?: number; className?: string; flat?: boolean;
}) {
  const { t } = usePrefs();
  const [view, setView] = useState<"chart" | "table">("chart");
  const Wrap = flat ? "section" : Card;
  return (
    <Wrap className={cx(!flat && "p-4 sm:p-6", className)}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold">{title}</h3>
          {unit && <p className="text-sm text-muted">{unit}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {actions}
          {table && (
            <button onClick={() => setView(view === "chart" ? "table" : "chart")} aria-pressed={view === "table"}
              className="inline-flex h-8 items-center gap-1.5 rounded-pill px-3 text-xs text-muted hover:bg-sunken hover:text-ink">
              {view === "chart" ? <Table2 size={14} aria-hidden /> : <BarChart3 size={14} aria-hidden />}
              {view === "chart" ? t.tableView : t.chartView}
            </button>
          )}
        </div>
      </div>
      {loading ? <span aria-hidden className="skeleton block w-full" style={{ height }} /> : empty ? <EmptyState title={empty.title} body={empty.body} /> :
        view === "table" && table ? <div className="max-h-[420px] overflow-auto">{table}</div> :
          <div style={{ height }} className="w-full">{children}</div>}
      {footnote && <div className="mt-3 text-xs text-muted">{footnote}</div>}
    </Wrap>
  );
}

export function DataTable({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-sm num">
      <thead className="sticky top-0 bg-surface text-left text-muted">
        <tr>{head.map((h) => <th key={h} scope="col" className="py-2 pr-4 font-medium">{h}</th>)}</tr>
      </thead>
      <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="py-1.5 pr-4">{c}</td>)}</tr>)}</tbody>
    </table>
  );
}
