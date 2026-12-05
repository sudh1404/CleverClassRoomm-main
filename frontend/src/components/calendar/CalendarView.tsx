"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import {
  addMonths,
  eachDayOfInterval,
  endOfMonth,
  endOfWeek,
  format,
  isSameDay,
  isSameMonth,
  parseISO,
  startOfDay,
  startOfMonth,
  startOfWeek,
  subMonths,
} from "date-fns";
import { ArrowLeft, ChevronLeft, ChevronRight, Lock, Plus, Trash2, Users, X, BookOpen } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { getAuthUser, isTeacherAccount } from "@/lib/auth";
import { useCourseRole } from "@/lib/useCourseRole";

interface CalEvent {
  id: string;
  title: string;
  description?: string;
  date: string;
  type: string;
  course_name: string;
  course_id: string;
  visibility: "class" | "personal" | "deadline";
  can_delete: boolean;
}

interface Audience {
  value: string; // "personal" or "class:<courseId>"
  label: string;
}

const TYPE_LABEL: Record<string, string> = {
  general: "General",
  exam: "Exam",
  submission: "Submission",
  holiday: "Holiday",
  assignment_deadline: "Deadline",
};

const TYPE_DOT: Record<string, string> = {
  exam: "bg-red-500",
  holiday: "bg-emerald-500",
  assignment_deadline: "bg-amber-500",
  submission: "bg-amber-500",
  general: "bg-zinc-500",
};

const day = (iso: string) => {
  try {
    return parseISO(iso);
  } catch {
    return new Date(iso);
  }
};

function VisibilityTag({ ev }: { ev: CalEvent }) {
  if (ev.visibility === "personal")
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-zinc-500">
        <Lock className="w-3 h-3" /> Only you
      </span>
    );
  if (ev.visibility === "deadline")
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-zinc-500">
        <BookOpen className="w-3 h-3" /> Assignment
      </span>
    );
  return (
    <span className="inline-flex items-center gap-1 text-[11px] text-zinc-500">
      <Users className="w-3 h-3" /> Whole class
    </span>
  );
}

