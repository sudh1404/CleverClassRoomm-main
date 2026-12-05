"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ArrowLeft, ChevronLeft, ChevronRight, Loader2, RotateCcw, Send } from "lucide-react";
import { api } from "@/lib/api";
import { getAuthUser } from "@/lib/auth";
import { countLabel } from "@/lib/docLabels";

type Source = { citation: number; page?: number | null; snippet?: string; title?: string };
type Message = { role: "user" | "assistant"; content: string; sources?: Source[] };
type Section = { heading: string; points: string[]; pages: number[] };
type Summary = { title: string; overview: string; sections: Section[]; key_terms: { term: string; definition: string }[] };
type Card = { front: string; back: string; page?: number | null };
type Question = { text: string; options: string[]; correct_option_index: number; explanation: string };
type Doc = {
  id: string;
  status?: "processing" | "ready" | "failed";
  error?: string | null;
  title: string;
  url: string;
  type: string;
  page_count: number;
  summary: Summary | null;
  flashcards: Card[] | null;
  messages: Message[];
};

const TABS = ["Chat", "Summary", "Flashcards", "Quiz"] as const;
type Tab = (typeof TABS)[number];

function errorMessage(e: unknown, fallback: string): string {
  const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  return detail || fallback;
}

/** Turn inline citations like [2] into links the reader can click to jump to that page. */
function linkCitations(text: string): string {
  return text.replace(/\[(\d{1,2})\](?!\()/g, "[[$1]](#cite-$1)");
}

function PageLink({ page, onJump }: { page?: number | null; onJump: (p: number) => void }) {
  if (!page) return null;
  return (
    <button onClick={() => onJump(page)} className="text-xs text-zinc-400 hover:text-zinc-900 underline-offset-2 hover:underline">
      p. {page}
    </button>
  );
}

export default function StudyWorkspace() {
  const { docId } = useParams() as { docId: string };
  const [userId, setUserId] = useState("");
  const [doc, setDoc] = useState<Doc | null>(null);
  const [loadError, setLoadError] = useState("");
  const [tab, setTab] = useState<Tab>("Chat");
  const [mobilePane, setMobilePane] = useState<"doc" | "tools">("tools"); // phones show one pane at a time
  const [jump, setJump] = useState<{ page: number; n: number }>({ page: 1, n: 0 });

  useEffect(() => {
    const auth = getAuthUser();
    if (!auth) return;
    setUserId(auth.id);
    api
      .get(`/study/docs/${docId}?user_id=${auth.id}`)
      .then((res) => setDoc(res.data))
      .catch(() => setLoadError("This document could not be loaded."));
  }, [docId]);

  // While the document is being prepared (OCR, indexing), check again every few seconds.
  const isProcessing = doc?.status === "processing";
  useEffect(() => {
    if (!isProcessing || !userId) return;
    const timer = setInterval(() => {
      api.get(`/study/docs/${docId}?user_id=${userId}`).then((res) => setDoc(res.data)).catch(() => {});
    }, 3000);
    return () => clearInterval(timer);
  }, [isProcessing, userId, docId]);

  // The counter makes repeated clicks on the same page scroll again.
  const jumpTo = (p: number) => {
    setJump((j) => ({ page: p, n: j.n + 1 }));
    setMobilePane("doc"); // on phones, show the page that was cited
  };

  if (loadError) return <div className="p-10 text-sm text-zinc-500">{loadError}</div>;
  if (!doc) return <div className="p-10 text-sm text-zinc-400">Loading…</div>;

  if (doc.status === "processing" || doc.status === "failed") {
    return (
      <div className="h-full min-h-[60vh] flex flex-col items-center justify-center px-6 text-center bg-white">
        {doc.status === "processing" ? (
          <>
            <Loader2 className="w-5 h-5 animate-spin text-zinc-400" />
            <p className="mt-4 text-[15px] text-zinc-900">Preparing “{doc.title}”…</p>
            <p className="mt-1 text-sm text-zinc-500">
              Reading and indexing the document. Scanned pages and photos take longer (a few seconds per page).
            </p>
          </>
        ) : (
          <>
            <p className="text-[15px] text-zinc-900">“{doc.title}” couldn’t be prepared</p>
            <p className="mt-2 max-w-md text-sm text-red-600">{doc.error || "Something went wrong."}</p>
          </>
        )}
        <Link href="/dashboard/study" className="mt-6 text-sm text-zinc-500 hover:text-zinc-900 underline-offset-2 hover:underline">
          Back to your documents
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-white">
      <header className="flex items-center gap-3 h-14 px-4 border-b border-zinc-200 shrink-0">
        <Link href="/dashboard/study" className="p-1.5 rounded-md text-zinc-400 hover:text-zinc-900 hover:bg-zinc-100" title="All documents">
          <ArrowLeft className="w-4 h-4" />
        </Link>
        <h1 className="flex-1 truncate text-[15px] font-medium text-zinc-900">{doc.title}</h1>
        <span className="hidden sm:inline text-xs text-zinc-400">{countLabel(doc.type, doc.page_count)}</span>
        <div className="md:hidden flex rounded-lg border border-zinc-200 p-0.5 text-xs">
          {(["doc", "tools"] as const).map((pane) => (
            <button
              key={pane}
              onClick={() => setMobilePane(pane)}
              className={`px-2.5 py-1 rounded-md ${mobilePane === pane ? "bg-indigo-600 text-white" : "text-zinc-500"}`}
            >
              {pane === "doc" ? "Document" : "Study"}
            </button>
          ))}
        </div>
      </header>

      <div className="flex flex-1 overflow-hidden">
        {/* Document */}
        <section className={`${mobilePane === "doc" ? "block" : "hidden"} md:block flex-1 min-w-0 bg-zinc-50 border-r border-zinc-200`}>
          {doc.type === "pdf" ? (
            <PageViewer doc={doc} userId={userId} jump={jump} />
          ) : (
            <TextViewer doc={doc} userId={userId} jump={jump} />
          )}
        </section>

        {/* Study tools */}
        <section className={`${mobilePane === "tools" ? "flex" : "hidden"} md:flex w-full md:w-[420px] lg:w-[460px] shrink-0 flex-col min-h-0`}>
          <nav className="flex gap-5 px-4 sm:px-5 border-b border-zinc-200 shrink-0 overflow-x-auto">
            {TABS.map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`py-3 text-sm whitespace-nowrap border-b-2 -mb-px transition-colors ${
                  tab === t ? "border-indigo-600 text-indigo-700" : "border-transparent text-zinc-400 hover:text-zinc-700"
                }`}
              >
                {t}
              </button>
            ))}
          </nav>
          <div className="flex-1 overflow-hidden">
            {tab === "Chat" && <ChatTab doc={doc} userId={userId} onJump={jumpTo} />}
            {tab === "Summary" && <SummaryTab doc={doc} userId={userId} onJump={jumpTo} onLoaded={(s) => setDoc({ ...doc, summary: s })} />}
            {tab === "Flashcards" && <FlashcardsTab doc={doc} userId={userId} onJump={jumpTo} onLoaded={(c) => setDoc({ ...doc, flashcards: c })} />}
            {tab === "Quiz" && <QuizTab doc={doc} userId={userId} />}
          </div>
        </section>
      </div>
    </div>
  );
}

