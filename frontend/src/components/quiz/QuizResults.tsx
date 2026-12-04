"use client";

import React, { useEffect, useState } from "react";
import { Loader2, X } from "lucide-react";
import { api, apiError } from "@/lib/api";

interface Row {
  student_id: string;
  name: string;
  email: string;
  submitted: boolean;
  score: number | null;
  total: number;
  percentage: number | null;
  submitted_at: string | null;
}

interface Results {
  submitted: number;
  students: number;
  average: number | null;
  results: Row[];
}

/** Teacher view: who took the quiz and how they scored. */
export default function QuizResults({ quizId, title, onClose }: { quizId: string; title: string; onClose: () => void }) {
  const [data, setData] = useState<Results | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get(`/quizzes/${quizId}/results`)
      .then((r) => setData(r.data))
      .catch((e) => setError(apiError(e, "Couldn't load scores.")));
  }, [quizId]);

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/50 sm:p-4" onClick={onClose}>
      <div
        className="w-full sm:max-w-lg max-h-[85dvh] flex flex-col bg-white rounded-t-2xl sm:rounded-2xl border border-zinc-200"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 px-5 py-4 border-b border-zinc-100">
          <div className="min-w-0">
            <h3 className="text-lg font-semibold text-zinc-900 truncate">{title}</h3>
            {data && (
              <p className="text-sm text-zinc-500">
                {data.submitted} of {data.students} submitted
                {data.average !== null ? ` · class average ${data.average}%` : ""}
              </p>
            )}
          </div>
          <button type="button" onClick={onClose} className="p-1.5 text-zinc-400 hover:text-zinc-900" aria-label="Close">
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-3">
          {error ? (
            <p className="text-sm text-red-600 py-4">{error}</p>
          ) : !data ? (
            <p className="text-sm text-zinc-400 py-6 flex items-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin" /> Loading scores...
            </p>
          ) : data.results.length === 0 ? (
            <p className="text-sm text-zinc-400 py-6">No students have joined this class yet.</p>
          ) : (
            <ul className="divide-y divide-zinc-100">
              {data.results.map((r) => (
                <li key={r.student_id} className="flex items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-zinc-900 truncate">{r.name}</p>
                    <p className="text-xs text-zinc-400 truncate">{r.email}</p>
                  </div>
                  {r.submitted ? (
                    <div className="text-right shrink-0">
                      <p className="text-sm font-semibold text-zinc-900">
                        {r.score}/{r.total}
                      </p>
                      <p className="text-xs text-zinc-500">{r.percentage}%</p>
                    </div>
                  ) : (
                    <span className="text-xs text-zinc-400 shrink-0">Not submitted</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
