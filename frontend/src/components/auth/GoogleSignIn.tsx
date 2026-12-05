"use client";

import React, { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { GraduationCap, School } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { saveSession } from "@/lib/auth";

/* Google Identity Services (https://accounts.google.com/gsi/client), typed just enough for us. */
interface GoogleId {
  initialize(opts: { client_id: string; callback: (r: { credential: string }) => void; ux_mode?: string; auto_select?: boolean }): void;
  renderButton(el: HTMLElement, opts: Record<string, unknown>): void;
}
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

let clientIdPromise: Promise<string> | null = null;
function googleClientId(): Promise<string> {
  // The backend says whether Google sign-in is set up, so no extra frontend setting is needed.
  clientIdPromise ??= api
    .get("/auth/config")
    .then((r) => String(r.data?.google_client_id || ""))
    .catch(() => {
      clientIdPromise = null;
      return "";
    });
  return clientIdPromise;
}

let scriptPromise: Promise<void> | null = null;
function loadScript(): Promise<void> {
  scriptPromise ??= new Promise((resolve, reject) => {
    if (window.google?.accounts?.id) return resolve();
    const s = document.createElement("script");
    s.src = "https://accounts.google.com/gsi/client";
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => {
      scriptPromise = null;
      reject(new Error("Couldn't load Google sign-in"));
    };
    document.head.appendChild(s);
  });
  return scriptPromise;
}

/**
 * "Continue with Google". On the sign-up page pass the chosen role; on the sign-in page leave it
 * out, and a first-time Google user is asked whether they are a teacher or a student.
 * Renders nothing when the backend has no Google client ID configured.
 */
export default function GoogleSignIn({ role, label = "continue_with" }: { role?: "teacher" | "student"; label?: "signin_with" | "signup_with" | "continue_with" }) {
  const router = useRouter();
  const box = useRef<HTMLDivElement>(null);
  const roleRef = useRef(role);
  roleRef.current = role;
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState<{ credential: string; name: string } | null>(null);

  const finish = async (credential: string, chosen?: "teacher" | "student") => {
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/auth/google", { credential, role: chosen });
      if (res.data?.needs_role) {
        setPending({ credential, name: res.data.name || "" });
        return;
      }
      saveSession(res.data);
      router.replace("/dashboard");
    } catch (e) {
      setError(apiError(e, "Google sign-in didn't work. Please try again."));
      setPending(null);
    } finally {
      setBusy(false);
    }
  };
  const finishRef = useRef(finish);
  finishRef.current = finish;

  useEffect(() => {
    let alive = true;
    (async () => {
      const clientId = await googleClientId();
      if (!clientId || !alive) return;
      setEnabled(true);
      try {
        await loadScript();
      } catch {
        if (alive) setError("Couldn't load Google sign-in. Check your connection.");
        return;
      }
      if (!alive || !box.current || !window.google) return;
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: (r) => finishRef.current(r.credential, roleRef.current),
      });
      window.google.accounts.id.renderButton(box.current, {
        type: "standard",
        theme: "outline",
        size: "large",
        shape: "pill",
        text: label,
        logo_alignment: "center",
        width: Math.min(box.current.offsetWidth || 320, 400),
      });
    })();
    return () => {
      alive = false;
    };
  }, [label]);

  if (!enabled) return null;

  return (
    <div className="space-y-3">
      <div ref={box} className={`w-full flex justify-center min-h-[44px] ${pending ? "hidden" : ""}`} />
      {busy && !pending && <p className="text-center text-xs text-zinc-500">Signing you in...</p>}

      {pending && (
        <div className="rounded-xl border border-zinc-200 p-4">
          <p className="text-sm font-medium text-zinc-900">
            {pending.name ? `Welcome, ${pending.name.split(" ")[0]}! ` : "Welcome! "}How will you use CleverClassroom?
          </p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            {([
              { value: "student", label: "I'm a student", Icon: GraduationCap },
              { value: "teacher", label: "I'm a teacher", Icon: School },
            ] as const).map(({ value, label: text, Icon }) => (
              <button
                key={value}
                type="button"
                disabled={busy}
                onClick={() => finish(pending.credential, value)}
                className="flex flex-col items-center gap-1.5 rounded-xl border border-zinc-200 py-3 text-sm text-zinc-800 hover:border-indigo-400 disabled:opacity-50"
              >
                <Icon className="w-5 h-5 text-indigo-600" strokeWidth={1.75} /> {text}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-zinc-400">You can&apos;t change this later.</p>
        </div>
      )}

      {error && <p className="text-center text-sm text-red-600">{error}</p>}

      {!pending && (
        <div className="flex items-center gap-3 text-xs text-zinc-400">
          <span className="h-px flex-1 bg-zinc-200" /> or with email <span className="h-px flex-1 bg-zinc-200" />
        </div>
      )}
    </div>
  );
}
