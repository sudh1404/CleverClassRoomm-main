"use client";

import React from "react";
import Link from "next/link";
import { AlarmClock, BookOpen, CalendarDays, CheckSquare, ClipboardCheck, ChevronRight } from "lucide-react";
import { Reminder, useReminders, whenLabel } from "@/lib/reminders";

const ICON = {
  assignment: BookOpen,
  quiz: CheckSquare,
  grading: ClipboardCheck,
  event: CalendarDays,
};

const TONE: Record<Reminder["status"], string> = {
  overdue: "text-red-600",
  to_grade: "text-amber-600",
  due: "text-zinc-900",
  upcoming: "text-zinc-600",
  todo: "text-zinc-600",
};

export function ReminderRow({ r, showClass, onClick }: { r: Reminder; showClass: boolean; onClick?: () => void }) {
  const Icon = ICON[r.kind] || AlarmClock;
  const when = whenLabel(r);
  return (
    <Link href={r.link || "#"} onClick={onClick} className="flex items-start gap-3 px-3 py-2.5 rounded-xl hover:bg-zinc-50">
      <Icon className={`w-4 h-4 mt-0.5 shrink-0 ${TONE[r.status]}`} strokeWidth={1.75} />
      <span className="min-w-0 flex-1">
        <span className="block text-sm text-zinc-900 truncate">{r.title}</span>
        <span className="block text-xs text-zinc-500 truncate">
          {[when, r.detail, showClass ? r.course_name : ""].filter(Boolean).join(" · ")}
        </span>
      </span>
      <ChevronRight className="w-4 h-4 mt-0.5 text-zinc-300 shrink-0" />
    </Link>
  );
}

/** "Coming up" list for one class (courseId) or for all classes. Hidden when there's nothing. */
export default function RemindersPanel({ courseId, limit = 6 }: { courseId?: string; limit?: number }) {
  const { items, loading } = useReminders(courseId);
  if (loading || items.length === 0) return null;
  const shown = items.slice(0, limit);
  return (
    <section className="mb-8 rounded-2xl border border-zinc-200 bg-white p-2 sm:p-3">
      <div className="flex items-center justify-between px-3 pt-2 pb-1">
        <h2 className="text-sm font-semibold text-zinc-900 flex items-center gap-2">
          <AlarmClock className="w-4 h-4" strokeWidth={1.75} /> Coming up
        </h2>
        {items.length > shown.length && <span className="text-xs text-zinc-400">{items.length - shown.length} more</span>}
      </div>
      <div className="grid sm:grid-cols-2 gap-x-2">
        {shown.map((r) => (
          <ReminderRow key={`${r.kind}-${r.id}`} r={r} showClass={!courseId} />
        ))}
      </div>
    </section>
  );
}
