"use client";

import React from "react";
import TopNav from "@/components/layout/TopNav";
import CalendarView from "@/components/calendar/CalendarView";

export default function CalendarPage() {
  return (
    <div className="flex flex-col min-h-full bg-gray-50 w-full">
      <TopNav title="" />
      <CalendarView />
    </div>
  );
}
