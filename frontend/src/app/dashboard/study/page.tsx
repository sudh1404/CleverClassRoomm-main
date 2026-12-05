"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, FileText, Loader2, Trash2, Upload } from "lucide-react";
import { api } from "@/lib/api";
import { getAuthUser } from "@/lib/auth";
import { countLabel } from "@/lib/docLabels";

type StudyDocItem = {
  id: string;
  title: string;
  filename: string;
  type: string;
  page_count: number;
  status?: "processing" | "ready" | "failed";
  error?: string | null;
  created_at: string;
};

function errorMessage(e: unknown, fallback: string): string {
  const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  return detail || fallback;
}

export default function StudyHome() {
  const router = useRouter();
  const [userId, setUserId] = useState("");
  const [docs, setDocs] = useState<StudyDocItem[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [link, setLink] = useState("");
  const [importing, setImporting] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const auth = getAuthUser();
    if (!auth) return;
    setUserId(auth.id);
    api
      .get(`/study/docs?user_id=${auth.id}`)
      .then((res) => setDocs(res.data))
      .catch(() => setError("Could not load your documents. Is the backend running?"))
      .finally(() => setLoadingDocs(false));
  }, []);

  // While any document is still being prepared, refresh the list every few seconds.
  const processing = docs.some((d) => d.status === "processing");
  useEffect(() => {
    if (!processing || !userId) return;
    const timer = setInterval(() => {
      api.get(`/study/docs?user_id=${userId}`).then((res) => setDocs(res.data)).catch(() => {});
    }, 3000);
    return () => clearInterval(timer);
  }, [processing, userId]);

  const upload = async (fileList: FileList | null | undefined) => {
    const files = Array.from(fileList || []);
    if (files.length === 0 || !userId) return;
    setError("");
    setUploading(true);
    const failed: string[] = [];
    let firstId = "";
    // One at a time, so a big batch doesn't hit the server (or the free API tier) all at once.
    for (const file of files) {
      try {
        const form = new FormData();
        form.append("user_id", userId);
        form.append("file", file);
        const res = await api.post("/study/upload", form, { headers: { "Content-Type": "multipart/form-data" } });
        firstId = firstId || res.data.id;
        setDocs((prev) => [res.data, ...prev]);
      } catch (e) {
        failed.push(`${file.name}: ${errorMessage(e, "upload failed")}`);
      }
    }
    setUploading(false);
    if (inputRef.current) inputRef.current.value = "";
    if (failed.length) setError(failed.join(" · "));
    // A single file opens straight away; several stay here so you can watch them finish.
    else if (files.length === 1 && firstId) router.push(`/dashboard/study/${firstId}`);
  };

  const importLink = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!link.trim() || !userId) return;
    setError("");
    setImporting(true);
    try {
      const res = await api.post("/study/import-url", { user_id: userId, url: link.trim() });
      setDocs((prev) => [res.data, ...prev]);
      setLink("");
    } catch (err) {
      setError(errorMessage(err, "Couldn't import that link."));
    } finally {
      setImporting(false);
    }
  };

  const remove = async (e: React.MouseEvent, id: string) => {
    e.preventDefault();
    if (!confirm("Delete this document and everything generated from it?")) return;
    await api.delete(`/study/docs/${id}?user_id=${userId}`);
    setDocs((prev) => prev.filter((d) => d.id !== id));
  };

  return (
    <div className="min-h-screen bg-white">
      <div className="max-w-3xl mx-auto px-6 pt-24 pb-16">
        <h1 className="text-3xl font-medium tracking-tight text-zinc-900 text-center">What do you want to learn?</h1>
        <p className="mt-3 text-center text-zinc-500">
          Upload any document or paste a link. Chat with it, get a summary, and practise with flashcards and quizzes.
        </p>

        <div
          onClick={() => !uploading && inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            upload(e.dataTransfer.files);
          }}
          className={`mt-10 flex flex-col items-center justify-center gap-2 h-44 rounded-2xl border border-dashed cursor-pointer transition-colors ${
            dragging ? "border-indigo-500 bg-indigo-50" : "border-zinc-300 hover:border-zinc-400 hover:bg-zinc-50/60"
          }`}
        >
          {uploading ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin text-zinc-500" />
              <p className="text-sm text-zinc-500">Uploading…</p>
            </>
          ) : (
            <>
              <Upload className="w-5 h-5 text-zinc-500" strokeWidth={1.75} />
              <p className="text-sm text-zinc-700">Drop files here, or click to upload</p>
              <p className="text-xs text-zinc-400">Any document: PDFs and scans, photos, Word, PowerPoint, Excel, EPUB, web pages, text</p>
            </>
          )}
          <input
            ref={inputRef}
            type="file"
            multiple
            className="hidden"
            onChange={(e) => upload(e.target.files)}
          />
        </div>
        <form onSubmit={importLink} className="mt-3 flex items-center gap-2">
          <input
            value={link}
            onChange={(e) => setLink(e.target.value)}
            placeholder="Or paste a link: Google Docs, Slides, Sheets, Drive, a web page or a file"
            className="flex-1 px-3.5 py-2.5 text-sm border border-zinc-200 rounded-xl outline-none focus:border-zinc-400 placeholder:text-zinc-400"
          />
          <button
            type="submit"
            disabled={!link.trim() || importing}
            className="px-4 py-2.5 text-sm rounded-xl bg-indigo-600 text-white disabled:bg-zinc-200 disabled:text-zinc-400"
          >
            {importing ? "Adding…" : "Add"}
          </button>
        </form>
        {error && <p className="mt-3 text-sm text-red-600 text-center">{error}</p>}

        <div className="mt-14">
          <p className="text-sm text-zinc-400 mb-3">Your documents</p>
          {loadingDocs ? (
            <p className="text-sm text-zinc-400">Loading…</p>
          ) : docs.length === 0 ? (
            <p className="text-sm text-zinc-400">Nothing here yet. Upload something to start.</p>
          ) : (
            <ul className="divide-y divide-zinc-100 border-y border-zinc-100">
              {docs.map((d) => (
                <li key={d.id}>
                  <Link
                    href={`/dashboard/study/${d.id}`}
                    className="group flex items-center gap-3 py-3 px-1 hover:bg-zinc-50/60"
                  >
                    <FileText className="w-4 h-4 text-zinc-400 shrink-0" strokeWidth={1.75} />
                    <span className="flex-1 truncate text-sm text-zinc-900">{d.title}</span>
                    {d.status === "processing" ? (
                      <span className="flex items-center gap-1.5 text-xs text-zinc-400">
                        <Loader2 className="w-3 h-3 animate-spin" /> Processing…
                      </span>
                    ) : d.status === "failed" ? (
                      <span className="flex items-center gap-1.5 text-xs text-red-600" title={d.error || ""}>
                        <AlertCircle className="w-3 h-3" /> Failed
                      </span>
                    ) : (
                      <span className="text-xs text-zinc-400">{countLabel(d.type, d.page_count)}</span>
                    )}
                    <button
                      onClick={(e) => remove(e, d.id)}
                      className="md:opacity-0 md:group-hover:opacity-100 p-1 text-zinc-400 hover:text-red-600"
                      title="Delete"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
