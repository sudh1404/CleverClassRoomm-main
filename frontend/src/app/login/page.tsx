"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRedirectIfSignedIn } from "@/lib/useRedirectIfSignedIn";
import { api, apiError } from "@/lib/api";
import { saveSession } from "@/lib/auth";
import AuthShell, { authButton, authInput, authLabel } from "@/components/auth/AuthShell";
import GoogleSignIn from "@/components/auth/GoogleSignIn";

export default function Login() {
  const router = useRouter();
  useRedirectIfSignedIn();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("expired")) {
      setNotice("Please sign in again to continue.");
    }
  }, []);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/auth/login", { email, password });
      saveSession(res.data);
      router.replace("/dashboard");
    } catch (err) {
      setError(apiError(err, "Sign-in failed. Please check your email and password."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Welcome back"
      subtitle={
        <>
          New here?{" "}
          <Link href="/signup" className="font-medium text-indigo-600 hover:text-indigo-700">
            Create an account
          </Link>
        </>
      }
    >
      {notice && <p className="mb-4 text-sm text-zinc-700 bg-zinc-50 border border-zinc-200 rounded-lg px-3 py-2">{notice}</p>}
      <div className="mb-5">
        <GoogleSignIn label="signin_with" />
      </div>
      <form className="space-y-4" onSubmit={onSubmit}>
        <div>
          <label htmlFor="email" className={authLabel}>Email</label>
          <input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required className={authInput} placeholder="you@example.com" />
        </div>
        <div>
          <label htmlFor="password" className={authLabel}>Password</label>
          <input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required className={authInput} />
        </div>
        {error && <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}
        <button type="submit" disabled={loading} className={authButton}>
          {loading ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </AuthShell>
  );
}
