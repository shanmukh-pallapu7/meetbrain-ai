import Link from "next/link";
import { redirect } from "next/navigation";
import { ArrowRight, CalendarDays, CheckCheck, FileText, MessageCircle, ShieldCheck, Sparkles } from "lucide-react";
import { getAuthUser } from "@/lib/auth";
import { SignOutButton } from "@/components/sign-out-button";

export default async function WorkspacePage() {
  const user = await getAuthUser();
  if (!user) redirect("/login");

  return (
    <main className="member-page">
      <div className="member-content">
        <div className="member-account member-account-page">
          <span className="member-avatar">{user.name.split(/\s+/).map((part) => part[0]).slice(0, 2).join("").toUpperCase()}</span>
          <span>{user.name}</span>
          <span className="member-email">Signed in as {user.email}</span>
          <SignOutButton />
        </div>
        <span className="auth-kicker">YOUR PRIVATE WORKSPACE</span>
        <h1>Welcome, {user.name.split(/\s+/)[0]}.</h1>
        <p className="member-lede">Your meeting memory is ready when you are.</p>
        <section className="member-launch-card">
          <div className="member-launch-copy">
            <span className="auth-card-icon"><Sparkles size={17} /></span>
            <h2>Open MeetBrain</h2>
            <p>Continue to your workspace to add a transcript, review meeting insights, and ask questions across your meeting history.</p>
            <a className="auth-submit launch-button" href="/api/auth/launch">Open your workspace <ArrowRight size={15} /></a>
            <small><ShieldCheck size={12} /> Secure, one-time sign-in to the MeetBrain app.</small>
          </div>
          <div className="member-preview">
            <div className="member-preview-top"><span><span /> YOUR WORKSPACE</span><Sparkles size={15} /></div>
            <div className="member-preview-title"><FileText size={14} /><span>Meeting intelligence</span><CheckCheck size={14} /></div>
            <div className="member-preview-row"><MessageCircle size={13} /><span>Ask across your meeting history</span></div>
            <div className="member-preview-row"><CalendarDays size={13} /><span>Keep decisions and actions together</span></div>
            <div className="member-preview-shimmer" />
          </div>
        </section>
        <Link className="member-back-link" href="/">Back to MeetBrain AI</Link>
      </div>
    </main>
  );
}
