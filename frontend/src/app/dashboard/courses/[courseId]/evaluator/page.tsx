"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";

/** Grading now lives on the Assignments page; old Evaluator links go there. */
export default function EvaluatorRedirect() {
  const params = useParams();
  const router = useRouter();
  useEffect(() => {
    router.replace(`/dashboard/courses/${params.courseId}/assignments`);
  }, [params.courseId, router]);
  return null;
}
