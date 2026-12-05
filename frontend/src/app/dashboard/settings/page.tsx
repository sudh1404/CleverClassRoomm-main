"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Check, Copy, GraduationCap, LogOut, Monitor, Moon, School, Sun } from "lucide-react";
import TopNav from "@/components/layout/TopNav";
import { api, apiError } from "@/lib/api";
import { AuthUser, clearAuthUser, getAuthUser, isTeacherAccount, saveAuthUser } from "@/lib/auth";
import { getThemeChoice, setThemeChoice, ThemeChoice } from "@/lib/theme";

interface ClassItem {
  _id: string;
  title: string;
  description?: string;
  join_code?: string;
}

const card = "rounded-2xl border border-zinc-200 bg-white p-5 sm:p-6";
const input = "w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500";

export default function SettingsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [name, setName] = useState("");
  const [nameMsg, setNameMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [savingName, setSavingName] = useState(false);

  const [classes, setClasses] = useState<ClassItem[]>([]);
  const [copied, setCopied] = useState("");

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [pwMsg, setPwMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [savingPw, setSavingPw] = useState(false);

  const [theme, setTheme] = useState<ThemeChoice>("system");
  // Google accounts may not have a password yet; they can add one to also sign in with email.
  const [hasPassword, setHasPassword] = useState(true);
  const [usesGoogle, setUsesGoogle] = useState(false);

  const teacher = isTeacherAccount(user);

  useEffect(() => {
    const u = getAuthUser();
    setUser(u);
    setName(u?.name || "");
    setTheme(getThemeChoice());
    if (!u) return;
    // Refresh from the server in case the name changed on another device.
    api
      .get("/auth/me")
      .then((r) => {
        const fresh = { ...u, name: r.data.name, email: r.data.email, role: r.data.role, picture: r.data.picture || null };
        saveAuthUser(fresh);
        setUser(fresh);
        setName(r.data.name || "");
        setHasPassword(r.data.has_password !== false);
        setUsesGoogle(!!r.data.google);
      })
      .catch(() => {});
    const url = isTeacherAccount(u) ? `/courses/created-by/${u.id}` : `/courses/student/${u.id}`;
    api
      .get(url)
      .then((r) => setClasses(r.data || []))
      .catch(() => setClasses([]));
  }, []);

  const saveName = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setSavingName(true);
    setNameMsg(null);
    try {
      const r = await api.patch("/auth/me", { name });
      const fresh = { ...user, name: r.data.name };
      saveAuthUser(fresh);
      setUser(fresh);
      setNameMsg({ ok: true, text: "Name saved." });
    } catch (err) {
      setNameMsg({ ok: false, text: apiError(err, "Couldn't save your name.") });
    } finally {
      setSavingName(false);
    }
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwMsg(null);
    if (next.length < 6) return setPwMsg({ ok: false, text: "Use at least 6 characters for the new password." });
    if (next !== confirm) return setPwMsg({ ok: false, text: "The new passwords don't match." });
    setSavingPw(true);
    try {
      const r = await api.post("/auth/password", { current_password: current, new_password: next });
      setHasPassword(true);
      setCurrent("");
      setNext("");
      setConfirm("");
      setPwMsg({ ok: true, text: r.data?.message || "Password changed." });
    } catch (err) {
      setPwMsg({ ok: false, text: apiError(err, "Couldn't change your password.") });
    } finally {
      setSavingPw(false);
    }
  };

  const leave = async (c: ClassItem) => {
    if (!window.confirm(`Leave ${c.title}? You can join again later with the class code.`)) return;
    try {
      await api.delete(`/courses/${c._id}/leave`);
      setClasses((prev) => prev.filter((x) => x._id !== c._id));
    } catch (err) {
      window.alert(apiError(err, "Couldn't leave the class."));
    }
  };

  const copy = (code: string) => {
    navigator.clipboard?.writeText(code).catch(() => {});
    setCopied(code);
    window.setTimeout(() => setCopied(""), 1500);
  };

  const chooseTheme = (t: ThemeChoice) => {
    setThemeChoice(t);
    setTheme(t);
  };

  const signOut = () => {
    clearAuthUser();
    router.replace("/login");
  };

  const initials = (user?.name || user?.email || "U")
    .trim()
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="flex flex-col min-h-full bg-gray-50">
      <TopNav title="Settings" />
      <main className="flex-1 w-full max-w-2xl mx-auto p-4 sm:p-8 space-y-6">
        {/* Profile */}
        <section className={card}>
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-full bg-indigo-600 text-white flex items-center justify-center text-lg font-medium shrink-0 overflow-hidden">
              {user?.picture ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={user.picture} alt="" referrerPolicy="no-referrer" className="w-full h-full object-cover" />
              ) : (
                initials
              )}
            </div>
            <div className="min-w-0">
              <h1 className="text-lg font-semibold text-zinc-900 truncate">{user?.name || "Your profile"}</h1>
              <p className="text-sm text-zinc-500 truncate">{user?.email}{usesGoogle ? " · Google" : ""}</p>
              <span className="mt-1.5 inline-flex items-center gap-1.5 rounded-full border border-zinc-200 px-2.5 py-0.5 text-xs text-zinc-600">
                {teacher ? <School className="w-3.5 h-3.5" /> : <GraduationCap className="w-3.5 h-3.5" />}
                {teacher ? "Teacher account" : "Student account"}
              </span>
            </div>
          </div>
          <p className="mt-4 text-sm text-zinc-500">
            {teacher
              ? "You can create classes, post notes, set quizzes and assignments, grade work and post class events."
              : "You can join classes with a code, take quizzes, submit assignments, use the tutor and keep private reminders."}
          </p>

          <form onSubmit={saveName} className="mt-5 space-y-3">
            <label className="block">
              <span className="block text-xs text-zinc-500 mb-1">Name {teacher ? "(students see this)" : "(your teacher sees this)"}</span>
              <input value={name} onChange={(e) => setName(e.target.value)} className={input} maxLength={80} />
            </label>
            <label className="block">
              <span className="block text-xs text-zinc-500 mb-1">Email</span>
              <input value={user?.email || ""} readOnly className={`${input} bg-zinc-50 text-zinc-500`} />
            </label>
            <div className="flex items-center gap-3">
              <button
                type="submit"
                disabled={savingName || !name.trim() || name.trim() === (user?.name || "")}
                className="px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-sm hover:bg-indigo-700 disabled:opacity-40"
              >
                {savingName ? "Saving..." : "Save name"}
              </button>
              {nameMsg && <p className={`text-sm ${nameMsg.ok ? "text-emerald-600" : "text-red-600"}`}>{nameMsg.text}</p>}
            </div>
          </form>
        </section>

        {/* Classes */}
        <section className={card}>
          <h2 className="text-base font-semibold text-zinc-900">{teacher ? "Classes you teach" : "Classes you're in"}</h2>
          {classes.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">
              {teacher ? "You haven't created a class yet." : "You haven't joined a class yet."}{" "}
              <Link href={teacher ? "/dashboard?create=true" : "/dashboard?join=true"} className="underline hover:text-zinc-900">
                {teacher ? "Create one" : "Join one"}
              </Link>
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-zinc-100">
              {classes.map((c) => (
                <li key={c._id} className="flex items-center justify-between gap-3 py-3">
                  <Link href={`/dashboard/courses/${c._id}`} className="min-w-0 text-sm font-medium text-zinc-900 hover:underline truncate">
                    {c.title}
                  </Link>
                  {teacher && c.join_code ? (
                    <button
                      type="button"
                      onClick={() => copy(c.join_code!)}
                      className="shrink-0 inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 px-2.5 py-1 font-mono text-xs text-zinc-700 hover:border-indigo-400"
                      title="Copy class code"
                    >
                      {c.join_code} {copied === c.join_code ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                    </button>
                  ) : !teacher ? (
                    <button type="button" onClick={() => leave(c)} className="shrink-0 text-xs text-zinc-500 hover:text-red-600">
                      Leave
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Password */}
        <section className={card}>
          <h2 className="text-base font-semibold text-zinc-900">{hasPassword ? "Password" : "Add a password"}</h2>
          {!hasPassword && (
            <p className="mt-1 text-sm text-zinc-500">You sign in with Google. Add a password if you also want to sign in with your email.</p>
          )}
          <form onSubmit={changePassword} className="mt-3 space-y-3">
            {hasPassword && (
              <input type="password" autoComplete="current-password" placeholder="Current password" value={current} onChange={(e) => setCurrent(e.target.value)} className={input} required />
            )}
            <div className="grid sm:grid-cols-2 gap-3">
              <input type="password" autoComplete="new-password" placeholder="New password" value={next} onChange={(e) => setNext(e.target.value)} className={input} required />
              <input type="password" autoComplete="new-password" placeholder="Repeat new password" value={confirm} onChange={(e) => setConfirm(e.target.value)} className={input} required />
            </div>
            <div className="flex items-center gap-3">
              <button type="submit" disabled={savingPw} className="px-4 py-2.5 rounded-xl border border-zinc-200 text-sm text-zinc-800 hover:border-indigo-400 disabled:opacity-40">
                {savingPw ? "Saving..." : hasPassword ? "Change password" : "Add password"}
              </button>
              {pwMsg && <p className={`text-sm ${pwMsg.ok ? "text-emerald-600" : "text-red-600"}`}>{pwMsg.text}</p>}
            </div>
          </form>
        </section>

        {/* Appearance */}
        <section className={card}>
          <h2 className="text-base font-semibold text-zinc-900">Appearance</h2>
          <div className="mt-3 grid grid-cols-3 gap-2">
            {([
              { v: "light", label: "Light", Icon: Sun },
              { v: "dark", label: "Dark", Icon: Moon },
              { v: "system", label: "Device", Icon: Monitor },
            ] as const).map(({ v, label, Icon }) => (
              <button
                key={v}
                type="button"
                onClick={() => chooseTheme(v)}
                className={`flex flex-col items-center gap-1.5 rounded-xl border py-3 text-sm ${
                  theme === v ? "border-indigo-500 bg-indigo-50 text-indigo-700" : "border-zinc-200 text-zinc-600 hover:border-zinc-400"
                }`}
              >
                <Icon className="w-4 h-4" /> {label}
              </button>
            ))}
          </div>
        </section>

        <button
          type="button"
          onClick={signOut}
          className="w-full inline-flex items-center justify-center gap-2 rounded-2xl border border-zinc-200 bg-white py-3 text-sm text-zinc-700 hover:text-red-600"
        >
          <LogOut className="w-4 h-4" /> Log out
        </button>
      </main>
    </div>
  );
}
