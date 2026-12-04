"use client";

import React, { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";
import { getThemeChoice, isDarkActive, setThemeChoice } from "@/lib/theme";

/** Sun/moon button. Starts from the device setting; a click picks light or dark and remembers it. */
export default function ThemeToggle({ withLabel = false, className = "" }: { withLabel?: boolean; className?: string }) {
  const [dark, setDark] = useState(false);

  useEffect(() => {
    setDark(isDarkActive());
    // While on "system", follow the device if it changes (e.g. automatic dark mode at night).
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => {
      if (getThemeChoice() === "system") {
        setThemeChoice("system");
        setDark(isDarkActive());
      }
    };
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const toggle = () => {
    setThemeChoice(dark ? "light" : "dark");
    setDark(!dark);
  };

  const Icon = dark ? Sun : Moon;
  const label = dark ? "Light mode" : "Dark mode";
  return (
    <button
      type="button"
      onClick={toggle}
      title={label}
      aria-label={label}
      className={
        withLabel
          ? `flex items-center gap-3 w-full px-3 py-2 rounded-lg text-sm text-zinc-500 hover:text-zinc-900 hover:bg-zinc-50 ${className}`
          : `p-2 rounded-lg text-zinc-500 hover:text-zinc-900 hover:bg-zinc-100 ${className}`
      }
    >
      <Icon className="w-4 h-4" strokeWidth={1.75} />
      {withLabel && <span>{label}</span>}
    </button>
  );
}
