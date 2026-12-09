"use client";
import { useEffect, useId, useRef, useState } from "react";
import { cx } from "./primitives";

/**
 * Unobtrusive comment («пояснение»): a small «?» next to a number or label. Tap or click opens a short plain
 * explanation right beside it; hover previews it on desktop. Esc, a second tap or a click elsewhere closes it.
 * `term` wraps the label itself with a dotted underline instead of the «?» button.
 */
export function Hint({ text, children, align = "start", className }: {
  text: React.ReactNode; children?: React.ReactNode; align?: "start" | "end" | "center"; className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const id = useId();
  const box = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); setPinned(false); } };
    const out = (e: PointerEvent) => { if (box.current && !box.current.contains(e.target as Node)) { setOpen(false); setPinned(false); } };
    window.addEventListener("keydown", k);
    window.addEventListener("pointerdown", out);
    return () => { window.removeEventListener("keydown", k); window.removeEventListener("pointerdown", out); };
  }, [open]);
  const toggle = () => { const v = !pinned; setPinned(v); setOpen(v); };
  return (
    <span ref={box} className={cx("relative inline-flex items-center", className)}
      onMouseEnter={(e) => { if (window.matchMedia("(hover: hover)").matches) setOpen(true); }}
      onMouseLeave={() => { if (!pinned) setOpen(false); }}>
      {children ? (
        <button type="button" onClick={toggle} aria-expanded={open} aria-describedby={open ? id : undefined}
          className="cursor-help text-left underline decoration-faint decoration-dotted decoration-1 underline-offset-4 hover:decoration-ink">
          {children}
        </button>
      ) : (
        <button type="button" onClick={toggle} aria-expanded={open} aria-label="?" aria-describedby={open ? id : undefined}
          className={cx("inline-flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-pill border text-[11px] font-semibold leading-none transition-colors",
            open ? "border-accent bg-accent text-on-accent" : "border-line text-muted hover:border-accent hover:text-accent-ink")}>?</button>
      )}
      {open && (
        <span role="note" id={id}
          className={cx("hint-pop absolute top-full z-50 mt-2 w-[min(19rem,calc(100vw-2rem))] rounded-md border border-line bg-surface p-3 text-left text-[13px] font-normal normal-case leading-relaxed tracking-normal text-ink shadow-lift",
            align === "end" ? "right-0" : align === "center" ? "left-1/2 -translate-x-1/2" : "left-0")}>
          {text}
        </span>
      )}
    </span>
  );
}

/** A label with its «?» comment: «Сезонность (?)». */
export function Labeled({ label, hint, className, align }: { label: React.ReactNode; hint: React.ReactNode; className?: string; align?: "start" | "end" | "center" }) {
  return <span className={cx("inline-flex items-center gap-1.5", className)}>{label}<Hint text={hint} align={align} /></span>;
}
