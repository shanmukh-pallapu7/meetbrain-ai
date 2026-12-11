import { CheckCheck, ShieldCheck, Sparkles } from "lucide-react";
import { AuthForm } from "@/components/auth-form";
import { BrandMark } from "@/components/brand-mark";
import { TryDemoLink } from "@/components/try-demo-link";

export default function SignupPage() {
  return (
    <main className="auth-page">
      <div className="auth-ambient" />
      <div className="auth-layout">
        <section className="auth-story">
          <span className="auth-story-mark"><BrandMark size={23} /></span>
          <span className="auth-kicker">A CLEARER WAY TO WORK</span>
          <h1>Make the next<br />conversation count.</h1>
          <p>Give every decision a home, every action an owner, and every teammate the context to move forward.</p>
          <div className="auth-story-points">
            <span><CheckCheck size={14} /> Structured meeting intelligence</span>
            <span><CheckCheck size={14} /> Searchable organizational memory</span>
            <span><ShieldCheck size={14} /> A private workspace for your account</span>
          </div>
          <div className="auth-quote"><span>“</span><p>Turn conversations into intelligence.</p><small>MEETBRAIN AI</small></div>
        </section>
        <section className="auth-card signup-card" aria-labelledby="signup-heading">
          <div className="auth-card-heading">
            <span className="auth-card-icon"><Sparkles size={17} /></span>
            <span className="auth-kicker">GET STARTED</span>
            <h2 id="signup-heading">Create your account</h2>
            <p>Your workspace starts with one good conversation.</p>
          </div>
          <AuthForm mode="signup" />
          <div className="auth-divider"><span>OR</span></div>
          <TryDemoLink className="auth-demo-button">Try demo instead</TryDemoLink>
          <p className="auth-demo-caption">Take a look around first—no account needed.</p>
        </section>
      </div>
    </main>
  );
}
