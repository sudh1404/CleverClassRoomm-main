"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell } from "lucide-react";
import { getAuthUser } from "@/lib/auth";
import { isUrgent, loadReminders, Reminder } from "@/lib/reminders";
import { ReminderRow } from "@/components/reminders/RemindersPanel";

function initialsOf(name?: string, email?: string): string {
  const src = (name || "").trim();
  if (src) return src.split(/\s+/).map((p) => p[0]).join("").slice(0, 2).toUpperCase();
  return (email || "U")[0].toUpperCase();
}

/** Reminders bell and profile button, shared by the phone header and the desktop top bar. */
export default function HeaderActions() {
  const pathname = usePathname();
  const [initials, setInitials] = useState("U");
  const [picture, setPicture] = useState<string | null>(null);
  const [items, setItems] = useState<Reminder[]>([]);
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const user = getAuthUser();
    setInitials(initialsOf(user?.name, user?.email));
    setPicture(user?.picture || null);
    if (user) loadReminders().then(setItems);
  }, [pathname]);

  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent | TouchEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("touchstart", onDown);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("touchstart", onDown);
    };
  }, [open]);

  const urgent = items.filter(isUrgent).length;

  return (
    <div className="flex items-center gap-1.5">
      <div ref={boxRef}>
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="relative w-9 h-9 rounded-full flex items-center justify-center text-zinc-600 hover:bg-zinc-100"
          aria-label={`Reminders${items.length ? ` (${items.length})` : ""}`}
          aria-expanded={open}
        >
          <Bell className="w-[18px] h-[18px]" strokeWidth={1.75} />
          {items.length > 0 && (
            <span
              className={`absolute top-0.5 right-0.5 min-w-[16px] h-4 px-1 rounded-full text-[10px] leading-4 text-center text-white ${
                urgent ? "bg-red-600" : "bg-indigo-600"
              }`}
            >
              {items.length > 9 ? "9+" : items.length}
            </span>
          )}
        </button>
        {open && (
          // Phones: a full-width sheet under the header. Larger screens: a dropdown under the bell.
          <div className="fixed left-3 right-3 top-14 sm:absolute sm:left-auto sm:right-0 sm:top-11 sm:w-[22rem] rounded-2xl border border-zinc-200 bg-white shadow-xl p-2 z-50">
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
        className="w-8 h-8 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center text-xs font-semibold hover:bg-indigo-200 overflow-hidden"
        aria-label="Profile settings"
      >
        {picture ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={picture} alt="" referrerPolicy="no-referrer" className="w-full h-full object-cover" />
        ) : (
          initials
        )}
      </Link>
    </div>
  );
}
