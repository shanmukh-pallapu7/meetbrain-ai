"use client";

import { useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { useState } from "react";

export function SignOutButton() {
  const router = useRouter();
  const [error, setError] = useState("");

  async function signOut() {
    setError("");
    try {
      const response = await fetch("/api/auth/logout", { method: "POST" });
      if (!response.ok) {
        setError("Could not sign out. Please retry.");
        return;
      }
      router.replace("/login");
      router.refresh();
    } catch {
      setError("Could not reach MeetBrain. Please retry.");
    }
  }

  return <>
    <button className="member-signout" onClick={signOut} type="button">
      <LogOut size={14} />
      <span>Sign out</span>
    </button>
    {error && <span className="member-signout-error" role="alert">{error}</span>}
  </>;
}
