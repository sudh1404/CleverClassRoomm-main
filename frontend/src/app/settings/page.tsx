"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

/** Settings moved inside the dashboard so it has the menu; keep old links working. */
export default function SettingsRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/dashboard/settings");
  }, [router]);
  return null;
}
