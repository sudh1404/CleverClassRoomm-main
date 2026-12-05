"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { GraduationCap, School } from "lucide-react";
import { useRedirectIfSignedIn } from "@/lib/useRedirectIfSignedIn";
import { api, apiError } from "@/lib/api";
import { saveSession } from "@/lib/auth";
import AuthShell, { authButton, authInput, authLabel } from "@/components/auth/AuthShell";
import GoogleSignIn from "@/components/auth/GoogleSignIn";

const ROLES = [
  { value: "student", label: "Student", hint: "Join classes with a code, take quizzes, submit work", Icon: GraduationCap },
  { value: "teacher", label: "Teacher", hint: "Create classes, post notes, set quizzes and grade", Icon: School },
] as const;

export default function SignupPage() {
  const router = useRouter();
  useRedirectIfSignedIn();
  const [role, setRole] = useState<"student" | "teacher">("student");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/auth/register", { name, email, password, role });
      saveSession(res.data);
      router.replace("/dashboard");
    } catch (err) {
      setError(apiError(err, "Sign-up failed. Please try again."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Create your account"
      subtitle={
        <>
          Already have one?{" "}
          <Link href="/login" className="font-medium text-indigo-600 hover:text-indigo-700">
            Sign in
          </Link>
        </>
      }
    >
      <fieldset>
        <legend className={authLabel}>I am joining as</legend>
        <div className="grid grid-cols-2 gap-3" role="radiogroup">
          {ROLES.map(({ value, label, hint, Icon }) => {
            const active = role === value;
            return (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setRole(value)}
                className={`text-left rounded-xl border p-3 transition-colors ${
                  active ? "border-indigo-500 ring-1 ring-indigo-500 bg-indigo-50" : "border-zinc-200 hover:border-zinc-300"
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? "text-indigo-600" : "text-zinc-500"}`} strokeWidth={1.75} />
                <span className="mt-2 block text-sm font-medium text-zinc-900">{label}</span>
                <span className="mt-0.5 block text-xs leading-snug text-zinc-500">{hint}</span>
              </button>
            );
          })}
        </div>
      </fieldset>

      <div className="mt-5 mb-5">
        {/* key: re-render Google's button when the role changes so it signs up with the new choice */}
        <GoogleSignIn key={role} role={role} label="signup_with" />
      </div>

      <form className="space-y-4" onSubmit={onSubmit}>
        <div>
          <label htmlFor="name" className={authLabel}>Full name</label>
          <input id="name" type="text" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} required className={authInput} />
        </div>
        <div>
          <label htmlFor="email" className={authLabel}>Email</label>
          <input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required className={authInput} placeholder="you@example.com" />
        </div>
        <div>
          <label htmlFor="password" className={authLabel}>Password</label>
          <input id="password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={6} required className={authInput} />
          <p className="mt-1 text-xs text-zinc-400">At least 6 characters.</p>
        </div>
        {error && <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}
        <button type="submit" disabled={loading} className={authButton}>
          {loading ? "Creating account..." : `Create ${role} account`}
        </button>
      </form>
    </AuthShell>
  );
}
