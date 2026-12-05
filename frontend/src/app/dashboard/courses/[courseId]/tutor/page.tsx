"use client";

import React, { useState, useRef, useEffect } from "react";
import TopNav from "@/components/layout/TopNav";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCourseRole } from "@/lib/useCourseRole";
import { Send, Loader2, Paperclip, X, FileText, Plus, History, Trash2, ChevronLeft } from "lucide-react";
import { api } from "@/lib/api";

import { getAuthUser } from "@/lib/auth";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

type ChatSession = {
  id: string;
  title: string;
  updated_at: string;
  message_count: number;
};

type SourceItem = {
  topic: string;
  title: string;
  url: string;
  type: string;
  citation?: number;
  page?: number | null;
  snippet?: string;
};

export default function CourseTutor() {
  const params = useParams();
  const courseId = params.courseId as string;
  // Only the teacher can attach files here; students study their own files in the Study space.
  const { isTeacher } = useCourseRole(courseId);

  const [studentId, setStudentId] = useState("");
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  // Chat history starts open on wide screens and closed on phones.
  useEffect(() => {
    if (window.innerWidth >= 1024) setIsSidebarOpen(true);
  }, []);
  
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [fetchingSessions, setFetchingSessions] = useState(true);
  
  const scrollRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const auth = getAuthUser();
    if (auth) {
        setStudentId(auth.id);
        fetchSessions(auth.id);
    }
  }, [courseId]);

  const fetchSessions = async (sId: string) => {
    try {
      setFetchingSessions(true);
      const res = await api.get(`/chatbot/sessions?student_id=${sId}&course_id=${courseId}`);
      setSessions(res.data);
    } catch (error) {
      console.error("Error fetching sessions:", error);
    } finally {
      setFetchingSessions(false);
    }
  };

  const loadSession = async (sessionId: string) => {
    try {
      setLoading(true);
      const res = await api.get(`/chatbot/sessions/${sessionId}`);
      setCurrentSessionId(sessionId);
      setMessages(res.data.messages);
      // On mobile, close sidebar after picking
      if (window.innerWidth < 1024) setIsSidebarOpen(false);
    } catch (error) {
      console.error("Error loading session:", error);
    } finally {
      setLoading(false);
    }
  };

  const startNewChat = () => {
    setCurrentSessionId(null);
    setMessages([]);
    setSources([]);
    if (window.innerWidth < 1024) setIsSidebarOpen(false);
  };

  const deleteSession = async (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    if (!confirm("Are you sure you want to delete this conversation?")) return;
    try {
      await api.delete(`/chatbot/sessions/${sessionId}`);
      setSessions(prev => prev.filter(s => s.id !== sessionId));
      if (currentSessionId === sessionId) startNewChat();
    } catch (error) {
      console.error("Error deleting session:", error);
    }
  };

  // Auto-scroll to bottom
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if ((!input.trim() && !selectedFile) || loading || !studentId) return;

    const userMessage = input.trim() || "Please review the attached file.";
    const fileToSend = selectedFile;
    
    setInput("");
    setSelectedFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
    
    const newMessages: ChatMessage[] = [...messages, { role: "user", content: fileToSend ? `**${fileToSend.name}**\n\n${userMessage}` : userMessage }];
    setMessages(newMessages);
    setLoading(true);

    try {
      const history = newMessages.slice(-6).map((m) => ({
        role: m.role,
        content: m.content,
      }));

      let answer = "";
      let newSources = sources;
      let session_id = currentSessionId;

      if (fileToSend) {
        const formData = new FormData();
        formData.append("student_id", studentId);
        formData.append("question", userMessage);
        if (courseId) formData.append("course_id", courseId);
        formData.append("history", JSON.stringify(history));
        if (session_id) formData.append("session_id", session_id);
        formData.append("file", fileToSend);

        const res = await api.post("/chatbot/ask-with-file", formData, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        answer = res.data?.answer;
        newSources = res.data?.sources || [];
        session_id = res.data?.session_id;
      } else {
        const res = await api.post("/chatbot/ask", {
          student_id: studentId,
          question: userMessage,
          course_id: courseId || null,
          history,
          session_id: session_id
        });
        answer = res.data?.answer;
        newSources = res.data?.sources || [];
        session_id = res.data?.session_id;
      }
      
      setCurrentSessionId(session_id);
      setMessages(prev => [...prev, { role: "assistant", content: answer || "I'm sorry, I couldn't generate a response." }]);
      setSources(newSources as SourceItem[]);
      
      // Refresh session list to show updated titles/sessions
      fetchSessions(studentId);
    } catch (e) {
      console.error(e);
      setMessages(prev => [...prev, { role: "assistant", content: "I encountered an error. Please try again later." }]);
    } finally {
      setLoading(false);
    }
  };

  const citedSources = sources.filter((s) => s.citation);
  const suggestions = [
    "Summarise the main topics of this course",
    "Explain the hardest concept from the last lecture",
    "Quiz me with three short questions",
  ];

  return (
    <div className="flex flex-col h-full overflow-hidden bg-white">
      <TopNav title="Tutor" />

      <div className="relative flex flex-1 overflow-hidden">
        {/* Conversation history */}
        {isSidebarOpen && (
          <aside className="absolute lg:static inset-y-0 left-0 z-20 w-64 lg:w-60 shrink-0 border-r border-zinc-200 bg-white flex flex-col shadow-xl lg:shadow-none">
            <div className="p-3">
              <button
                onClick={startNewChat}
                className="w-full flex items-center gap-2 px-3 py-2 text-sm text-zinc-700 border border-zinc-200 rounded-lg hover:bg-zinc-50"
              >
                <Plus className="w-4 h-4" strokeWidth={1.75} /> New chat
              </button>
            </div>
            <div className="flex-1 overflow-y-auto px-2 pb-3 space-y-0.5">
              {fetchingSessions ? (
                <p className="px-3 py-2 text-xs text-zinc-400">Loading…</p>
              ) : sessions.length === 0 ? (
                <p className="px-3 py-2 text-xs text-zinc-400">No chats yet</p>
              ) : (
                sessions.map((s) => (
                  <div
                    key={s.id}
                    onClick={() => loadSession(s.id)}
                    className={`group flex items-center gap-2 px-3 py-2 rounded-lg cursor-pointer text-sm ${
                      currentSessionId === s.id ? "bg-zinc-100 text-zinc-900" : "text-zinc-500 hover:bg-zinc-50 hover:text-zinc-900"
                    }`}
                  >
                    <span className="flex-1 truncate">{s.title}</span>
                    <button
                      onClick={(e) => deleteSession(e, s.id)}
                      className="md:opacity-0 md:group-hover:opacity-100 text-zinc-400 hover:text-red-600"
                      title="Delete chat"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </aside>
        )}

        <main className="flex-1 flex flex-col overflow-hidden relative">
          <button
            onClick={() => setIsSidebarOpen(!isSidebarOpen)}
            className="absolute left-3 top-3 z-10 p-1.5 text-zinc-400 hover:text-zinc-900 rounded-md hover:bg-zinc-100"
            title={isSidebarOpen ? "Hide chats" : "Show chats"}
          >
            {isSidebarOpen ? <ChevronLeft className="w-4 h-4" /> : <History className="w-4 h-4" />}
          </button>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto" ref={scrollRef}>
            <div className="max-w-3xl mx-auto px-4 sm:px-6 pt-12 pb-8 sm:py-10 space-y-8">
              {messages.length === 0 && !loading && (
                <div className="pt-16 text-center">
                  <h2 className="text-xl font-medium text-zinc-900">What do you want to learn?</h2>
                  <p className="mt-2 text-sm text-zinc-500">
                    Answers come from your course materials, with the page they came from.
                  </p>
                  {!isTeacher && (
                    <p className="mt-1 text-xs text-zinc-400">
                      Want help with your own file? Open it in{" "}
                      <Link href="/dashboard/study" className="underline hover:text-zinc-700">Study</Link>.
                    </p>
                  )}
                  <div className="mt-8 flex flex-wrap justify-center gap-2">
                    {suggestions.map((q) => (
                      <button
                        key={q}
                        onClick={() => setInput(q)}
                        className="px-3 py-1.5 text-sm text-zinc-600 border border-zinc-200 rounded-full hover:bg-zinc-50"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((msg, i) =>
                msg.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[80%] px-4 py-2.5 rounded-2xl bg-zinc-100 text-sm text-zinc-900 prose prose-sm prose-p:my-0">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                    </div>
                  </div>
                ) : (
                  <div key={i} className="prose prose-sm prose-zinc max-w-none prose-headings:font-medium prose-pre:bg-zinc-900">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                  </div>
                )
              )}

              {loading && (
                <div className="flex items-center gap-2 text-sm text-zinc-400">
                  <Loader2 className="w-4 h-4 animate-spin" /> Thinking…
                </div>
              )}

              {!loading && citedSources.length > 0 && (
                <div className="pt-2">
                  <p className="text-xs text-zinc-400 mb-2">Sources</p>
                  <ol className="space-y-1.5">
                    {citedSources.map((s) => (
                      <li key={`${s.url}-${s.citation}`} className="text-sm">
                        <a href={s.url || undefined} target="_blank" rel="noreferrer" className="group block">
                          <span className="text-zinc-400 mr-2">[{s.citation}]</span>
                          <span className="text-zinc-700 group-hover:underline">{s.title}</span>
                          {s.page ? <span className="text-zinc-400"> · p. {s.page}</span> : null}
                        </a>
                      </li>
                    ))}
                  </ol>
                </div>
              )}
            </div>
          </div>

          {/* Input */}
          <div className="px-3 sm:px-6 pb-4 sm:pb-6 pt-2">
            <form onSubmit={handleSend} className="max-w-3xl mx-auto">
              {selectedFile && (
                <div className="mb-2 inline-flex items-center gap-2 px-3 py-1 text-xs text-zinc-600 bg-zinc-100 rounded-full">
                  <FileText className="w-3.5 h-3.5" />
                  <span className="truncate max-w-[220px]">{selectedFile.name}</span>
                  <button type="button" onClick={() => setSelectedFile(null)} className="text-zinc-400 hover:text-zinc-900">
                    <X className="w-3 h-3" />
                  </button>
                </div>
              )}
              <div className="flex items-center gap-2 px-3 py-2 border border-zinc-200 rounded-xl focus-within:border-zinc-400 bg-white">
                {isTeacher && (
                  <>
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="p-1.5 text-zinc-400 hover:text-zinc-900"
                      title="Attach a file"
                    >
                      <Paperclip className="w-4 h-4" />
                    </button>
                    <input
                      type="file"
                      ref={fileInputRef}
                      onChange={handleFileChange}
                      className="hidden"
                    />
                  </>
                )}
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask about your course…"
                  className="flex-1 py-1.5 text-sm text-zinc-900 placeholder:text-zinc-400 outline-none bg-transparent"
                />
                <button
                  type="submit"
                  disabled={(!input.trim() && !selectedFile) || loading}
                  className="p-2 rounded-lg bg-indigo-600 text-white disabled:bg-zinc-200 disabled:text-zinc-400"
                  title="Send"
                >
                  <Send className="w-4 h-4" />
                </button>
              </div>
            </form>
          </div>
        </main>
      </div>
    </div>
  );
}
