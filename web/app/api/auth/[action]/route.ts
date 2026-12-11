import { NextRequest, NextResponse } from "next/server";
import { apiBaseUrl, authCookieName, demoAppUrl } from "@/lib/auth";

type RouteContext = { params: Promise<{ action: string }> };

function isSameOrigin(request: NextRequest): boolean {
  const origin = request.headers.get("origin");
  return origin === request.nextUrl.origin;
}

function setSessionCookie(response: NextResponse, token: string, expiresAt: string) {
  const maxAge = Math.max(
    0,
    Math.floor((new Date(expiresAt).getTime() - Date.now()) / 1000),
  );
  response.cookies.set(authCookieName, token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge,
  });
}

function clearSessionCookie(response: NextResponse) {
  response.cookies.set(authCookieName, "", {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: 0,
  });
}

function errorResponse(message: string, status: number) {
  return NextResponse.json({ error: message }, { status });
}

async function backendRequest(
  path: string,
  init?: RequestInit,
): Promise<Response | null> {
  try {
    return await fetch(`${apiBaseUrl}${path}`, {
      ...init,
      cache: "no-store",
    });
  } catch {
    return null;
  }
}

export async function GET(request: NextRequest, context: RouteContext) {
  const { action } = await context.params;
  if (action !== "session" && action !== "launch") {
    return errorResponse("Not found", 404);
  }

  const token = request.cookies.get(authCookieName)?.value;
  if (!token) {
    if (action === "session") return NextResponse.json({ user: null });
    return NextResponse.redirect(new URL("/login", request.url));
  }

  if (action === "session") {
    const response = await backendRequest("/api/v1/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response) {
      return errorResponse("Authentication service is unavailable.", 503);
    }
    if (response.status === 401) {
      const result = NextResponse.json({ user: null });
      clearSessionCookie(result);
      return result;
    }
    if (!response.ok) return errorResponse("Could not verify the current session.", 502);
    return NextResponse.json({ user: await response.json() });
  }

  const launchResponse = await backendRequest("/api/v1/auth/launch", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!launchResponse) {
    return errorResponse("Authentication service is unavailable.", 503);
  }
  if (launchResponse.status === 401) {
    const response = NextResponse.redirect(new URL("/login", request.url));
    clearSessionCookie(response);
    return response;
  }
  if (!launchResponse.ok) {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  const { launch_token: launchToken } = await launchResponse.json();
  try {
    const target = new URL(demoAppUrl);
    if (!["http:", "https:"].includes(target.protocol)) {
      throw new Error("Unsupported demo URL protocol");
    }
    target.searchParams.set("launch_token", launchToken);
    return NextResponse.redirect(target);
  } catch {
    return NextResponse.redirect(new URL("/login?error=demo", request.url));
  }
}

export async function POST(request: NextRequest, context: RouteContext) {
  if (!isSameOrigin(request)) return errorResponse("Invalid request origin", 403);

  const { action } = await context.params;
  if (!["signup", "login", "logout"].includes(action)) {
    return errorResponse("Not found", 404);
  }

  const token = request.cookies.get(authCookieName)?.value;
  if (action === "logout") {
    const upstream = token
      ? await backendRequest("/api/v1/auth/logout", {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
        })
      : null;
    if (token && !upstream) {
      return errorResponse("Authentication service is unavailable. Please try again.", 503);
    }
    if (upstream && !upstream.ok && upstream.status !== 401) {
      return errorResponse("Could not sign out. Please try again.", 502);
    }
    const response = NextResponse.json({ success: true });
    clearSessionCookie(response);
    return response;
  }

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return errorResponse("Enter valid form details and try again.", 400);
  }

  const upstream = await backendRequest(`/api/v1/auth/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!upstream) {
    return errorResponse("Authentication service is unavailable. Try again shortly.", 503);
  }

  const body = await upstream.json().catch(() => ({}));
  if (!upstream.ok) {
    const detail =
      typeof body.detail === "string"
        ? body.detail
        : "We could not verify those details. Please try again.";
    return errorResponse(detail, upstream.status);
  }

  const response = NextResponse.json({ user: body.user });
  setSessionCookie(response, body.access_token, body.expires_at);
  return response;
}
