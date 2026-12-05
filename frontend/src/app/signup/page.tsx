"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRedirectIfSignedIn } from "@/lib/useRedirectIfSignedIn";
import ThemeToggle from "@/components/ui/ThemeToggle";
import { api } from "@/lib/api";
import { GraduationCap, School } from "lucide-react";

export default function SignupPage() {
  const router = useRouter();
  useRedirectIfSignedIn();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"student" | "teacher">("student");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      await api.post("/auth/register", {
        name,
        email,
        password,
        role,
      });

      setSuccess("Account created successfully. Redirecting to login...");
      setTimeout(() => {
        router.replace("/login");
      }, 800);
    } catch (err: any) {
      const detail =
        err?.response?.data?.detail || "Signup failed. Please try again.";
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen bg-gray-50 flex flex-col justify-center py-12 sm:px-6 lg:px-8 font-sans">
      <ThemeToggle className="absolute top-4 right-4" />
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <h2 className="mt-6 text-center text-3xl font-bold tracking-tight text-black">
          Create your account
        </h2>
        <p className="mt-2 text-center text-sm text-black">
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-semibold text-blue-600 hover:text-blue-500"
          >
            Sign in
          </Link>
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-8 px-4 shadow sm:rounded-lg sm:px-10">
          <form className="space-y-6" onSubmit={onSubmit}>
            <fieldset>
              <legend className="block text-sm font-medium text-black mb-2">I am joining as</legend>
              <div className="grid grid-cols-2 gap-3" role="radiogroup">
                {([
                  { value: "student", label: "Student", hint: "Join classes with a code, take quizzes, submit work", Icon: GraduationCap },
                  { value: "teacher", label: "Teacher", hint: "Create classes, post notes, set quizzes and grade", Icon: School },
                ] as const).map(({ value, label, hint, Icon }) => {
                  const active = role === value;
                  return (
                    <button
                      key={value}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => setRole(value)}
                      className={`text-left rounded-lg border p-3 transition-colors ${
                        active ? "border-indigo-500 ring-1 ring-indigo-500 bg-indigo-50" : "border-zinc-200 hover:border-zinc-300"
                      }`}
                    >
                      <Icon className="w-4 h-4 text-zinc-700" strokeWidth={1.75} />
                      <span className="mt-2 block text-sm font-medium text-zinc-900">{label}</span>
                      <span className="mt-0.5 block text-xs leading-snug text-zinc-500">{hint}</span>
                    </button>
                  );
                })}
              </div>
            </fieldset>

            <div>
              <label
                htmlFor="name"
                className="block text-sm font-medium text-black"
              >
                Full name
              </label>
              <div className="mt-1">
                <input
                  id="name"
                  name="name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  className="block w-full appearance-none rounded-md border border-gray-300 px-3 py-2 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-blue-500 sm:text-sm"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="email"
                className="block text-sm font-medium text-black"
              >
                Email address
              </label>
              <div className="mt-1">
                <input
                  id="email"
                  name="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  className="block w-full appearance-none rounded-md border border-gray-300 px-3 py-2 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-blue-500 sm:text-sm"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="password"
                className="block text-sm font-medium text-black"
              >
                Password
              </label>
              <div className="mt-1">
                <input
                  id="password"
                  name="password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  minLength={6}
                  required
                  className="block w-full appearance-none rounded-md border border-gray-300 px-3 py-2 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-blue-500 sm:text-sm"
                />
              </div>
            </div>

            {error ? (
              <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2">
                {error}
              </p>
            ) : null}
            {success ? (
              <p className="text-sm text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-md px-3 py-2">
                {success}
              </p>
            ) : null}

            <div>
              <button
                type="submit"
                disabled={loading}
                className="flex w-full justify-center rounded-md border border-transparent bg-blue-600 py-2 px-4 text-sm font-medium text-white shadow-sm hover:bg-blue-700 disabled:bg-blue-300 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
              >
                {loading ? "Creating account..." : `Create ${role} account`}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
