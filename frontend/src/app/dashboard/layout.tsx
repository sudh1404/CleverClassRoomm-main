"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Menu } from "lucide-react";
import Sidebar from "@/components/layout/Sidebar";
import HeaderActions from "@/components/layout/HeaderActions";
import { getAuthUser, needsRoleChoice } from "@/lib/auth";
import RoleChoice from "@/components/auth/RoleChoice";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [mustChoose, setMustChoose] = useState(false);

  useEffect(() => {
    const user = getAuthUser();
    if (!user) {
      router.replace("/login");
      return;
    }
    setMustChoose(needsRoleChoice(user));
    setReady(true);
  }, [router]);

  if (!ready) {
    return (
      <div className="h-screen w-full bg-white flex items-center justify-center text-sm text-zinc-400">
        Checking session...
      </div>
    );
  }

  const auth = getAuthUser();
  const role = auth?.role || "user";
  // Remount the page after the role is chosen so it reloads with the new permissions.
  const pageKey = mustChoose ? "choose" : role;

  return (
    <div className="flex h-[100dvh] bg-white overflow-hidden">
      {mustChoose && <RoleChoice onDone={() => setMustChoose(false)} />}
      <Sidebar role={role as "student" | "teacher" | "user" | "admin"} mobileOpen={menuOpen} onClose={() => setMenuOpen(false)} />
      <div className="flex-1 flex flex-col min-w-0">
        {/* Phone header: menu, name, reminders and profile in one bar */}
        <div className="md:hidden relative flex items-center justify-between h-14 pl-1 pr-3 border-b border-zinc-200 bg-white shrink-0">
          <div className="flex items-center min-w-0">
            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              className="p-2.5 rounded-lg text-zinc-600 hover:bg-zinc-100"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <Link href="/dashboard" className="text-[15px] font-semibold tracking-tight text-zinc-900 truncate">
              CleverClassroom
            </Link>
          </div>
          <HeaderActions />
        </div>
        <div key={pageKey} className="flex-1 flex flex-col min-w-0 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}
