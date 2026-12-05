"use client";

import React from "react";
import Link from "next/link";
import ThemeToggle from "@/components/ui/ThemeToggle";

/** Shared frame for the sign-in and sign-up pages. */
export default function AuthShell({ title, subtitle, children }: { title: string; subtitle: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="relative min-h-[100dvh] bg-zinc-50 flex flex-col">
      <header className="flex items-center justify-between h-14 px-4 sm:px-6">
        <Link href="/" className="text-[15px] font-semibold tracking-tight text-zinc-900">
          CleverClassroom
        </Link>
        <ThemeToggle />
      </header>
      <main className="flex-1 flex items-start sm:items-center justify-center px-4 pb-10 pt-4 sm:pt-0">
        <div className="w-full max-w-md">
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900 text-center">{title}</h1>
          <p className="mt-2 text-center text-sm text-zinc-500">{subtitle}</p>
          <div className="mt-6 rounded-2xl border border-zinc-200 bg-white p-5 sm:p-7 shadow-sm">{children}</div>
        </div>
      </main>
    </div>
  );
}

export const authInput =
  "block w-full rounded-xl border border-zinc-200 bg-white px-3.5 py-2.5 text-sm text-zinc-900 outline-none placeholder:text-zinc-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20";
export const authLabel = "block text-sm font-medium text-zinc-700 mb-1.5";
export const authButton =
  "w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60";
