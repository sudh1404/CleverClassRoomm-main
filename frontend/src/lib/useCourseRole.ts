"use client";

import { useEffect, useState } from "react";
import { api } from "./api";
import { getAuthUser } from "./auth";

export type CourseRole = "teacher" | "student" | "none";

export interface CourseInfo {
  _id: string;
  title: string;
  description: string;
  teacher_id: string;
  join_code?: string;
  my_role: CourseRole;
}

// One request per class per signed-in user, shared by the sidebar and the page. Keyed by user,
// so switching accounts in the same tab never reuses the previous account's role.
const cache = new Map<string, Promise<CourseInfo | null>>();

export function clearCourseCache(): void {
  cache.clear();
}

export function loadCourse(courseId: string, fresh = false): Promise<CourseInfo | null> {
  const key = `${getAuthUser()?.id || "anon"}:${courseId}`;
  if (fresh || !cache.has(key)) {
    cache.set(
      key,
      api
        .get(`/courses/${courseId}`)
        .then((r) => r.data as CourseInfo)
        .catch(() => {
          cache.delete(key);
          return null;
        }),
    );
  }
  return cache.get(key)!;
}

/** The class, and whether the signed-in user teaches it, is a student in it, or neither.
 *  The backend decides; this only hides buttons the backend would refuse anyway. */
export function useCourseRole(courseId?: string | null) {
  const [course, setCourse] = useState<CourseInfo | null>(null);
  const [loading, setLoading] = useState(!!courseId);

  useEffect(() => {
    if (!courseId) return;
    let alive = true;
    setLoading(true);
    loadCourse(courseId).then((c) => {
      if (!alive) return;
      setCourse(c);
      setLoading(false);
    });
    return () => {
      alive = false;
    };
  }, [courseId]);

  const role: CourseRole = course?.my_role ?? "none";
  return { course, role, isTeacher: role === "teacher", isStudent: role === "student", loading };
}

if (typeof window !== "undefined") window.addEventListener("cc-signed-out", clearCourseCache);