function PageViewer({ doc, userId, jump }: { doc: Doc; userId: string; jump: { page: number; n: number } }) {
  const pageRefs = useRef<(HTMLDivElement | null)[]>([]);

  useEffect(() => {
    if (jump.n === 0) return;
    pageRefs.current[jump.page - 1]?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [jump]);

  const pages = Array.from({ length: doc.page_count }, (_, i) => i + 1);
  return (
    <div className="h-full overflow-y-auto px-3 sm:px-8 py-4 sm:py-6 space-y-6">
      {pages.map((n) => (
        <div key={n} ref={(el) => { pageRefs.current[n - 1] = el; }} className="max-w-3xl mx-auto scroll-mt-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={`${api.defaults.baseURL}/study/docs/${doc.id}/pages/${n}?user_id=${userId}`}
            alt={`Page ${n}`}
            loading={n <= 2 ? "eager" : "lazy"}
            className={`w-full bg-white shadow-sm border transition-colors ${
              jump.n > 0 && jump.page === n ? "border-zinc-400" : "border-zinc-200"
            }`}
          />
          <p className="mt-1.5 text-center text-xs text-zinc-400">{n}</p>
        </div>
      ))}
    </div>
  );
}

function TextViewer({ doc, userId, jump }: { doc: Doc; userId: string; jump: { page: number; n: number } }) {
  const [pages, setPages] = useState<{ page: number | null; text: string }[] | null>(null);
  const refs = useRef<Record<number, HTMLDivElement | null>>({});

  useEffect(() => {
    if (!userId) return;
    api
      .get(`/study/docs/${doc.id}/text?user_id=${userId}`)
      .then((res) => setPages(res.data))
      .catch(() => setPages([]));
  }, [doc.id, userId]);

  useEffect(() => {
    if (jump.n === 0) return;
    refs.current[jump.page]?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [jump]);

  if (pages === null) return <div className="p-8 text-sm text-zinc-400">Loading preview…</div>;
  if (pages.length === 0) return <div className="p-8 text-sm text-zinc-400">No preview for this file.</div>;

  const unit = countLabel(doc.type, 1).replace(/^1 /, "");
  return (
    <div className="h-full overflow-y-auto px-3 sm:px-8 py-4 sm:py-6">
      <div className="max-w-3xl mx-auto space-y-6">
        {pages.map((p, i) => (
          <div
            key={i}
            ref={(el) => { if (p.page) refs.current[p.page] = el; }}
            className="bg-white border border-zinc-200 rounded-lg px-4 sm:px-8 py-5 sm:py-7 scroll-mt-4"
          >
            {p.page && unit !== "Document" && (
              <p className="mb-3 text-xs text-zinc-400 capitalize">{unit} {p.page}</p>
            )}
            <div className="whitespace-pre-wrap text-sm leading-relaxed text-zinc-700">{p.text}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ChatTab({ doc, userId, onJump }: { doc: Doc; userId: string; onJump: (p: number) => void }) {
  const [messages, setMessages] = useState<Message[]>(doc.messages || []);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages, loading]);

  const ask = async (question: string) => {
    if (!question.trim() || loading) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: question }]);
    setLoading(true);
    try {
      const res = await api.post(`/study/docs/${doc.id}/chat`, { user_id: userId, question });
      setMessages((m) => [...m, { role: "assistant", content: res.data.answer, sources: res.data.sources }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: errorMessage(e, "Something went wrong. Please try again.") }]);
    } finally {
      setLoading(false);
    }
  };

  const clear = async () => {
    await api.delete(`/study/docs/${doc.id}/chat?user_id=${userId}`);
    setMessages([]);
  };

  const suggestions = ["Give me the main ideas", "Explain the hardest part simply", "What should I memorise?"];

  return (
    <div className="flex flex-col h-full">
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-5 py-6 space-y-6">
        {messages.length === 0 && (
          <div className="pt-10 text-center">
            <p className="text-sm text-zinc-500">Ask anything about this document.</p>
            <div className="mt-5 flex flex-col items-center gap-2">
              {suggestions.map((q) => (
                <button key={q} onClick={() => ask(q)} className="px-3 py-1.5 text-sm text-zinc-600 border border-zinc-200 rounded-full hover:bg-zinc-50">
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="flex justify-end">
              <div className="max-w-[85%] px-3.5 py-2 rounded-2xl bg-zinc-100 text-sm text-zinc-900">{m.content}</div>
            </div>
          ) : (
            <div key={i}>
              <div className="prose prose-sm prose-zinc max-w-none prose-headings:font-medium prose-a:no-underline">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    a: ({ href, children }) => {
                      if (href?.startsWith("#cite-")) {
                        const n = Number(href.slice(6));
                        const src = m.sources?.find((s) => s.citation === n);
                        return (
                          <button
                            onClick={() => src?.page && onJump(src.page)}
                            className="text-indigo-600 hover:text-indigo-800 text-xs align-super font-medium"
                            title={src?.page ? `Go to page ${src.page}` : undefined}
                          >
                            {children}
                          </button>
                        );
                      }
                      return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
                    },
                  }}
                >
                  {linkCitations(m.content)}
                </ReactMarkdown>
              </div>
              {m.sources && m.sources.some((s) => s.page) && (
                <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1">
                  {m.sources.map((s) =>
                    s.page ? (
                      <button key={s.citation} onClick={() => onJump(s.page as number)} className="text-xs text-indigo-600 hover:text-indigo-800">
                        [{s.citation}] p. {s.page}
                      </button>
                    ) : null
                  )}
                </div>
              )}
            </div>
          )
        )}
        {loading && (
          <div className="flex items-center gap-2 text-sm text-zinc-400">
            <Loader2 className="w-4 h-4 animate-spin" /> Reading the document…
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(input);
        }}
        className="p-4 border-t border-zinc-100"
      >
        <div className="flex items-center gap-2 px-3 py-2 border border-zinc-200 rounded-xl focus-within:border-zinc-400">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about this document…"
            className="flex-1 py-1 text-sm outline-none bg-transparent placeholder:text-zinc-400"
          />
          <button type="submit" disabled={!input.trim() || loading} className="p-2 rounded-lg bg-indigo-600 text-white disabled:bg-zinc-200 disabled:text-zinc-400">
            <Send className="w-4 h-4" />
          </button>
        </div>
        {messages.length > 0 && (
          <button type="button" onClick={clear} className="mt-2 text-xs text-zinc-400 hover:text-zinc-700">
            Clear chat
          </button>
        )}
      </form>
    </div>
  );
}

function GenerateButton({ label, loading, onClick }: { label: string; loading: boolean; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      disabled={loading}
      className="inline-flex items-center gap-2 px-4 py-2 text-sm rounded-lg bg-indigo-600 text-white disabled:bg-zinc-300"
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {loading ? "Working…" : label}
    </button>
  );
}

function SummaryTab({ doc, userId, onJump, onLoaded }: { doc: Doc; userId: string; onJump: (p: number) => void; onLoaded: (s: Summary) => void }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const summary = doc.summary;

  const load = async (refresh = false) => {
    setLoading(true);
    setError("");
    try {
      const res = await api.post(`/study/docs/${doc.id}/summary?user_id=${userId}&refresh=${refresh}`);
      onLoaded(res.data);
    } catch (e) {
      setError(errorMessage(e, "Could not summarise right now."));
    } finally {
      setLoading(false);
    }
  };

  if (!summary) {
    return (
      <div className="p-8 text-center">
        <p className="text-sm text-zinc-500 mb-5">A structured summary of the whole document, section by section.</p>
        <GenerateButton label="Summarise" loading={loading} onClick={() => load()} />
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto px-5 py-6">
      <h2 className="text-base font-medium text-zinc-900">{summary.title}</h2>
      <p className="mt-2 text-sm leading-relaxed text-zinc-600">{summary.overview}</p>

      <div className="mt-6 space-y-6">
        {summary.sections.map((s, i) => (
          <div key={i}>
            <div className="flex items-baseline justify-between gap-3">
              <h3 className="text-sm font-medium text-zinc-900">{s.heading}</h3>
              <div className="flex gap-2 shrink-0">
                {s.pages.slice(0, 3).map((p) => (
                  <PageLink key={p} page={p} onJump={onJump} />
                ))}
              </div>
            </div>
            <ul className="mt-2 space-y-1.5 list-disc pl-4 marker:text-zinc-300">
              {s.points.map((pt, j) => (
                <li key={j} className="text-sm text-zinc-600 leading-relaxed">{pt}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {summary.key_terms.length > 0 && (
        <div className="mt-8">
          <h3 className="text-sm font-medium text-zinc-900 mb-2">Key terms</h3>
          <dl className="space-y-2">
            {summary.key_terms.map((k) => (
              <div key={k.term} className="text-sm">
                <dt className="inline font-medium text-zinc-800">{k.term}: </dt>
                <dd className="inline text-zinc-600">{k.definition}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <button onClick={() => load(true)} disabled={loading} className="mt-8 inline-flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-700">
        <RotateCcw className={`w-3 h-3 ${loading ? "animate-spin" : ""}`} /> Regenerate
      </button>
    </div>
  );
}

function FlashcardsTab({ doc, userId, onJump, onLoaded }: { doc: Doc; userId: string; onJump: (p: number) => void; onLoaded: (c: Card[]) => void }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const cards = doc.flashcards || [];

  const load = async (refresh = false) => {
    setLoading(true);
    setError("");
    try {
      const res = await api.post(`/study/docs/${doc.id}/flashcards?user_id=${userId}&count=12&refresh=${refresh}`);
      onLoaded(res.data);
      setIndex(0);
      setFlipped(false);
    } catch (e) {
      setError(errorMessage(e, "Could not make flashcards right now."));
    } finally {
      setLoading(false);
    }
  };

  if (cards.length === 0) {
    return (
      <div className="p-8 text-center">
        <p className="text-sm text-zinc-500 mb-5">Flashcards covering the key ideas of the whole document.</p>
        <GenerateButton label="Make flashcards" loading={loading} onClick={() => load()} />
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </div>
    );
  }

  const card = cards[index];
  const go = (delta: number) => {
    setIndex((i) => (i + delta + cards.length) % cards.length);
    setFlipped(false);
  };

  return (
    <div className="h-full flex flex-col px-5 py-6">
      <button
        onClick={() => setFlipped((f) => !f)}
        className="flex-1 max-h-80 flex flex-col items-center justify-center px-8 text-center rounded-2xl border border-zinc-200 hover:border-zinc-300"
      >
        <span className="text-xs text-zinc-400 mb-4">{flipped ? "Answer" : "Question"}</span>
        <span className={`leading-relaxed ${flipped ? "text-sm text-zinc-700" : "text-base text-zinc-900"}`}>
          {flipped ? card.back : card.front}
        </span>
        {!flipped && <span className="mt-6 text-xs text-zinc-300">Click to reveal</span>}
      </button>

      <div className="mt-4 flex items-center justify-between">
        <button onClick={() => go(-1)} className="p-2 rounded-lg text-zinc-500 hover:bg-zinc-100" title="Previous">
          <ChevronLeft className="w-4 h-4" />
        </button>
        <div className="flex items-center gap-3">
          <span className="text-xs text-zinc-400">
            {index + 1} / {cards.length}
          </span>
          <PageLink page={card.page} onJump={onJump} />
        </div>
        <button onClick={() => go(1)} className="p-2 rounded-lg text-zinc-500 hover:bg-zinc-100" title="Next">
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>

      <button onClick={() => load(true)} disabled={loading} className="mt-6 self-center inline-flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-700">
        <RotateCcw className={`w-3 h-3 ${loading ? "animate-spin" : ""}`} /> New set
      </button>
    </div>
  );
}

function QuizTab({ doc, userId }: { doc: Doc; userId: string }) {
  const [count, setCount] = useState(5);
  const [difficulty, setDifficulty] = useState("medium");
  const [questions, setQuestions] = useState<Question[]>([]);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const start = async () => {
    setLoading(true);
    setError("");
    setAnswers({});
    try {
      const res = await api.post(`/study/docs/${doc.id}/quiz`, { user_id: userId, num_questions: count, difficulty });
      setQuestions(res.data.questions);
    } catch (e) {
      setError(errorMessage(e, "Could not make a quiz right now."));
    } finally {
      setLoading(false);
    }
  };

  const answered = Object.keys(answers).length;
  const correct = questions.filter((q, i) => answers[i] === q.correct_option_index).length;

  return (
    <div className="h-full overflow-y-auto px-5 py-6">
      <div className="flex items-center gap-2">
        <select value={count} onChange={(e) => setCount(Number(e.target.value))} className="px-2 py-1.5 text-sm border border-zinc-200 rounded-lg bg-white">
          {[3, 5, 10].map((n) => (
            <option key={n} value={n}>{n} questions</option>
          ))}
        </select>
        <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="px-2 py-1.5 text-sm border border-zinc-200 rounded-lg bg-white">
          {["easy", "medium", "hard"].map((d) => (
            <option key={d} value={d}>{d[0].toUpperCase() + d.slice(1)}</option>
          ))}
        </select>
        <div className="ml-auto">
          <GenerateButton label={questions.length ? "New quiz" : "Start quiz"} loading={loading} onClick={start} />
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      {questions.length > 0 && (
        <div className="mt-6 space-y-7">
          {questions.map((q, i) => {
            const chosen = answers[i];
            const done = chosen !== undefined;
            return (
              <div key={i}>
                <p className="text-sm text-zinc-900">
                  <span className="text-zinc-400 mr-1.5">{i + 1}.</span>
                  {q.text}
                </p>
                <div className="mt-2.5 space-y-1.5">
                  {q.options.map((opt, j) => {
                    const isRight = j === q.correct_option_index;
                    const style = !done
                      ? "border-zinc-200 hover:border-zinc-400"
                      : isRight
                      ? "border-emerald-500 bg-emerald-50 text-emerald-900"
                      : j === chosen
                      ? "border-red-300 bg-red-50 text-red-800"
                      : "border-zinc-100 text-zinc-400";
                    return (
                      <button
                        key={j}
                        disabled={done}
                        onClick={() => setAnswers((a) => ({ ...a, [i]: j }))}
                        className={`w-full text-left px-3 py-2 text-sm rounded-lg border transition-colors ${style}`}
                      >
                        {opt}
                      </button>
                    );
                  })}
                </div>
                {done && <p className="mt-2 text-xs leading-relaxed text-zinc-500">{q.explanation}</p>}
              </div>
            );
          })}
          {answered === questions.length && (
            <p className="pt-2 text-sm text-zinc-900">
              You got {correct} of {questions.length} right.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
