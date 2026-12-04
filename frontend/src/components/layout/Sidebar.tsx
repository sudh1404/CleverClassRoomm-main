"use client";

import React, { useEffect } from "react";
import ThemeToggle from "@/components/ui/ThemeToggle";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  ClipboardList,
  CalendarDays,
  PlusCircle,
  KeyRound,
  BookOpen,
  FileText,
  CheckSquare,
  BarChart,
  Settings,
  LogOut,
  ArrowLeft,
  Bot,
  ClipboardCheck,
  Sparkles
} from "lucide-react";
import { clearAuthUser } from "@/lib/auth";
import { useCourseRole } from "@/lib/useCourseRole";

export default function Sidebar({
  role,
  mobileOpen = false,
  onClose,
}: {
  role: "student" | "teacher" | "user" | "admin";
  mobileOpen?: boolean;
  onClose?: () => void;
}) {
  const pathname = usePathname();
  const router = useRouter();

  // Detect if we are inside a course
  const courseMatch = pathname.match(/\/dashboard\/courses\/([^\/]+)/);
  const isCourseContext = !!courseMatch;
  const currCourseId = courseMatch ? courseMatch[1] : null;
  const { isTeacher: teachesCourse, role: courseRole } = useCourseRole(currCourseId);
  const teacherAccount = role === "teacher" || role === "admin";

  // On phones the sidebar is a drawer: close it after navigating.
  useEffect(() => {
    onClose?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);

  const handleLogout = () => {
    clearAuthUser();
    router.replace("/login");
  };

  // Global Context Items
  const globalNavItems = [
    { name: "Home", href: "/dashboard", icon: LayoutDashboard },
    { name: "Study", href: "/dashboard/study", icon: Sparkles },
    { name: "To-do", href: "/dashboard/todo", icon: ClipboardList },
    { name: "Calendar", href: "/dashboard/calendar", icon: CalendarDays },
  ];

  // Course Context Items
  const courseNavItems = [
    {
      name: "Stream",
      href: `/dashboard/courses/${currCourseId}`,
      icon: LayoutDashboard,
    },
    {
      name: "Assignments",
      href: `/dashboard/courses/${currCourseId}/assignments`,
      icon: FileText,
    },
    {
      name: "Quizzes",
      href: `/dashboard/courses/${currCourseId}/quizzes`,
      icon: CheckSquare,
    },
    {
      name: "Tutor",
      href: `/dashboard/courses/${currCourseId}/tutor`,
      icon: Bot,
    },
    {
      name: "Notes",
      href: `/dashboard/courses/${currCourseId}/notes`,
      icon: BookOpen,
    },
    {
      name: "Class standings",
      href: `/dashboard/courses/${currCourseId}/progress`,
      isTeacherOnly: true,
      icon: BarChart,
    },
    {
      name: "Insights",
      href: `/dashboard/courses/${currCourseId}/analysis`,
      icon: Sparkles,
    },
    {
      name: "Calendar",
      href: `/dashboard/courses/${currCourseId}/calendar`,
      icon: CalendarDays,
    },
    {
      name: "Evaluator",
      href: `/dashboard/courses/${currCourseId}/evaluator`,
      isTeacherOnly: true,
      icon: ClipboardCheck,
    },
  ];

  const filteredCourseNavItems = courseNavItems.filter(item => {
    if (item.isTeacherOnly) return teachesCourse;
    return true;
  });

  const activeItems = isCourseContext ? filteredCourseNavItems : globalNavItems;

  const linkClass = (active: boolean) =>
    `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
      active ? "bg-zinc-100 text-zinc-900 font-medium" : "text-zinc-500 hover:text-zinc-900 hover:bg-zinc-50"
    }`;

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 md:hidden"
          style={{ background: "rgba(0,0,0,0.45)" }}
          onClick={onClose}
          aria-hidden
        />
      )}
    <aside
      className={`fixed md:static inset-y-0 left-0 z-50 flex flex-col w-64 md:w-60 h-screen px-3 py-5 overflow-y-auto bg-white border-r border-zinc-200 shrink-0 transition-transform duration-200 md:translate-x-0 ${
        mobileOpen ? "translate-x-0" : "-translate-x-full"
      }`}
    >
      <Link href="/dashboard" className="px-3 mb-8 block">
        <span className="text-[15px] font-semibold tracking-tight text-zinc-900">CleverClassroom</span>
        {(role === "teacher" || role === "student" || role === "admin") && (
          <span className="mt-1 block text-xs text-zinc-400">{teacherAccount ? "Teacher account" : "Student account"}</span>
        )}
      </Link>

      <div className="flex flex-col justify-between flex-1">
        <nav className="space-y-0.5">
          {isCourseContext && (
            <Link href="/dashboard" className="flex items-center gap-2 px-3 py-2 mb-3 text-sm text-zinc-500 hover:text-zinc-900">
              <ArrowLeft className="w-4 h-4" /> All classes
            </Link>
          )}
          {isCourseContext && courseRole !== "none" && (
            <p className="px-3 pb-2 text-xs text-zinc-400">
              {teachesCourse ? "You teach this class" : "You're a student here"}
            </p>
          )}

          {activeItems.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href || (item.href === "/dashboard/study" && pathname.startsWith("/dashboard/study"));
            return (
              <Link key={item.name} href={item.href} className={linkClass(isActive)}>
                <Icon className="w-4 h-4" strokeWidth={1.75} />
                <span>{item.name}</span>
              </Link>
            );
          })}

          {!isCourseContext && (
            <div className="pt-6 space-y-0.5">
              <p className="px-3 pb-1 text-xs text-zinc-400">Classrooms</p>
              {role === "student" && (
                <Link href="/dashboard?join=true" className={linkClass(false)}>
                  <KeyRound className="w-4 h-4" strokeWidth={1.75} /> Join a class
                </Link>
              )}
              {teacherAccount && (
                <Link href="/dashboard?create=true" className={linkClass(false)}>
                  <PlusCircle className="w-4 h-4" strokeWidth={1.75} /> Create a class
                </Link>
              )}
            </div>
          )}
        </nav>

        <div className="pt-6 space-y-0.5 border-t border-zinc-100">
          <ThemeToggle withLabel />
          <Link href="/settings" className={linkClass(pathname === "/settings")}>
            <Settings className="w-4 h-4" strokeWidth={1.75} /> Settings
          </Link>
          <button type="button" onClick={handleLogout} className={`${linkClass(false)} w-full`}>
            <LogOut className="w-4 h-4" strokeWidth={1.75} /> Log out
          </button>
        </div>
      </div>
    </aside>
    </>
  );
}
