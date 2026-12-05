"use client";

import Link from "next/link";

/** Shown instead of a blank screen if anything in the Study pages crashes. */
export default function StudyError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="h-full min-h-[60vh] flex flex-col items-center justify-center px-6 text-center bg-white">
      <p className="text-[15px] text-zinc-900">Something went wrong on this page.</p>
      <p className="mt-2 max-w-md text-sm text-zinc-500">{error.message}</p>
      <div className="mt-6 flex gap-4">
        <button onClick={reset} className="px-4 py-2 text-sm rounded-lg bg-indigo-600 text-white">
          Try again
        </button>
        <Link href="/dashboard/study" className="px-4 py-2 text-sm rounded-lg border border-zinc-200 text-zinc-700">
          Back to documents
        </Link>
      </div>
    </div>
  );
}
