"use client";

import { useEffect, useState } from "react";
import { differenceInCalendarDays, format, parseISO } from "date-fns";
import { api } from "./api";
import { getAuthUser } from "./auth";

export interface Reminder {
  kind: "assignment" | "quiz" | "grading" | "event";
  id: string;
  title: string;
  course_id: string;
  course_name: string;
  due: string | null;
  status: "overdue" | "due" | "todo" | "to_grade" | "upcoming";
  detail: string;
  link: string;
}

// Shared for a minute so the bell, the home page and the class page don't each refetch.
const cache = new Map<string, { at: number; data: Promise<Reminder[]> }>();

export function loadReminders(courseId?: string, fresh = false): Promise<Reminder[]> {
  const key = `${getAuthUser()?.id || "anon"}:${courseId || "all"}`;
  const hit = cache.get(key);
  if (!fresh && hit && Date.now() - hit.at < 60_000) return hit.data;
  const data = api
    .get("/reminders/", { params: courseId ? { course_id: courseId } : {} })
    .then((r) => (r.data || []) as Reminder[])
    .catch(() => {
      cache.delete(key);
      return [] as Reminder[];
    });
  cache.set(key, { at: Date.now(), data });
  return data;
}

export function useReminders(courseId?: string) {
  const [items, setItems] = useState<Reminder[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let alive = true;
    loadReminders(courseId).then((r) => {
      if (alive) {
        setItems(r);
        setLoading(false);
      }
    });
    return () => {
      alive = false;
    };
  }, [courseId]);
  return { items, loading };
}

/** "Overdue", "Due today", "Due tomorrow", "Due in 3 days", "Fri 12 Dec". Dates come from the
 *  server in UTC without a zone marker, so they're read as UTC. */
export function whenLabel(r: Reminder): string {
  if (!r.due) return "";
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(r.due) ? r.due : `${r.due}Z`;
  const d = parseISO(iso);
  const days = differenceInCalendarDays(d, new Date());
  const verb = r.kind === "event" ? "" : "Due ";
  if (r.status === "overdue" || days < 0) return r.kind === "event" ? "Earlier today" : `Was due ${format(d, "d MMM")}`;
  if (days === 0) return r.kind === "event" ? "Today" : "Due today";
  if (days === 1) return r.kind === "event" ? "Tomorrow" : "Due tomorrow";
  if (days < 7) return `${verb}${format(d, "EEEE")}`.trim();
  return `${verb}${format(d, "d MMM")}`.trim();
}

export function isUrgent(r: Reminder): boolean {
  if (r.status === "overdue" || r.status === "to_grade") return true;
  if (!r.due) return false;
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(r.due) ? r.due : `${r.due}Z`;
  return differenceInCalendarDays(parseISO(iso), new Date()) <= 2;
}
