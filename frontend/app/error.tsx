"use client";
import { ErrorView } from "@/components/report/States";
export default function Error({ reset }: { error: Error; reset: () => void }) { return <ErrorView onRetry={reset} />; }
