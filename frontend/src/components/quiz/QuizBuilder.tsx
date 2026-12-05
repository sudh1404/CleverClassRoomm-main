"use client";

import React, { useState } from "react";
import { Check, Plus, Trash2, X } from "lucide-react";
import { api, apiError } from "@/lib/api";

interface Draft {
  text: string;
  options: string[];
  correct: number;
  explanation: string;
}

const blank = (): Draft => ({ text: "", options: ["", "", "", ""], correct: 0, explanation: "" });

/** Teachers write their own multiple-choice quiz. */
export default function QuizBuilder({
  courseId,
  onClose,
  onSaved,
}: {
  courseId: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [title, setTitle] = useState("");
  const [questions, setQuestions] = useState<Draft[]>([blank()]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const update = (i: number, patch: Partial<Draft>) =>
    setQuestions((qs) => qs.map((q, n) => (n === i ? { ...q, ...patch } : q)));

  const setOption = (i: number, o: number, value: string) =>
    setQuestions((qs) => qs.map((q, n) => (n === i ? { ...q, options: q.options.map((x, k) => (k === o ? value : x)) } : q)));

  const removeOption = (i: number, o: number) =>
    setQuestions((qs) =>
      qs.map((q, n) => {
        if (n !== i || q.options.length <= 2) return q;
        const options = q.options.filter((_, k) => k !== o);
        const correct = q.correct === o ? 0 : q.correct > o ? q.correct - 1 : q.correct;
        return { ...q, options, correct };
      }),
    );

  const check = (): string => {
    if (!title.trim()) return "Give the quiz a title.";
    for (let i = 0; i < questions.length; i++) {
      const q = questions[i];
      const filled = q.options.filter((o) => o.trim());
      if (!q.text.trim()) return `Question ${i + 1} has no text.`;
      if (filled.length < 2) return `Question ${i + 1} needs at least two options.`;
      if (!q.options[q.correct]?.trim()) return `Mark the correct answer for question ${i + 1}.`;
    }
    return "";
  };

  const save = async () => {
    const problem = check();
    if (problem) {
      setError(problem);
      return;
    }
    setSaving(true);
    setError("");
    try {
      await api.post("/quizzes/", {
        title: title.trim(),
        course_id: courseId,
        questions: questions.map((q) => {
          // Drop empty options and keep the correct answer pointing at the same text.
          const kept = q.options.map((o, k) => ({ o: o.trim(), k })).filter((x) => x.o);
          return {
            text: q.text.trim(),
            options: kept.map((x) => x.o),
            correct_option_index: kept.findIndex((x) => x.k === q.correct),
            explanation: q.explanation.trim() || undefined,
          };
        }),
      });
      onSaved();
    } catch (e) {
      setError(apiError(e, "Couldn't save the quiz."));
    } finally {
      setSaving(false);
    }
  };

  const input = "w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500";

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/50 sm:p-4">
      <div className="relative w-full sm:max-w-2xl max-h-[92dvh] flex flex-col bg-white rounded-t-2xl sm:rounded-2xl border border-zinc-200">
        <div className="flex items-center justify-between px-5 py-4 border-b border-zinc-100">
          <h3 className="text-lg font-semibold text-zinc-900">Create a quiz</h3>
          <button type="button" onClick={onClose} className="p-1.5 text-zinc-400 hover:text-zinc-900" aria-label="Close">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5">
          <label className="block">
            <span className="block text-xs text-zinc-500 mb-1">Quiz title</span>
            <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Week 3: Elasticity" className={input} />
          </label>

          {questions.map((q, i) => (
            <div key={i} className="rounded-2xl border border-zinc-200 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-zinc-500">Question {i + 1}</span>
                {questions.length > 1 && (
                  <button
                    type="button"
                    onClick={() => setQuestions((qs) => qs.filter((_, n) => n !== i))}
                    className="p-1 text-zinc-400 hover:text-red-600"
                    aria-label={`Remove question ${i + 1}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
              <textarea
                value={q.text}
                onChange={(e) => update(i, { text: e.target.value })}
                rows={2}
                placeholder="Type the question"
                className={`${input} resize-none`}
              />
              <p className="text-xs text-zinc-400">Tap the circle next to the correct answer.</p>
              <div className="space-y-2">
                {q.options.map((opt, o) => (
                  <div key={o} className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => update(i, { correct: o })}
                      className={`w-7 h-7 shrink-0 rounded-full border flex items-center justify-center ${
                        q.correct === o ? "bg-emerald-600 border-emerald-600 text-white" : "border-zinc-300 text-transparent"
                      }`}
                      aria-label={`Mark option ${String.fromCharCode(65 + o)} as correct`}
                    >
                      <Check className="w-4 h-4" />
                    </button>
                    <input
                      value={opt}
                      onChange={(e) => setOption(i, o, e.target.value)}
                      placeholder={`Option ${String.fromCharCode(65 + o)}`}
                      className={input}
                    />
                    {q.options.length > 2 && (
                      <button type="button" onClick={() => removeOption(i, o)} className="p-1 text-zinc-300 hover:text-zinc-700" aria-label="Remove option">
                        <X className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
              {q.options.length < 6 && (
                <button
                  type="button"
                  onClick={() => update(i, { options: [...q.options, ""] })}
                  className="text-xs text-zinc-500 hover:text-zinc-900 inline-flex items-center gap-1"
                >
                  <Plus className="w-3.5 h-3.5" /> Add option
                </button>
              )}
              <input
                value={q.explanation}
                onChange={(e) => update(i, { explanation: e.target.value })}
                placeholder="Explanation shown after submitting (optional)"
                className={input}
              />
            </div>
          ))}

          <button
            type="button"
            onClick={() => setQuestions((qs) => [...qs, blank()])}
            className="w-full py-3 rounded-xl border border-dashed border-zinc-300 text-sm text-zinc-600 hover:border-indigo-400 hover:text-zinc-900 inline-flex items-center justify-center gap-2"
          >
            <Plus className="w-4 h-4" /> Add question
          </button>
        </div>

        <div className="px-5 py-4 border-t border-zinc-100 space-y-3">
          {error && <p className="text-sm text-red-600">{error}</p>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="px-4 py-2.5 text-sm text-zinc-600 hover:bg-zinc-100 rounded-xl">
              Cancel
            </button>
            <button
              type="button"
              onClick={save}
              disabled={saving}
              className="px-5 py-2.5 text-sm rounded-xl bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {saving ? "Saving..." : `Publish quiz (${questions.length} question${questions.length === 1 ? "" : "s"})`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
