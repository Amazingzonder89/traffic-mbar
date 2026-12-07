"use client";
import Link from "next/link";
import { usePrefs } from "@/lib/prefs";
import { Button, EmptyState, Skeleton } from "../ui/primitives";

export function ReportSkeleton() {
  return (
    <div className="mx-auto max-w-page px-4 pt-10 sm:px-6" aria-busy="true" aria-label="Загрузка">
      <Skeleton className="h-4 w-40" />
      <div className="mt-8 grid gap-10 lg:grid-cols-2">
        <div className="flex gap-6"><Skeleton className="h-44 w-12" /><div className="flex flex-1 flex-col gap-4"><Skeleton className="h-12 w-48" /><Skeleton className="h-10 w-64" /><Skeleton className="h-4 w-56" /></div></div>
        <div className="flex flex-col gap-3"><Skeleton className="h-10 w-64" /><Skeleton className="h-4 w-full" /><Skeleton className="h-4 w-11/12" /><Skeleton className="h-4 w-3/4" /></div>
      </div>
      <div className="mt-10 grid grid-cols-2 gap-6 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-16" />)}</div>
      <Skeleton className="mt-8 h-80 w-full" />
    </div>
  );
}

export function ErrorView({ onRetry }: { onRetry?: () => void }) {
  const { t } = usePrefs();
  return (
    <div className="mx-auto max-w-page px-4 py-16 sm:px-6">
      <EmptyState tone="error" title={t.errorTitle} body={t.errorBody}
        action={<Button variant="primary" onClick={() => (onRetry ? onRetry() : location.reload())}>{t.retry}</Button>} />
    </div>
  );
}

export function NotFoundView() {
  const { t } = usePrefs();
  return (
    <div className="mx-auto max-w-page px-4 py-16 sm:px-6">
      <EmptyState title={t.notFoundTitle} body={t.notFoundBody}
        action={<Link href="/" className="text-sm font-medium text-accent-ink hover:underline">{t.home}</Link>} />
    </div>
  );
}
