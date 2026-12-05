"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { BookOpen, FileText, Layers, MessageSquareQuote, ScanText, Sparkles, Users } from "lucide-react";
import { useRedirectIfSignedIn } from "@/lib/useRedirectIfSignedIn";
import ThemeToggle from "@/components/ui/ThemeToggle";

const FEATURES = [
  {
    icon: MessageSquareQuote,
    title: "Answers with sources",
    text: "Ask anything about your notes. Every answer cites the page it came from, and one click takes you there.",
  },
  {
    icon: Layers,
    title: "Summaries, flashcards, quizzes",
    text: "Turn a 60-page handout into a section-by-section summary, flashcards and a practice quiz in seconds.",
  },
  {
    icon: ScanText,
    title: "Any document, even scans",
    text: "PDFs, slides, Word, photos of your notebook, Google Docs links. Scanned pages are read with OCR.",
  },
  {
    icon: Users,
    title: "Classrooms",
    text: "Teachers share a class code, upload materials and get AI-generated quizzes and grading.",
  },
];

const STEPS = [
  { n: "1", title: "Add your material", text: "Drop files or paste a link." },
  { n: "2", title: "Ask and practise", text: "Chat, summaries, flashcards and quizzes." },
  { n: "3", title: "Check the source", text: "Every answer points to its page." },
];

