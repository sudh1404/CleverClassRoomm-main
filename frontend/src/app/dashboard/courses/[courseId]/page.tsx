"use client";

import React, { useEffect, useState } from "react";
import TopNav from "@/components/layout/TopNav";
import { motion } from "framer-motion";
import { useParams, useRouter } from "next/navigation";
import {
  FileText,
  CheckSquare,
  Bot,
  BookOpen,
  BarChart,
  ArrowRight,
  School,
  Loader2,
  AlertCircle,
  CalendarDays
} from "lucide-react";
import { useCourseRole } from "@/lib/useCourseRole";
import RemindersPanel from "@/components/reminders/RemindersPanel";

interface Course {
  _id: string;
  title: string;
  description: string;
  join_code?: string;
}

export default function CourseStream() {
  const params = useParams();
  const router = useRouter();
  const courseId = params.courseId as string;

  const { course, role, isTeacher, loading } = useCourseRole(courseId);

  const features = [
    {
      title: "Quizzes",
      desc: isTeacher ? "Create quizzes by hand or with AI, and see every student's score." : "Take the quizzes your teacher sets and review your answers.",
      path: `/dashboard/courses/${courseId}/quizzes`,
      icon: CheckSquare,
      color: "bg-emerald-100 text-emerald-600 border-emerald-200",
      hover: "hover:bg-emerald-50 hover:border-emerald-300",
      btn: "bg-emerald-600 hover:bg-emerald-700"
    },
    {
      title: "Assignments",
      desc: isTeacher ? "Set coding and written assignments with due dates." : "Submit your code and written answers before the due date.",
      path: `/dashboard/courses/${courseId}/assignments`,
      icon: FileText,
      color: "bg-blue-100 text-blue-600 border-blue-200",
      hover: "hover:bg-blue-50 hover:border-blue-300",
      btn: "bg-blue-600 hover:bg-blue-700"
    },
    {
      title: "Knowledge Tutor",
      desc: "Get personalized AI help, ask questions, and brainstorm ideas.",
      path: `/dashboard/courses/${courseId}/tutor`,
      icon: Bot,
      color: "bg-purple-100 text-purple-600 border-purple-200",
      hover: "hover:bg-purple-50 hover:border-purple-300",
      btn: "bg-purple-600 hover:bg-purple-700"
    },
    {
      title: "Class Notes",
      desc: isTeacher ? "Upload notes, slides and scans for the class." : "Read the notes, slides and scans your teacher shared.",
      path: `/dashboard/courses/${courseId}/notes`,
      icon: BookOpen,
      color: "bg-amber-100 text-amber-600 border-amber-200",
      hover: "hover:bg-amber-50 hover:border-amber-300",
      btn: "bg-amber-600 hover:bg-amber-700"
    },
    {
      title: "Class Calendar",
      desc: isTeacher ? "Post exams and dates for the whole class, or add your own reminders." : "Class dates and deadlines, plus your own private reminders.",
      path: `/dashboard/courses/${courseId}/calendar`,
      icon: CalendarDays,
      color: "bg-cyan-100 text-cyan-600 border-cyan-200",
      hover: "hover:bg-cyan-50 hover:border-cyan-300",
      btn: "bg-cyan-600 hover:bg-cyan-700"
    },
  ];

  const teacherFeatures = [
    {
      title: "Class standings",
      desc: "View student rankings, total scores, and class-wide performance trends.",
      path: `/dashboard/courses/${courseId}/progress`,
      icon: BarChart,
      color: "bg-rose-100 text-rose-600 border-rose-200",
      hover: "hover:bg-rose-50 hover:border-rose-300",
      btn: "bg-rose-600 hover:bg-rose-700"
    }
  ];

  const displayFeatures = isTeacher ? [...features, ...teacherFeatures] : features;

  return (
    <div className="flex flex-col min-h-full bg-gray-50">
      <TopNav title="" />
      <main className="flex-1 p-4 sm:p-8 max-w-6xl mx-auto w-full">
        {!loading && role === "none" ? (
          <div className="py-20 text-center">
            <AlertCircle className="w-8 h-8 mx-auto text-gray-400" />
            <p className="mt-3 font-semibold text-gray-800">You&apos;re not in this class</p>
            <p className="mt-1 text-sm text-gray-500">Ask the teacher for the class code and join it from your home page.</p>
            <button onClick={() => router.push("/dashboard")} className="mt-5 px-4 py-2 text-sm rounded-xl border border-gray-200 bg-white text-gray-700 hover:bg-gray-50">
              Back to your classes
            </button>
          </div>
        ) : loading ? (
             <div className="flex flex-col items-center justify-center py-20 text-gray-400">
             <Loader2 className="w-8 h-8 animate-spin mb-4 text-blue-500" />
             <p className="font-semibold">Loading classroom workspace...</p>
           </div>
        ) : (
            <>
                {/* Class header: fixed colours so it reads the same in light and dark mode */}
                <motion.div
                   initial={{ opacity: 0, y: 12 }}
                   animate={{ opacity: 1, y: 0 }}
                   className="w-full rounded-2xl p-5 sm:p-8 mb-6 relative overflow-hidden"
                   style={{ background: "linear-gradient(135deg, #4338c4 0%, #2f2c7c 100%)", color: "#ffffff" }}
                >
                    <School className="absolute -right-6 -bottom-8 w-40 h-40 sm:w-56 sm:h-56 rotate-12 pointer-events-none" style={{ opacity: 0.08 }} />
                    <div className="relative">
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium" style={{ background: "rgba(255,255,255,0.14)" }}>
                            <School className="w-3.5 h-3.5"/> {isTeacher ? "You teach this class" : "Classroom"}
                        </span>
                        <h1 className="mt-3 text-2xl sm:text-4xl font-semibold tracking-tight break-words">
                            {course?.title || "Classroom"}
                        </h1>
                        {course?.description && course.description !== "No description" && (
                            <p className="mt-2 text-sm sm:text-base max-w-2xl leading-relaxed" style={{ opacity: 0.85 }}>
                                {course.description}
                            </p>
                        )}
                        {course?.join_code && (
                             <div className="mt-5 inline-flex flex-col rounded-xl px-4 py-2.5" style={{ background: "rgba(0,0,0,0.2)" }}>
                                <span className="text-[10px] uppercase tracking-widest" style={{ opacity: 0.75 }}>Class code · share with students</span>
                                <span className="text-xl sm:text-2xl font-mono font-semibold tracking-widest">{course.join_code}</span>
                             </div>
                        )}
                    </div>
                </motion.div>

                <RemindersPanel courseId={courseId} />

                <h2 className="mb-3 text-sm font-medium text-zinc-500">Class tools</h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                    {displayFeatures.map((feature, idx) => {
                         const Icon = feature.icon;
                         return (
                            <motion.button
                               type="button"
                               key={feature.title}
                               initial={{ opacity: 0, y: 12 }}
                               animate={{ opacity: 1, y: 0 }}
                               transition={{ delay: idx * 0.04 }}
                               onClick={() => router.push(feature.path)}
                               className="text-left bg-white rounded-2xl border border-zinc-200 hover:border-indigo-300 hover:shadow-md transition-all group flex items-start gap-4 p-4 sm:p-5"
                            >
                                <span className="w-10 h-10 shrink-0 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                                    <Icon className="w-5 h-5" strokeWidth={1.75} />
                                </span>
                                <span className="min-w-0 flex-1">
                                    <span className="flex items-center justify-between gap-2">
                                        <span className="text-[15px] font-semibold text-zinc-900">{feature.title}</span>
                                        <ArrowRight className="w-4 h-4 text-zinc-300 group-hover:text-indigo-600 transition-colors" />
                                    </span>
                                    <span className="mt-1 block text-sm text-zinc-500 leading-relaxed">{feature.desc}</span>
                                </span>
                            </motion.button>
                         );
                    })}
                </div>
            </>
        )}
      </main>
    </div>
  );
}
