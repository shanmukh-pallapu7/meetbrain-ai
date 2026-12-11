import { cookies } from "next/headers";

export const authCookieName = "meetbrain_session";
export const apiBaseUrl =
  process.env.MEETBRAIN_API_URL ?? "http://localhost:8000";
export const demoAppUrl =
  process.env.NEXT_PUBLIC_DEMO_URL ?? "http://localhost:8501";

export type AuthUser = {
  id: string;
  name: string;
  email: string;
  organization_id: string;
  is_demo: boolean;
};

export async function getAuthUser(): Promise<AuthUser | null> {
  const token = (await cookies()).get(authCookieName)?.value;
  if (!token) return null;

  const response = await fetch(`${apiBaseUrl}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("Could not verify the MeetBrain session.");
  return (await response.json()) as AuthUser;
}
