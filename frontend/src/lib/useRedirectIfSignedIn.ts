"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { getAuthUser } from "@/lib/auth";

/** Send people who are already signed in straight to their dashboard. */
export function useRedirectIfSignedIn(to: string = "/dashboard") {
  const router = useRouter();
  useEffect(() => {
    if (getAuthUser()) router.replace(to);
  }, [router, to]);
}