export default function CalendarView({ courseId }: { courseId?: string }) {
  const { course, isTeacher } = useCourseRole(courseId);
  const [month, setMonth] = useState(new Date());
  const [selected, setSelected] = useState(new Date());
  const [events, setEvents] = useState<CalEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [taught, setTaught] = useState<{ _id: string; title: string }[]>([]);

  // Add-event form
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [type, setType] = useState("general");
  const [date, setDate] = useState(format(new Date(), "yyyy-MM-dd"));
  const [audience, setAudience] = useState("personal");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/calendar/", { params: courseId ? { course_id: courseId } : {} });
      setEvents(res.data || []);
    } catch (e) {
      setError(apiError(e, "Couldn't load the calendar."));
    } finally {
      setLoading(false);
    }
  }, [courseId]);

  useEffect(() => {
    load();
  }, [load]);

  // On the main calendar a teacher can post to any class they teach.
  useEffect(() => {
    if (courseId) return;
    const user = getAuthUser();
    if (!user || !isTeacherAccount(user)) return;
    api
      .get(`/courses/created-by/${user.id}`)
      .then((r) => setTaught(r.data || []))
      .catch(() => setTaught([]));
  }, [courseId]);

  const audiences: Audience[] = useMemo(() => {
    const list: Audience[] = [{ value: "personal", label: "Only me (a private reminder)" }];
    if (courseId && isTeacher) list.push({ value: `class:${courseId}`, label: `Everyone in ${course?.title || "this class"}` });
    if (!courseId) taught.forEach((c) => list.push({ value: `class:${c._id}`, label: `Everyone in ${c.title}` }));
    return list;
  }, [courseId, isTeacher, course, taught]);

  const openForm = (d: Date) => {
    setSelected(d);
    setDate(format(d, "yyyy-MM-dd"));
    setTitle("");
    setDesc("");
    setType("general");
    setFormError("");
    // Teachers in a class usually post to the class; everyone else adds a private reminder.
    setAudience(courseId && isTeacher ? `class:${courseId}` : "personal");
    setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setFormError("Give the event a title.");
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const when = new Date(`${date}T12:00:00`);
      const isClass = audience.startsWith("class:");
      await api.post("/calendar/", {
        title: title.trim(),
        description: desc.trim() || undefined,
        date: when.toISOString(),
        event_type: type,
        visibility: isClass ? "class" : "personal",
        course_id: isClass ? audience.slice(6) : courseId || undefined,
      });
      setOpen(false);
      setSelected(when);
      setMonth(when);
      await load();
    } catch (err) {
      setFormError(apiError(err, "Couldn't add the event."));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (ev: CalEvent) => {
    if (!window.confirm(`Delete "${ev.title}"?`)) return;
    try {
      await api.delete(`/calendar/${ev.id}`);
      setEvents((prev) => prev.filter((x) => x.id !== ev.id));
    } catch (err) {
      setError(apiError(err, "Couldn't delete the event."));
    }
  };

  const days = eachDayOfInterval({ start: startOfWeek(startOfMonth(month)), end: endOfWeek(endOfMonth(month)) });
  const onDay = (d: Date) => events.filter((ev) => isSameDay(day(ev.date), d));
  const selectedEvents = onDay(selected);
  const upcoming = events.filter((ev) => day(ev.date) >= startOfDay(new Date())).slice(0, 6);

  return (
    <div className="flex-1 w-full max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-10">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
        <div>
          {courseId && (
            <Link href={`/dashboard/courses/${courseId}`} className="inline-flex items-center gap-1.5 text-sm text-zinc-500 hover:text-zinc-900 mb-2">
              <ArrowLeft className="w-4 h-4" /> Back to class
            </Link>
          )}
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
            {courseId ? `${course?.title || "Class"} calendar` : "Calendar"}
          </h1>
          <p className="text-sm text-zinc-500 mt-1">
            {courseId
              ? isTeacher
                ? "Post dates for the whole class, or add reminders only you can see."
                : "Class dates from your teacher. Anything you add is visible only to you."
              : "Dates from all your classes, plus your own reminders."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => openForm(selected)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" /> Add event
          </button>
          <div className="flex items-center rounded-xl border border-zinc-200 bg-white">
            <button type="button" onClick={() => setMonth(subMonths(month, 1))} className="p-2.5 text-zinc-600 hover:text-zinc-900" aria-label="Previous month">
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="min-w-[120px] text-center text-sm font-medium text-zinc-900">{format(month, "MMMM yyyy")}</span>
            <button type="button" onClick={() => setMonth(addMonths(month, 1))} className="p-2.5 text-zinc-600 hover:text-zinc-900" aria-label="Next month">
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {error && <p className="mb-4 text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Month grid */}
        <div className="lg:col-span-2 rounded-2xl border border-zinc-200 bg-white p-2 sm:p-4">
          <div className="grid grid-cols-7 text-center text-[11px] uppercase tracking-wide text-zinc-400 pb-2">
            {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => (
              <div key={d}>{d}</div>
            ))}
          </div>
          <div className="grid grid-cols-7 gap-px bg-zinc-100 rounded-xl overflow-hidden border border-zinc-100">
            {days.map((d) => {
              const list = onDay(d);
              const isSel = isSameDay(d, selected);
              const isToday = isSameDay(d, new Date());
              return (
                <button
                  type="button"
                  key={d.toISOString()}
                  onClick={() => setSelected(d)}
                  onDoubleClick={() => openForm(d)}
                  className={`min-h-[52px] sm:min-h-[96px] bg-white p-1 sm:p-2 text-left align-top transition-colors hover:bg-zinc-50 ${
                    isSel ? "ring-2 ring-inset ring-indigo-500" : ""
                  } ${isSameMonth(d, month) ? "" : "opacity-40"}`}
                >
                  <span
                    className={`inline-flex w-6 h-6 items-center justify-center rounded-md text-xs ${
                      isToday ? "bg-indigo-600 text-white" : "text-zinc-700"
                    }`}
                  >
                    {format(d, "d")}
                  </span>
                  {/* Phones: dots. Larger screens: titles. */}
                  <div className="flex gap-0.5 mt-1 sm:hidden">
                    {list.slice(0, 3).map((ev) => (
                      <span key={ev.id} className={`w-1.5 h-1.5 rounded-full ${TYPE_DOT[ev.type] || TYPE_DOT.general}`} />
                    ))}
                  </div>
                  <div className="hidden sm:block space-y-1 mt-1">
                    {list.slice(0, 2).map((ev) => (
                      <div key={ev.id} className="flex items-center gap-1 text-[11px] leading-tight text-zinc-700 truncate">
                        <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${TYPE_DOT[ev.type] || TYPE_DOT.general}`} />
                        {ev.visibility === "personal" && <Lock className="w-2.5 h-2.5 shrink-0 text-zinc-400" />}
                        <span className="truncate">{ev.title}</span>
                      </div>
                    ))}
                    {list.length > 2 && <div className="text-[10px] text-zinc-400">+{list.length - 2} more</div>}
                  </div>
                </button>
              );
            })}
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 px-1 pt-3 text-[11px] text-zinc-500">
            <span className="inline-flex items-center gap-1"><span className="w-1.5 h-1.5 rounded-full bg-red-500" /> Exam</span>
            <span className="inline-flex items-center gap-1"><span className="w-1.5 h-1.5 rounded-full bg-amber-500" /> Deadline</span>
            <span className="inline-flex items-center gap-1"><span className="w-1.5 h-1.5 rounded-full bg-emerald-500" /> Holiday</span>
            <span className="inline-flex items-center gap-1"><Lock className="w-3 h-3" /> Only you</span>
          </div>
        </div>

        {/* Selected day + upcoming */}
        <div className="space-y-6">
          <section className="rounded-2xl border border-zinc-200 bg-white p-4">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-zinc-900">{format(selected, "EEEE, d MMMM")}</h2>
              <button type="button" onClick={() => openForm(selected)} className="text-xs text-zinc-500 hover:text-zinc-900 inline-flex items-center gap-1">
                <Plus className="w-3.5 h-3.5" /> Add
              </button>
            </div>
            {loading ? (
              <p className="text-sm text-zinc-400">Loading...</p>
            ) : selectedEvents.length === 0 ? (
              <p className="text-sm text-zinc-400">Nothing on this day.</p>
            ) : (
              <ul className="space-y-2">
                {selectedEvents.map((ev) => (
                  <li key={ev.id} className="flex items-start gap-3 rounded-xl border border-zinc-100 p-3">
                    <span className={`mt-1.5 w-2 h-2 rounded-full shrink-0 ${TYPE_DOT[ev.type] || TYPE_DOT.general}`} />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-zinc-900 break-words">{ev.title}</p>
                      <p className="text-xs text-zinc-500 mt-0.5">
                        {TYPE_LABEL[ev.type] || ev.type}
                        {!courseId && ev.course_name ? ` · ${ev.course_name}` : ""}
                      </p>
                      {ev.description && <p className="text-xs text-zinc-500 mt-1 break-words">{ev.description}</p>}
                      <div className="mt-1">
                        <VisibilityTag ev={ev} />
                      </div>
                    </div>
                    {ev.can_delete && (
                      <button type="button" onClick={() => remove(ev)} className="p-1.5 text-zinc-400 hover:text-red-600" aria-label="Delete event">
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-2xl border border-zinc-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-zinc-900 mb-3">Coming up</h2>
            {upcoming.length === 0 ? (
              <p className="text-sm text-zinc-400">No upcoming dates.</p>
            ) : (
              <ul className="space-y-2.5">
                {upcoming.map((ev) => (
                  <li key={ev.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setSelected(day(ev.date));
                        setMonth(day(ev.date));
                      }}
                      className="w-full flex items-center gap-3 text-left"
                    >
                      <span className="w-11 shrink-0 text-center rounded-lg border border-zinc-200 py-1">
                        <span className="block text-[10px] uppercase text-zinc-400">{format(day(ev.date), "MMM")}</span>
                        <span className="block text-sm font-semibold text-zinc-900 leading-tight">{format(day(ev.date), "d")}</span>
                      </span>
                      <span className="min-w-0">
                        <span className="block text-sm text-zinc-900 truncate">{ev.title}</span>
                        <VisibilityTag ev={ev} />
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>

      {/* Add event */}
      <AnimatePresence>
        {open && (
          <div className="fixed inset-0 z-[100] flex items-end sm:items-center justify-center sm:p-4">
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
            <motion.form
              onSubmit={save}
              initial={{ y: 24, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={{ y: 24, opacity: 0 }}
              className="relative w-full sm:max-w-md bg-white rounded-t-2xl sm:rounded-2xl border border-zinc-200 p-5 sm:p-6 space-y-4 max-h-[90dvh] overflow-y-auto"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-semibold text-zinc-900">Add event</h3>
                <button type="button" onClick={() => setOpen(false)} className="p-1.5 text-zinc-400 hover:text-zinc-900" aria-label="Close">
                  <X className="w-5 h-5" />
                </button>
              </div>

              <label className="block">
                <span className="block text-xs text-zinc-500 mb-1">Title</span>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder={isTeacher ? "e.g. Midterm exam" : "e.g. Revise chapter 3"}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
                  autoFocus
                />
              </label>

              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="block text-xs text-zinc-500 mb-1">Date</span>
                  <input
                    type="date"
                    value={date}
                    onChange={(e) => setDate(e.target.value)}
                    required
                    className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
                  />
                </label>
                <label className="block">
                  <span className="block text-xs text-zinc-500 mb-1">Type</span>
                  <select
                    value={type}
                    onChange={(e) => setType(e.target.value)}
                    className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
                  >
                    <option value="general">General</option>
                    <option value="exam">Exam</option>
                    <option value="submission">Submission</option>
                    <option value="holiday">Holiday</option>
                  </select>
                </label>
              </div>

              <fieldset>
                <legend className="block text-xs text-zinc-500 mb-1.5">Who can see this</legend>
                <div className="space-y-2">
                  {audiences.map((a) => (
                    <label
                      key={a.value}
                      className={`flex items-center gap-3 rounded-xl border px-3 py-2.5 text-sm cursor-pointer ${
                        audience === a.value ? "border-indigo-500 bg-indigo-50" : "border-zinc-200"
                      }`}
                    >
                      <input type="radio" name="audience" value={a.value} checked={audience === a.value} onChange={() => setAudience(a.value)} className="accent-indigo-600" />
                      {a.value === "personal" ? <Lock className="w-4 h-4 text-zinc-500" /> : <Users className="w-4 h-4 text-zinc-500" />}
                      <span className="text-zinc-800">{a.label}</span>
                    </label>
                  ))}
                </div>
                {audiences.length === 1 && (
                  <p className="mt-2 text-xs text-zinc-400">Only teachers can post events for a whole class.</p>
                )}
              </fieldset>

              <label className="block">
                <span className="block text-xs text-zinc-500 mb-1">Notes (optional)</span>
                <textarea
                  value={desc}
                  onChange={(e) => setDesc(e.target.value)}
                  rows={2}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500 resize-none"
                />
              </label>

              {formError && <p className="text-sm text-red-600">{formError}</p>}

              <button
                type="submit"
                disabled={saving}
                className="w-full py-3 rounded-xl bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-60"
              >
                {saving ? "Saving..." : audience === "personal" ? "Add reminder" : "Post to class"}
              </button>
            </motion.form>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
