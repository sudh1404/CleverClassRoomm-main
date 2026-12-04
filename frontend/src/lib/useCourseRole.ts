"use client";

import { useEffect, useState } from "react";
import { api } from "./api";

export type CourseRole = "teacher" | "student" | "none";

export interface CourseInfo {
  _id: string;
  title: string;
  description: string;
  teacher_id: string;
  join_code?: string;
  my_role: CourseRole;
}

// One request per class per page load, shared by the sidebar and the page.
const cache = new Map<string, Promise<CourseInfo | null>>();

export function loadCourse(courseId: string, fresh = false): Promise<CourseInfo | null> {
  if (fresh || !cache.has(courseId)) {
    cache.set(
      courseId,
      api
        .get(`/courses/${courseId}`)
        .then((r) => r.data as CourseInfo)
        .catch(() => {
          cache.delete(courseId);
          return null;
        }),
    );
  }
  return cache.get(courseId)!;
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
