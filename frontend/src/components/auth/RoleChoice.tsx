"use client";

import React, { useState } from "react";
import { GraduationCap, School } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { updateAuthRole } from "@/lib/auth";

/** Accounts made before teacher/student accounts existed choose their type once. */
export default function RoleChoice({ onDone }: { onDone: (role: "teacher" | "student") => void }) {
  const [saving, setSaving] = useState<"" | "teacher" | "student">("");
  const [error, setError] = useState("");

  const choose = async (role: "teacher" | "student") => {
    setSaving(role);
    setError("");
    try {
      await api.post("/auth/role", { role });
      updateAuthRole(role);
      onDone(role);
    } catch (e) {
      setError(apiError(e, "Couldn't save that. Please try again."));
    } finally {
      setSaving("");
    }
  };

  const options = [
    { value: "student" as const, label: "I'm a student", hint: "Join classes with a code, take quizzes and submit work.", Icon: GraduationCap },
    { value: "teacher" as const, label: "I'm a teacher", hint: "Create classes, post notes, set quizzes and grade work.", Icon: School },
  ];

  return (
    <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl bg-white border border-zinc-200 p-6 shadow-xl">
        <h2 className="text-lg font-semibold text-zinc-900">How will you use CleverClassroom?</h2>
        <p className="mt-1 text-sm text-zinc-500">
          Teachers and students now have separate accounts. You only choose once.
        </p>
        <div className="mt-5 space-y-3">
          {options.map(({ value, label, hint, Icon }) => (
            <button
              key={value}
              type="button"
              disabled={!!saving}
              onClick={() => choose(value)}
              className="w-full flex items-start gap-3 text-left rounded-xl border border-zinc-200 p-4 hover:border-indigo-400 transition-colors disabled:opacity-60"
            >
              <Icon className="w-5 h-5 mt-0.5 text-zinc-700 shrink-0" strokeWidth={1.75} />
              <span>
                <span className="block text-sm font-medium text-zinc-900">{saving === value ? "Saving..." : label}</span>
                <span className="block text-xs text-zinc-500 mt-0.5">{hint}</span>
              </span>
            </button>
          ))}
        </div>
        {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
      </div>
    </div>
  );
}