/** A small looping demo: a question is asked, the answer appears, and its citation lights up the source line. */
function LiveDemo() {
  const reduce = useReducedMotion();
  const [step, setStep] = useState(reduce ? 4 : 0);

  useEffect(() => {
    if (reduce) return;
    const durations = [900, 1100, 1400, 1300, 2600]; // empty → question → typing → answer → cited → loop
    const t = setTimeout(() => setStep((s) => (s + 1) % 5), durations[step]);
    return () => clearTimeout(t);
  }, [step, reduce]);

  const lines = [72, 94, 88, 60, 96, 82, 90, 54];
  const cited = 4; // the line the answer cites

  return (
    <div className="relative w-full max-w-xl mx-auto">
      <div className="grid grid-cols-5 gap-3 rounded-2xl border border-zinc-200 bg-white p-3 shadow-[0_20px_60px_-30px_rgba(0,0,0,0.35)]">
        {/* Document */}
        <div className="col-span-2 rounded-xl border border-zinc-100 bg-zinc-50/70 p-4">
          <div className="flex items-center gap-2 mb-4">
            <FileText className="w-3.5 h-3.5 text-zinc-400" />
            <span className="text-[11px] text-zinc-400 truncate">notes.pdf · p. 4</span>
          </div>
          <div className="h-2.5 w-3/4 rounded-full bg-zinc-800 mb-4" />
          <div className="space-y-2.5">
            {lines.map((w, i) => (
              <motion.div
                key={i}
                className={`h-1.5 rounded-full transition-colors duration-500 ${
                  i === cited && step >= 4 ? "bg-indigo-500" : "bg-zinc-300"
                }`}
                style={{ width: `${w}%` }}
                animate={{ scaleY: i === cited && step >= 4 ? 1.6 : 1 }}
                transition={{ duration: 0.4 }}
              />
            ))}
          </div>
        </div>

        {/* Chat */}
        <div className="col-span-3 flex flex-col justify-end gap-3 rounded-xl p-3 min-h-[260px]">
          <AnimatePresence>
            {step >= 1 && (
              <motion.div
                key="q"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                className="self-end max-w-[85%] rounded-2xl bg-zinc-100 px-3.5 py-2 text-[13px] text-zinc-900"
              >
                Why do cells need mitochondria?
              </motion.div>
            )}
            {step === 2 && (
              <motion.div key="typing" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex gap-1 px-1">
                {[0, 1, 2].map((i) => (
                  <motion.span
                    key={i}
                    className="w-1.5 h-1.5 rounded-full bg-zinc-400"
                    animate={{ opacity: [0.3, 1, 0.3] }}
                    transition={{ duration: 0.9, repeat: Infinity, delay: i * 0.15 }}
                  />
                ))}
              </motion.div>
            )}
            {step >= 3 && (
              <motion.div
                key="a"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                className="text-[13px] leading-relaxed text-zinc-700"
              >
                Mitochondria turn glucose into ATP, the energy cells use for almost everything
                <span
                  className={`ml-1 inline-block rounded px-1 text-[11px] align-super transition-colors duration-300 ${
                    step >= 4 ? "bg-indigo-600 text-white" : "bg-zinc-100 text-zinc-500"
                  }`}
                >
                  [1]
                </span>
                .
              </motion.div>
            )}
            {step >= 4 && (
              <motion.div
                key="src"
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                className="text-[11px] text-zinc-400"
              >
                [1] notes.pdf · page 4
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}

const fadeUp = {
  hidden: { opacity: 0, y: 16 },
  show: (i: number = 0) => ({ opacity: 1, y: 0, transition: { duration: 0.5, delay: i * 0.08 } }),
};

export default function Home() {
  useRedirectIfSignedIn();

  return (
    <div className="min-h-screen bg-white text-zinc-900 overflow-x-hidden">
      {/* Nav */}
      <header className="sticky top-0 z-40 bg-white/80 backdrop-blur border-b border-zinc-100">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
          <span className="text-[15px] font-semibold tracking-tight">CleverClassroom</span>
          <nav className="flex items-center gap-1 sm:gap-2">
            <ThemeToggle />
            <Link href="/login" className="px-3 py-1.5 text-sm text-zinc-600 hover:text-zinc-900">
              Log in
            </Link>
            <Link href="/signup" className="px-3.5 py-1.5 text-sm rounded-lg bg-indigo-600 text-white hover:bg-indigo-700">
              Get started
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <motion.div
          aria-hidden
          className="pointer-events-none absolute -top-40 left-1/2 h-[520px] w-[820px] -translate-x-1/2 rounded-full"
          style={{ background: "radial-gradient(closest-side, color-mix(in srgb, var(--color-indigo-500) 12%, transparent), transparent)" }}
          animate={{ scale: [1, 1.08, 1] }}
          transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" }}
        />
        <div className="relative max-w-6xl mx-auto px-5 sm:px-6 pt-12 sm:pt-20 pb-12 sm:pb-16 grid lg:grid-cols-2 gap-10 lg:gap-14 items-center">
          <div>
            <motion.div
              variants={fadeUp}
              initial="hidden"
              animate="show"
              className="inline-flex items-center gap-1.5 rounded-full border border-zinc-200 px-3 py-1 text-xs text-zinc-500"
            >
              <Sparkles className="w-3.5 h-3.5" /> AI study companion
            </motion.div>
            <motion.h1
              variants={fadeUp}
              initial="hidden"
              animate="show"
              custom={1}
              className="mt-5 text-4xl sm:text-5xl font-semibold tracking-tight leading-[1.1]"
            >
              Study anything.
              <br />
              <span className="text-zinc-400">Trust every answer.</span>
            </motion.h1>
            <motion.p variants={fadeUp} initial="hidden" animate="show" custom={2} className="mt-5 max-w-md text-[17px] leading-relaxed text-zinc-600">
              Upload your notes, slides or scans and chat with them. Get summaries, flashcards and quizzes, and see the
              exact page behind every answer.
            </motion.p>
            <motion.div variants={fadeUp} initial="hidden" animate="show" custom={3} className="mt-8 flex flex-wrap gap-3">
              <Link href="/signup" className="px-5 py-2.5 text-sm rounded-xl bg-indigo-600 text-white hover:bg-indigo-700">
                Start studying, free
              </Link>
              <Link href="/login" className="px-5 py-2.5 text-sm rounded-xl border border-zinc-200 text-zinc-700 hover:bg-zinc-50">
                I have an account
              </Link>
            </motion.div>
          </div>
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, delay: 0.2 }}>
            <LiveDemo />
          </motion.div>
        </div>
      </section>

      {/* Features */}
      <section className="max-w-6xl mx-auto px-6 py-16">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {FEATURES.map((f, i) => (
            <motion.div
              key={f.title}
              variants={fadeUp}
              initial="hidden"
              whileInView="show"
              viewport={{ once: true, margin: "-60px" }}
              custom={i}
              whileHover={{ y: -4 }}
              className="rounded-2xl border border-zinc-200 p-5 bg-white hover:border-zinc-300 transition-colors"
            >
              <f.icon className="w-5 h-5 text-zinc-700" strokeWidth={1.75} />
              <h3 className="mt-4 text-[15px] font-medium">{f.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-zinc-500">{f.text}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section className="border-y border-zinc-100 bg-zinc-50/60">
        <div className="max-w-6xl mx-auto px-6 py-16">
          <motion.h2 variants={fadeUp} initial="hidden" whileInView="show" viewport={{ once: true }} className="text-2xl font-semibold tracking-tight text-center">
            How it works
          </motion.h2>
          <div className="mt-10 grid sm:grid-cols-3 gap-8">
            {STEPS.map((s, i) => (
              <motion.div key={s.n} variants={fadeUp} initial="hidden" whileInView="show" viewport={{ once: true }} custom={i} className="text-center">
                <div className="mx-auto w-9 h-9 rounded-full bg-indigo-600 text-white text-sm flex items-center justify-center">{s.n}</div>
                <h3 className="mt-4 text-[15px] font-medium">{s.title}</h3>
                <p className="mt-1 text-sm text-zinc-500">{s.text}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Final call to action */}
      <section className="max-w-6xl mx-auto px-6 py-20 text-center">
        <BookOpen className="mx-auto w-6 h-6 text-zinc-400" strokeWidth={1.5} />
        <h2 className="mt-4 text-3xl font-semibold tracking-tight">Your next exam, sorted.</h2>
        <p className="mt-3 text-zinc-500">Free to use. Bring any document.</p>
        <Link href="/signup" className="mt-8 inline-block px-6 py-3 text-sm rounded-xl bg-indigo-600 text-white hover:bg-indigo-700">
          Create your account
        </Link>
      </section>

      <footer className="border-t border-zinc-100">
        <div className="max-w-6xl mx-auto px-6 h-14 flex items-center justify-between text-xs text-zinc-400">
          <span>CleverClassroom</span>
          <a href="https://github.com/sudh1404/CleverClassroom" target="_blank" rel="noreferrer" className="hover:text-zinc-700">
            GitHub
          </a>
        </div>
      </footer>
    </div>
  );
}
