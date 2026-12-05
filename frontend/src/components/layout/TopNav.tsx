"use client";

import React from "react";
import HeaderActions from "./HeaderActions";

/** Page title bar on tablets and desktops. On phones the dashboard header shows the same actions. */
export default function TopNav({ title }: { title: string }) {
  return (
    <header className="hidden md:flex items-center justify-between h-14 px-6 bg-white border-b border-zinc-200 sticky top-0 z-40 shrink-0">
      <h1 className="text-[15px] font-medium text-zinc-900 truncate">{title}</h1>
      <div className="relative">
        <HeaderActions />
      </div>
    </header>
  );
}
