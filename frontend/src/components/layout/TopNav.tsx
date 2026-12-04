"use client";

import React, { useEffect, useState } from "react";
import { getAuthUser } from "@/lib/auth";

export default function TopNav({ title }: { title: string }) {
  const [initials, setInitials] = useState("U");

  useEffect(() => {
    const user = getAuthUser();
    if (user?.name) {
      setInitials(
        user.name
          .trim()
          .split(" ")
          .map((n: string) => n[0])
          .join("")
          .slice(0, 2)
          .toUpperCase()
      );
    } else if (user?.email) {
      setInitials(user.email[0].toUpperCase());
    }
  }, []);

  return (
    <header className="flex items-center justify-between h-14 px-6 bg-white border-b border-zinc-200 sticky top-0 z-40 shrink-0">
      <h1 className="text-[15px] font-medium text-zinc-900">{title}</h1>
      <div className="w-8 h-8 rounded-full bg-zinc-100 text-zinc-700 flex items-center justify-center text-xs font-medium">
        {initials}
      </div>
    </header>
  );
}
