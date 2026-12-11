import Link from "next/link";
import { ArrowRight, Sparkles, ShieldCheck } from "lucide-react";
import { AuthForm } from "@/components/auth-form";
import { BrandMark } from "@/components/brand-mark";
import { TryDemoLink } from "@/components/try-demo-link";

export default function LoginPage() {
  return (
    <main className="auth-page">
      <div className="auth-ambient" />
      <div className="auth-layout">
        <section className="auth-story">
          <span className="auth-story-mark"><BrandMark size={23} /></span>
          <span className="auth-kicker">YOUR TEAM&apos;S SHARED MEMORY</span>
          <h1>Pick up where<br />the conversation left off.</h1>
          <p>Find the decisions, commitments, and context your team has already created.</p>
          <div className="auth-story-points">
            <span><ShieldCheck size={14} /> Your own private workspace</span>
            <span><ShieldCheck size={14} /> Answers grounded in meeting evidence</span>
            <span><ShieldCheck size={14} /> Your account stays yours</span>
          </div>
          <div className="auth-quote"><span>“</span><p>The best follow-up starts with remembering what mattered.</p><small>MEETBRAIN AI</small></div>
        </section>
        <section className="auth-card" aria-labelledby="login-heading">
          <div className="auth-card-heading">
            <span className="auth-card-icon"><Sparkles size={17} /></span>
            <span className="auth-kicker">WELCOME BACK</span>
            <h2 id="login-heading">Sign in to your account</h2>
            <p>Your meetings are right where you left them.</p>
          </div>
          <AuthForm mode="login" />
          <div className="auth-divider"><span>OR</span></div>
          <TryDemoLink className="auth-demo-button">
            Try demo instead
          </TryDemoLink>
          <p className="auth-demo-caption">Explore the workspace without creating an account.</p>
          <Link className="auth-home-link" href="/"><ArrowRight size={12} /> Learn about MeetBrain</Link>
        </section>
      </div>
    </main>
  );
}
