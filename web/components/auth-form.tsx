"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, LockKeyhole, Mail, UserRound } from "lucide-react";
import Link from "next/link";

type AuthMode = "login" | "signup";

export function AuthForm({ mode }: { mode: AuthMode }) {
  const router = useRouter();
  const isSignup = mode === "signup";
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (isSignup && password !== confirmPassword) {
      setError("Those passwords don’t match yet.");
      return;
    }
    setSubmitting(true);

    try {
      const response = await fetch(`/api/auth/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...(isSignup ? { name } : {}), email, password }),
      });
      const result = await response.json();
      if (!response.ok) {
        setError(result.error ?? "We couldn’t verify those details. Please try again.");
        return;
      }
      router.push("/workspace");
      router.refresh();
    } catch {
      setError("Could not connect to MeetBrain. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      {isSignup && (
        <label className="auth-field">
          <span>Your name</span>
          <span className="auth-input-wrap">
            <UserRound size={15} aria-hidden="true" />
            <input
              autoComplete="name"
              maxLength={100}
              name="name"
              onChange={(event) => setName(event.target.value)}
              placeholder="How should we address you?"
              required
              value={name}
            />
          </span>
        </label>
      )}
      <label className="auth-field">
        <span>Email address</span>
        <span className="auth-input-wrap">
          <Mail size={15} aria-hidden="true" />
          <input
            autoComplete="email"
            maxLength={254}
            name="email"
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@company.com"
            required
            type="email"
            value={email}
          />
        </span>
      </label>
      <label className="auth-field">
        <span>Password</span>
        <span className="auth-input-wrap">
          <LockKeyhole size={15} aria-hidden="true" />
          <input
            autoComplete={isSignup ? "new-password" : "current-password"}
            maxLength={128}
            minLength={isSignup ? 12 : 1}
            name="password"
            onChange={(event) => setPassword(event.target.value)}
            placeholder={isSignup ? "At least 12 characters" : "Enter your password"}
            required
            type={showPassword ? "text" : "password"}
            value={password}
          />
          <button
            aria-label={showPassword ? "Hide password" : "Show password"}
            className="password-visibility"
            onClick={() => setShowPassword(!showPassword)}
            type="button"
          >
            {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
          </button>
        </span>
        {isSignup && <small className="auth-help">Use 12 or more characters for a stronger password.</small>}
      </label>
        {isSignup && (
          <label className="auth-field">
            <span>Confirm password</span>
            <span className="auth-input-wrap">
              <LockKeyhole size={15} aria-hidden="true" />
              <input
                autoComplete="new-password"
                maxLength={128}
                minLength={12}
                name="confirm-password"
                onChange={(event) => setConfirmPassword(event.target.value)}
                placeholder="Enter your password again"
                required
                type={showPassword ? "text" : "password"}
                value={confirmPassword}
              />
            </span>
          </label>
        )}
      {error && <p className="auth-error" role="alert">{error}</p>}
      <button className="auth-submit" disabled={submitting} type="submit">
        {submitting ? "Please wait…" : isSignup ? "Create your account" : "Sign in"}
        {!submitting && <ArrowRight size={15} />}
      </button>
      <p className="auth-switch">
        {isSignup ? "Already have an account?" : "New to MeetBrain?"}{" "}
        <Link href={isSignup ? "/login" : "/signup"}>
          {isSignup ? "Sign in" : "Create an account"}
        </Link>
      </p>
    </form>
  );
}
