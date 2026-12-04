"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bell } from "lucide-react";
import { getAuthUser } from "@/lib/auth";
import { isUrgent, loadReminders, Reminder } from "@/lib/reminders";
import { ReminderRow } from "@/components/reminders/RemindersPanel";

export default function TopNav({ title }: { title: string }) {
  const [initials, setInitials] = useState("U");
  const [items, setItems] = useState<Reminder[]>([]);
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const user = getAuthUser();
    if (user?.name) {
      setInitials(
        user.name
          .trim()
          .split(/\s+/)
          .map((n: string) => n[0])
          .join("")
          .slice(0, 2)
          .toUpperCase()
      );
    } else if (user?.email) {
      setInitials(user.email[0].toUpperCase());
    }
    if (user) loadReminders().then(setItems);
  }, []);

  // Close the reminders list when clicking elsewhere.
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]);

  const urgent = items.filter(isUrgent).length;

  return (
    <header className="flex items-center justify-between h-14 px-4 sm:px-6 bg-white border-b border-zinc-200 sticky top-0 z-40 shrink-0">
      <h1 className="text-[15px] font-medium text-zinc-900 truncate">{title}</h1>
      <div className="flex items-center gap-2">
        <div className="relative" ref={boxRef}>
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            className="relative w-8 h-8 rounded-full flex items-center justify-center text-zinc-600 hover:bg-zinc-100"
            aria-label={`Reminders${items.length ? ` (${items.length})` : ""}`}
          >
            <Bell className="w-4 h-4" strokeWidth={1.75} />
            {items.length > 0 && (
              <span
                className={`absolute -top-0.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full text-[10px] leading-4 text-center ${
                  urgent ? "bg-red-600 text-white" : "bg-zinc-900 text-white"
                }`}
              >
                {items.length > 9 ? "9+" : items.length}
              </span>
            )}
          </button>
          {open && (
            <div className="absolute right-0 mt-2 w-[min(22rem,calc(100vw-2rem))] rounded-2xl border border-zinc-200 bg-white shadow-xl p-2 z-50">
              <p className="px-3 pt-1 pb-2 text-xs font-medium text-zinc-500">Reminders</p>
              {items.length === 0 ? (
                <p className="px-3 pb-3 text-sm text-zinc-400">You&apos;re all caught up.</p>
              ) : (
                <div className="max-h-[60vh] overflow-y-auto">
                  {items.slice(0, 12).map((r) => (
                    <ReminderRow key={`${r.kind}-${r.id}`} r={r} showClass onClick={() => setOpen(false)} />
                  ))}
                </div>
              )}
              <Link
                href="/dashboard/calendar"
                onClick={() => setOpen(false)}
                className="block mt-1 px-3 py-2 text-xs text-zinc-500 hover:text-zinc-900 border-t border-zinc-100"
              >
                Open calendar
              </Link>
            </div>
          )}
        </div>
        <Link
          href="/dashboard/settings"
          className="w-8 h-8 rounded-full bg-zinc-100 text-zinc-700 flex items-center justify-center text-xs font-medium hover:bg-zinc-200"
          aria-label="Profile settings"
        >
          {initials}
        </Link>
      </div>
    </header>
  );
}
