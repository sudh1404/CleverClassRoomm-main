"use client";

import React from "react";
import { useParams } from "next/navigation";
import TopNav from "@/components/layout/TopNav";
import CalendarView from "@/components/calendar/CalendarView";

export default function ClassCalendarPage() {
  const params = useParams();
  const courseId = params.courseId as string;
  return (
    <div className="flex flex-col min-h-full bg-gray-50 w-full">
      <TopNav title="" />
      <CalendarView courseId={courseId} />
    </div>
  );
}
