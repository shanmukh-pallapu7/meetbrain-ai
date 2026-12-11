"use client";

import {
  Activity,
  ArrowDown,
  ArrowDownRight,
  ArrowRight,
  AudioLines,
  BarChart3,
  BookOpen,
  CalendarDays,
  Check,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Clock3,
  FileText,
  GitBranch,
  Globe2,
  LockKeyhole,
  MessageCircle,
  MoreHorizontal,
  PanelLeft,
  Play,
  Plus,
  Search,
  Send,
  Shield,
  Sparkles,
  Target,
  Users,
  Workflow,
  X,
  Zap,
} from "lucide-react";
import { AnimatePresence, motion } from "framer-motion";
import { useState, type CSSProperties, type ReactNode } from "react";
import { BrandMark } from "@/components/brand-mark";
import { TryDemoLink } from "@/components/try-demo-link";

type DemoTab = "intelligence" | "ask" | "workflow";
type MeetingKey = "sprint" | "launch" | "research";

const meetings: Record<
  MeetingKey,
  {
    title: string;
    date: string;
    participants: string;
    summary: string;
    decision: string;
    question: string;
    task: string;
    owner: string;
    deadline: string;
  }
> = {
  sprint: {
    title: "Engineering Sprint Planning",
    date: "Today, 10:30 AM",
    participants: "Maya, Alex, Jordan + 2",
    summary:
      "The team aligned on the Q3 deployment plan, agreed to freeze the API contract by Thursday, and identified two dependencies that could affect the release timeline.",
    decision:
      "Keep the current REST contract for v1. Revisit GraphQL after the public beta.",
    question: "Can we ship without the migration tool?",
    task: "Finalize API contract and share with the frontend team",
    owner: "Maya Chen",
    deadline: "Thu, Jun 20",
  },
  launch: {
    title: "Product Launch Readiness",
    date: "Yesterday, 2:00 PM",
    participants: "Jordan, Priya, Alex + 3",
    summary:
      "Marketing and product agreed to a phased launch, with the early-access cohort opening first. The support team needs final release notes before the announcement.",
    decision:
      "Open early access to 50 invited teams before the general announcement.",
    question: "Who owns the final support handoff?",
    task: "Prepare release notes for the support team",
    owner: "Priya Patel",
    deadline: "Fri, Jun 21",
  },
  research: {
    title: "Customer Discovery — Platform",
    date: "Mon, Jun 17",
    participants: "Maya, Sam, Priya + 1",
    summary:
      "Customer interviews surfaced a strong need for decision history and reliable ownership. The group will validate the workflows with design partners before expanding scope.",
    decision:
      "Prioritize searchable decision history over adding another summary format.",
    question: "Which design partners can test the first iteration?",
    task: "Schedule follow-up interviews with design partners",
    owner: "Sam Rivera",
    deadline: "Wed, Jun 26",
  },
};

const questions = [
  "What needs to be done before deployment?",
  "Why did we keep the REST API?",
  "Which actions are due this week?",
];

const integrations = [
  { name: "Google Meet", mark: "G", color: "google" },
  { name: "Microsoft Teams", mark: "T", color: "teams" },
  { name: "Zoom", mark: "Z", color: "zoom" },
  { name: "Gmail", mark: "M", color: "gmail" },
  { name: "Calendar", mark: "31", color: "calendar" },
  { name: "Slack", mark: "✳", color: "slack" },
  { name: "Jira", mark: "◆", color: "jira" },
  { name: "Notion", mark: "N", color: "notion" },
];

function Eyebrow({ children }: { children: ReactNode }) {
  return <div className="eyebrow"><span className="eyebrow-dot" />{children}</div>;
}

function SectionHeading({
  eyebrow,
  title,
  description,
  centered = false,
}: {
  eyebrow: string;
  title: ReactNode;
  description?: string;
  centered?: boolean;
}) {
  return (
    <div className={`section-heading${centered ? " centered" : ""}`}>
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2>{title}</h2>
      {description && <p>{description}</p>}
    </div>
  );
}

function DashboardPreview() {
  const [selected, setSelected] = useState<MeetingKey>("sprint");
  const [showCitation, setShowCitation] = useState(false);
  const meeting = meetings[selected];
  return (
    <div className="dashboard-wrap" id="live-demo">
      <div className="dashboard-glow" />
      <div className="dashboard-window">
        <div className="window-topbar">
          <div className="window-controls"><i /><i /><i /></div>
          <div className="window-address"><LockKeyhole size={11} /> app.meetbrain.ai / workspace</div>
          <span className="demo-stamp"><span /> Sample data</span>
        </div>
        <div className="app-shell">
          <aside className="app-sidebar">
            <div className="workspace-switch"><span className="workspace-avatar">N</span><span><b>Northstar Studio</b><small>Product workspace</small></span><ChevronDown size={13} /></div>
            <button className="sidebar-search"><Search size={14} /> Search anything <kbd>⌘ K</kbd></button>
            <div className="side-label">WORKSPACE</div>
            <button className="side-link"><PanelLeft size={15} /> Overview</button>
            <button className="side-link active"><FileText size={15} /> Meetings <span className="side-count">12</span></button>
            <button className="side-link"><CheckCheck size={15} /> Action items <span className="side-badge">4</span></button>
            <button className="side-link"><MessageCircle size={15} /> Ask your meetings</button>
            <div className="side-label meetings-label">RECENT MEETINGS <button aria-label="Add meeting"><Plus size={13} /></button></div>
            {(Object.keys(meetings) as MeetingKey[]).map((key) => (
              <button key={key} className={`recent-meeting${selected === key ? " selected" : ""}`} onClick={() => setSelected(key)}>
                <span className={`meeting-indicator ${key}`} />
                <span>{meetings[key].title}<small>{meetings[key].date.split(",")[0]}</small></span>
              </button>
            ))}
            <div className="sidebar-profile"><span className="profile-avatar">SC</span><span><b>Sarah Chen</b><small>Team workspace</small></span><MoreHorizontal size={15} /></div>
          </aside>
          <main className="app-main">
            <div className="app-breadcrumb"><span>Meetings</span><ChevronRight size={12} /><span>{meeting.title}</span><button aria-label="More meeting actions"><MoreHorizontal size={16} /></button></div>
            <div className="meeting-header">
              <div><div className="meeting-meta"><span className="processed-pill"><Check size={10} /> Processed</span><span>{meeting.date}</span></div><h3>{meeting.title}</h3><div className="attendees"><span className="avatar-stack"><i>MC</i><i>AR</i><i>JT</i></span>{meeting.participants}</div></div>
              <button className="icon-button" aria-label="More options"><MoreHorizontal size={17} /></button>
            </div>
            <div className="summary-card">
              <div className="mini-card-heading"><span className="mini-icon purple"><Sparkles size={13} /></span><b>Meeting summary</b><span className="ai-label">AI GENERATED</span></div>
              <p>{meeting.summary}</p>
            </div>
            <div className="insights-grid">
              <div className="insight-card">
                <div className="mini-card-heading"><span className="mini-icon green"><Target size={13} /></span><b>Key decision</b></div>
                <p>{meeting.decision}</p>
                <button className="citation-link" onClick={() => setShowCitation(!showCitation)}><BookOpen size={11} /> View source <ChevronDown size={11} /></button>
                {showCitation && <div className="citation-pop">“...let’s keep the existing REST contract for the first release and revisit once we have real usage.” <small>Alex Rivera · 18:42</small></div>}
              </div>
              <div className="insight-card">
                <div className="mini-card-heading"><span className="mini-icon amber"><CircleHelp size={13} /></span><b>Open question</b><span className="question-count">1</span></div>
                <p className="question-copy">“{meeting.question}”</p>
                <span className="muted-tiny">Needs follow-up</span>
              </div>
            </div>
            <div className="tasks-card">
              <div className="mini-card-heading"><span className="mini-icon blue"><CheckCheck size={13} /></span><b>Action items</b><span className="task-count">3</span><button className="text-button">View all <ArrowRight size={11} /></button></div>
              <div className="task-row"><span className="task-check" /><span className="task-name">{meeting.task}</span><span className="task-owner"><i>{meeting.owner.split(" ").map((n) => n[0]).join("")}</i>{meeting.owner.split(" ")[0]}</span><span className="due-date"><CalendarDays size={11} />{meeting.deadline}</span></div>
              <div className="task-row"><span className="task-check done"><Check size={10} /></span><span className="task-name completed">Review auth middleware changes</span><span className="task-owner"><i className="avatar-violet">AR</i>Alex</span><span className="done-tag">Done</span></div>
            </div>
          </main>
          <aside className="assistant-panel">
            <div className="assistant-title"><div className="assistant-spark"><Sparkles size={13} /></div><b>Ask this meeting</b><button aria-label="Close assistant"><X size={14} /></button></div>
            <p className="assistant-hint">Answers grounded in this conversation.</p>
            <div className="chat-question">What needs to be done before deployment?</div>
            <div className="chat-answer"><div className="answer-icon"><Sparkles size={13} /></div><div><p>Two things need to happen first:</p><ol><li>Finalize the API contract by Thursday.</li><li>Complete the migration test in staging.</li></ol><button className="source-chip" onClick={() => setShowCitation(!showCitation)}><BookOpen size={10} /> 2 sources <ChevronDown size={10} /></button></div></div>
            <div className="assistant-input">Ask a follow-up... <Send size={13} /></div>
            <div className="assistant-foot"><LockKeyhole size={10} /> Demo response · Not live AI</div>
          </aside>
        </div>
      </div>
      <div className="float-note note-left"><span className="float-note-icon green"><Check size={13} /></span><span><b>Decision captured</b><small>With source evidence</small></span></div>
      <div className="float-note note-right"><span className="float-note-icon purple"><Zap size={13} /></span><span><b>3 actions identified</b><small>Owners & due dates included</small></span></div>
    </div>
  );
}

function HeroSection() {
  return (
    <section className="hero-section" id="top">
      <div className="hero-grid-pattern" />
      <div className="hero-orb orb-one" /><div className="hero-orb orb-two" />
      <div className="hero-content">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
          <Eyebrow>The intelligent memory for modern teams</Eyebrow>
        </motion.div>
        <motion.h1 initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, delay: 0.1 }}>
          Your meetings.<br />Now your organization&apos;s<br /><span className="gradient-text">intelligence.</span>
        </motion.h1>
        <motion.p className="hero-description" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.65, delay: 0.2 }}>
          Turn every conversation into clear decisions, accountable action, and knowledge your whole team can find again.
        </motion.p>
        <motion.div className="hero-actions" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 }}>
          <a className="button button-primary" href="/signup">Get started free <ArrowRight size={15} /></a>
          <TryDemoLink>Try Demo</TryDemoLink>
        </motion.div>
        <div className="hero-proof"><span><Check size={12} /> AI-powered insights</span><i /><span><Check size={12} /> Source-grounded answers</span><i /><span><Check size={12} /> Structured action items</span></div>
        <a className="hero-preview-link" href="#demo">Prefer a quick preview? Explore the sample demo <ArrowRight size={12} /></a>
      </div>
      <DashboardPreview />
      <div className="hero-bottom-note"><span className="live-dot" /> A clearer picture of every conversation <ArrowDown size={13} /></div>
    </section>
  );
}

function ProblemSection() {
  const problems = [
    { icon: Clock3, title: "Decisions disappear", text: "The why behind a decision gets buried in transcripts, Slack threads, and someone’s memory.", tone: "rose", index: "01" },
    { icon: CheckCheck, title: "Follow-through slips", text: "Good intentions become missed deadlines when owners and next steps aren’t easy to find.", tone: "amber", index: "02" },
    { icon: Search, title: "Knowledge fragments", text: "Teams repeat conversations because finding the answer means knowing where to look.", tone: "blue", index: "03" },
  ];
  return (
    <section className="section problem-section" id="product">
      <div className="container">
        <SectionHeading eyebrow="The cost of forgetting" title={<>Your best conversations<br className="desktop-break" /> deserve a longer life.</>} description="Teams make important decisions every day. Too often, the insight ends when the call does." />
        <div className="problem-grid">
          {problems.map(({ icon: Icon, title, text, tone, index }) => <article className="problem-card" key={title}><div className={`problem-icon ${tone}`}><Icon size={17} /></div><span className="problem-index">{index}</span><h3>{title}</h3><p>{text}</p></article>)}
        </div>
        <div className="problem-transition"><span className="transition-line" /><span>MeetBrain remembers what matters.</span><ArrowDownRight size={14} /></div>
      </div>
    </section>
  );
}

function FeatureBentoGrid() {
  const features = [
    { id: "intelligence", title: "AI meeting intelligence", description: "Summaries, decisions, and open questions—structured from the conversation, ready to use.", icon: Sparkles, className: "feature-large", visual: "summary" },
    { id: "actions", title: "Action items, with owners", description: "Tasks and deadlines pulled into focus. No more “who was doing that?”", icon: CheckCheck, className: "feature-actions", visual: "actions" },
    { id: "memory", title: "A memory you can ask", description: "Ask across previous meetings. Get an answer with the conversation behind it.", icon: MessageCircle, className: "feature-memory", visual: "memory" },
    { id: "evidence", title: "Answers with receipts", description: "Trace insights back to transcript evidence—not just a confident-sounding answer.", icon: BookOpen, className: "feature-evidence", visual: "evidence" },
    { id: "workflows", title: "Agentic workflows", description: "Approved actions across your tools, with a human in control.", icon: Workflow, className: "feature-soon feature-workflow", visual: "workflow" },
    { id: "observability", title: "AI observability", description: "See retrieval, execution status, latency, and cost in one clear trace.", icon: Activity, className: "feature-soon feature-observe", visual: "observe" },
  ];
  return (
    <section className="section features-section" id="features">
      <div className="container">
        <SectionHeading eyebrow="More than a summary" title={<>Everything your meetings<br className="desktop-break" /> should leave behind.</>} description="Useful intelligence is structured, searchable, and connected to its source." />
        <div className="bento-grid">
          {features.map(({ id, title, description, icon: Icon, className, visual }) => (
            <article key={id} className={`feature-card ${className}`}>
              <div className="feature-copy"><div className="feature-icon"><Icon size={16} /></div><h3>{title}{className.includes("soon") && <span className="coming-pill">COMING SOON</span>}</h3><p>{description}</p></div>
              <div className={`feature-visual visual-${visual}`}>
                {visual === "summary" && <SummaryVisual />}
                {visual === "actions" && <ActionVisual />}
                {visual === "memory" && <MemoryVisual />}
                {visual === "evidence" && <EvidenceVisual />}
                {visual === "workflow" && <WorkflowVisual />}
                {visual === "observe" && <ObserveVisual />}
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

function SummaryVisual() {
  return <div className="transcript-visual"><div className="raw-transcript"><div className="visual-label"><AudioLines size={11} /> TRANSCRIPT</div><span className="transcript-line w-90" /><span className="transcript-line w-75" /><span className="transcript-line w-85" /><span className="transcript-line w-60" /><span className="transcript-line w-80" /></div><div className="transform-arrow"><ArrowRight size={14} /></div><div className="report-visual"><div className="visual-label"><Sparkles size={10} /> MEETING REPORT</div><b>Sprint planning</b><span className="report-line" /><span className="report-line short" /><div className="report-check"><Check size={9} /> 3 decisions</div><div className="report-check"><Check size={9} /> 5 action items</div></div></div>;
}

function ActionVisual() {
  return <div className="mini-tasks"><div className="mini-task"><span className="task-check" /><span>Share updated API spec</span><i className="mini-person p1">MC</i><small>Today</small></div><div className="mini-task"><span className="task-check" /><span>Review migration plan</span><i className="mini-person p2">AR</i><small>Jun 20</small></div><div className="mini-task"><span className="task-check done"><Check size={8} /></span><span className="completed">Update test coverage</span><i className="mini-person p3">JT</i><small>Done</small></div></div>;
}

function MemoryVisual() {
  return <div className="memory-chat"><div className="memory-question">What did we decide about the API?</div><div className="memory-answer"><span className="memory-assistant-icon"><Sparkles size={12} /></span><span>Keep the current REST contract for v1. Revisit GraphQL after beta.<small><BookOpen size={9} /> Sprint planning · 18:42</small></span></div><div className="memory-input">Ask about your meetings... <ArrowRight size={11} /></div></div>;
}

function EvidenceVisual() {
  return <div className="evidence-visual"><div className="evidence-head"><span className="evidence-avatar">AR</span><span>Alex Rivera <small>18:42</small></span></div><p>For the first release, let&apos;s <mark>keep the existing REST contract</mark>. We can revisit once we have usage data.</p><div className="evidence-connector"><i /></div><div className="evidence-answer"><Sparkles size={11} /> Decision: Keep REST for v1 <span>Source 01</span></div></div>;
}

function WorkflowVisual() {
  return <div className="workflow-visual"><div className="workflow-node"><CheckCheck size={13} /><span>Create task</span></div><span className="workflow-link" /><div className="workflow-node"><FileText size={13} /><span>Draft email</span></div><span className="workflow-link dashed" /><div className="workflow-node muted-node"><CalendarDays size={13} /><span>Schedule</span></div><span className="approval-label"><LockKeyhole size={9} /> Human approval</span></div>;
}

function ObserveVisual() {
  return <div className="trace-visual"><div className="trace-row"><span className="trace-dot done-dot" /><span>Hybrid retrieval</span><b>completed</b><small>128 ms</small></div><div className="trace-row"><span className="trace-dot done-dot" /><span>Evidence check</span><b>2 sources</b><small>0.92 score</small></div><div className="trace-row"><span className="trace-dot pending-dot" /><span>Answer generation</span><b>planned</b><small>—</small></div></div>;
}

function WorkflowSection() {
  const steps = [
    { icon: FileText, number: "01", title: "Bring it in", text: "Start with a meeting transcript. Text-based ingestion is available today." },
    { icon: Sparkles, number: "02", title: "Make sense of it", text: "Get structured summaries, decisions, action items, and open questions." },
    { icon: GitBranch, number: "03", title: "Keep the context", text: "Search meeting history with hybrid retrieval and grounded answers." },
    { icon: MessageCircle, number: "04", title: "Ask what matters", text: "Ask a question. See the answer and the evidence it came from." },
    { icon: Zap, number: "05", title: "Move work forward", text: "Approved task and calendar workflows are on the roadmap.", soon: true },
  ];
  return (
    <section className="section workflow-section" id="how-it-works">
      <div className="container">
        <SectionHeading eyebrow="How it works" title={<>From conversation<br className="mobile-break" /> to clarity in seconds.</>} description="A simple path from what was said to what happens next." />
        <div className="workflow-steps">
          {steps.map(({ icon: Icon, number, title, text, soon }) => <article className={`workflow-step${soon ? " planned-step" : ""}`} key={number}><div className="step-top"><span className="step-icon"><Icon size={17} /></span><span className="step-number">{number}</span></div><h3>{title}{soon && <span className="coming-pill">SOON</span>}</h3><p>{text}</p></article>)}
        </div>
        <div className="workflow-caption"><span className="live-dot" /> No black box. The source stays close to the answer.</div>
      </div>
    </section>
  );
}

function InteractiveDemo() {
  const [tab, setTab] = useState<DemoTab>("intelligence");
  const [meetingKey, setMeetingKey] = useState<MeetingKey>("sprint");
  const [activeQuestion, setActiveQuestion] = useState<string | null>(null);
  const [showSources, setShowSources] = useState(false);
  const [traceExpanded, setTraceExpanded] = useState(false);
  const current = meetings[meetingKey];
  const answer = activeQuestion === questions[1]
    ? "The team chose to keep REST for v1 to avoid adding migration risk before the public beta. GraphQL can be reconsidered once usage data is available."
    : activeQuestion === questions[2]
      ? `${current.owner} owns the API contract, due ${current.deadline}. The migration test in staging is also required before deployment.`
      : `Before deployment, ${current.owner} needs to ${current.task.toLowerCase()} by ${current.deadline}. The team also called out a staging migration test as a dependency.`;

  return (
    <section className="section demo-section" id="demo">
      <div className="container">
        <SectionHeading eyebrow="Try the product" title={<>A little less imagining.<br />A little more seeing.</>} description="Explore a sample workspace. These are prewritten demo responses—not live AI processing." centered />
        <div className="demo-shell">
          <div className="demo-topbar"><div className="demo-brand"><span className="demo-logo"><BrandMark size={16} /></span><span>MeetBrain <b>workspace</b></span></div><div className="demo-workspace-badge"><span /> Demo workspace</div><div className="demo-user-avatar">SC</div></div>
          <div className="demo-tabs" role="tablist" aria-label="Product demo">
            <button role="tab" aria-selected={tab === "intelligence"} className={tab === "intelligence" ? "selected" : ""} onClick={() => setTab("intelligence")}><Sparkles size={14} /> Meeting intelligence</button>
            <button role="tab" aria-selected={tab === "ask"} className={tab === "ask" ? "selected" : ""} onClick={() => setTab("ask")}><MessageCircle size={14} /> Ask MeetBrain</button>
            <button role="tab" aria-selected={tab === "workflow"} className={tab === "workflow" ? "selected" : ""} onClick={() => setTab("workflow")}><Activity size={14} /> Workflow explorer <span className="soon-tab">SIMULATED</span></button>
          </div>
          <div className="demo-content">
            <aside className="demo-meeting-list">
              <label htmlFor="meeting-select">SAMPLE MEETINGS</label>
              <div className="meeting-select-wrap"><select id="meeting-select" value={meetingKey} onChange={(event) => { setMeetingKey(event.target.value as MeetingKey); setActiveQuestion(null); }}><option value="sprint">Engineering Sprint Planning</option><option value="launch">Product Launch Readiness</option><option value="research">Customer Discovery — Platform</option></select><ChevronDown size={13} /></div>
              <span className="demo-date">{current.date}</span>
              <div className="demo-list-item active"><FileText size={13} /><span>Meeting overview</span><ChevronRight size={12} /></div>
              <div className="demo-list-item"><CheckCheck size={13} /><span>Action items</span><small>3</small></div>
              <div className="demo-list-item"><BookOpen size={13} /><span>Sources</span><small>5</small></div>
              <div className="demo-meeting-footer"><LockKeyhole size={11} /> Sample content only</div>
            </aside>
            <div className="demo-main">
              <AnimatePresence mode="wait">
                {tab === "intelligence" && <motion.div key="intelligence" className="demo-panel" initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.2 }}>
                  <div className="demo-panel-head"><div><span className="demo-kicker">MEETING SUMMARY</span><h3>{current.title}</h3></div><span className="processed-pill"><Check size={10} /> Processed</span></div>
                  <p className="demo-summary-text">{current.summary}</p>
                  <div className="demo-detail-grid"><div className="demo-detail"><span className="detail-heading"><Target size={13} /> Decision</span><p>{current.decision}</p><button className="citation-link" onClick={() => setShowSources(!showSources)}><BookOpen size={11} /> Show source</button></div><div className="demo-detail"><span className="detail-heading"><CircleHelp size={13} /> Open question</span><p>“{current.question}”</p><span className="muted-tiny">Needs follow-up</span></div></div>
                  <div className="demo-action-heading"><span className="detail-heading"><CheckCheck size={13} /> Action items</span><span>1 of 3 shown</span></div>
                  <div className="demo-action"><span className="task-check" /><span>{current.task}</span><span className="owner-tag"><i>{current.owner.split(" ").map((n) => n[0]).join("")}</i>{current.owner}</span><span className="due-date"><CalendarDays size={11} />{current.deadline}</span></div>
                  {showSources && <div className="demo-source"><span className="source-label">SOURCE · TRANSCRIPT EXCERPT</span><p>“{current.decision} We’ll keep this scoped for the first release.”</p><span>{current.participants.split(",")[0]} · 18:42</span></div>}
                </motion.div>}
                {tab === "ask" && <motion.div key="ask" className="demo-panel ask-panel" initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.2 }}>
                  <div className="demo-panel-head"><div><span className="demo-kicker">CONVERSATIONAL MEETING MEMORY</span><h3>Ask across your meetings</h3></div><span className="demo-mode-label"><LockKeyhole size={10} /> Demo mode</span></div>
                  <div className="question-prompt"><span className="prompt-icon"><Sparkles size={13} /></span><span>Pick a question to explore</span></div>
                  <div className="question-chips">{questions.map((question) => <button key={question} onClick={() => { setActiveQuestion(question); setShowSources(false); }} className={activeQuestion === question ? "active" : ""}>{question}<ArrowRight size={12} /></button>)}</div>
                  {activeQuestion ? <div className="demo-conversation"><div className="user-bubble">{activeQuestion}</div><div className="assistant-bubble"><span className="assistant-avatar"><Sparkles size={12} /></span><div><p>{answer}</p><button className="citation-link" onClick={() => setShowSources(!showSources)}><BookOpen size={11} /> 2 supporting sources <ChevronDown size={11} /></button>{showSources && <div className="source-expanded"><b>Engineering Sprint Planning</b><p>“{current.decision}”</p><small>Transcript · 18:42 · Relevance 0.94</small></div>}</div></div></div> : <div className="empty-ask"><MessageCircle size={19} /><span>Your answer will appear here</span><small>Choose a suggested question above</small></div>}
                  <div className="demo-disclaimer"><LockKeyhole size={11} /> Example answers are prewritten for this demo. No live AI is connected.</div>
                </motion.div>}
                {tab === "workflow" && <motion.div key="workflow" className="demo-panel workflow-panel" initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.2 }}>
                  <div className="demo-panel-head"><div><span className="demo-kicker">SIMULATED EXECUTION TRACE</span><h3>Follow-up preparation</h3></div><span className="planned-badge">ROADMAP</span></div>
                  <div className="workflow-notice"><LockKeyhole size={13} /><span>This illustrative trace is not a live workflow. External actions are not executed.</span></div>
                  <div className="execution-trace"><div className="trace-item"><span className="trace-status complete"><Check size={10} /></span><div><b>Meeting context retrieved</b><small>3 relevant transcript excerpts</small></div><span className="trace-time">0.12s</span></div><div className="trace-item"><span className="trace-status complete"><Check size={10} /></span><div><b>Action proposal prepared</b><small>{current.task}</small></div><span className="trace-time">0.08s</span></div><button className="trace-expand" onClick={() => setTraceExpanded(!traceExpanded)} aria-expanded={traceExpanded}><ChevronDown size={12} className={traceExpanded ? "rotated" : ""} /> {traceExpanded ? "Hide" : "Show"} illustrative trace details</button>{traceExpanded && <div className="trace-details"><span>Retrieval method <b>Hybrid search</b></span><span>Evidence sources <b>2 transcript chunks</b></span><span>Approval state <b>Required before action</b></span><span>External tool calls <b>None — simulated</b></span></div>}<div className="approval-row"><span><LockKeyhole size={12} /> Human approval required</span><span className="approval-state">Not executed</span></div></div>
                </motion.div>}
              </AnimatePresence>
            </div>
          </div>
          <div className="demo-bottomline"><span><span className="live-dot" /> Interactive product preview</span><span>All data and responses shown are illustrative</span></div>
        </div>
      </div>
    </section>
  );
}

function IntegrationsSection() {
  return (
    <section className="section integrations-section" id="integrations">
      <div className="container integrations-layout">
        <div className="integrations-copy"><Eyebrow>Designed to connect</Eyebrow><h2>Your tools.<br />One shared memory.</h2><p>MeetBrain is built for the tools your team already uses. Productivity integrations are planned—not connected in this preview.</p><span className="planned-label"><span /> INTEGRATIONS ON THE ROADMAP</span></div>
        <div className="integration-network">
          <div className="network-lines"><i /><i /><i /><i /><i /><i /><i /><i /></div>
          <div className="network-center"><span className="network-logo"><BrandMark size={21} /></span><b>MeetBrain</b><small>shared context</small></div>
          {integrations.map((item, index) => <div key={item.name} className={`integration-node node-${index + 1}`}><span className={`integration-mark ${item.color}`}>{item.mark}</span><span>{item.name}</span></div>)}
        </div>
        <div className="integration-footnote"><span><Globe2 size={12} /> Google Meet, Teams, Zoom, Gmail, Calendar, Slack, Jira, and Notion are planned connections.</span><span>Not yet available</span></div>
      </div>
    </section>
  );
}

function SecuritySection() {
  const controls = [
    { icon: BookOpen, title: "Evidence with answers", status: "Available", tone: "available", text: "Historical answers can include supporting transcript excerpts and abstain when evidence is missing." },
    { icon: Users, title: "Account-scoped data", status: "Available", tone: "available", text: "Accounts receive separate organization workspaces. Authenticated API requests use the account’s organization, not a caller-supplied header." },
    { icon: LockKeyhole, title: "Role-based access", status: "Planned", tone: "planned", text: "Granular roles and permissions are a production enhancement, not a current claim." },
    { icon: Shield, title: "Encryption controls", status: "Deployment dependent", tone: "planned", text: "Encryption in transit and at rest are security objectives; deployment-specific controls must be configured and verified." },
    { icon: CheckCheck, title: "Human approval", status: "Available", tone: "available", text: "Follow-up drafts are generated for review. External sending is not enabled by the current MVP." },
    { icon: Activity, title: "Auditable execution", status: "Partial", tone: "partial", text: "The backend records workflow traces; full enterprise audit and observability controls are still evolving." },
  ];
  return (
    <section className="section security-section" id="security">
      <div className="container">
        <div className="security-heading"><SectionHeading eyebrow="Trust, without the fine print" title={<>Intelligence you<br />can verify.</>} description="Clear about what the MVP does today—and what still needs to be built." /><div className="security-seal"><span><Shield size={22} /></span><b>Trust through<br />transparency</b><small>Designed for careful adoption</small></div></div>
        <div className="security-grid">{controls.map(({ icon: Icon, title, status, tone, text }) => <article className="security-card" key={title}><div className="security-card-top"><span className="security-icon"><Icon size={15} /></span><span className={`status-pill ${tone}`}>{status}</span></div><h3>{title}</h3><p>{text}</p></article>)}</div>
        <p className="compliance-note"><LockKeyhole size={12} /> No SOC 2, GDPR, HIPAA, or other certification is claimed. Verify your deployment and requirements before sharing sensitive data.</p>
      </div>
    </section>
  );
}

function ROICalculator() {
  const [count, setCount] = useState(100);
  const [manual, setManual] = useState(20);
  const [review, setReview] = useState(3);
  const [hourly, setHourly] = useState(1000);
  const hoursSavedPerMonth = Math.max(0, (count * (manual - review)) / 60);
  const formatHours = (hours: number) => new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 }).format(hours);
  const formatCurrency = (amount: number) => new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(amount);
  return (
    <section className="section roi-section">
      <div className="container">
        <div className="roi-card">
          <div className="roi-copy"><Eyebrow>Make the case</Eyebrow><h2>Give good work<br />more room.</h2><p>Explore what less manual documentation could mean for your team. Adjust the assumptions to match your reality.</p><div className="roi-note"><BarChart3 size={14} /> Illustrative estimate only—not a measured customer outcome.</div></div>
          <div className="calculator">
            <div className="calculator-heading"><span>YOUR TEAM&apos;S ESTIMATE</span><span><Activity size={12} /> Updates live</span></div>
            <SliderInput label="Meetings per month" value={count} min={10} max={300} step={10} suffix="" onChange={setCount} />
            <SliderInput label="Manual documentation" value={manual} min={5} max={60} step={1} suffix=" min" onChange={setManual} />
            <SliderInput label="AI-assisted review" value={review} min={0} max={20} step={1} suffix=" min" onChange={setReview} />
            <div className="cost-input-row"><label htmlFor="hourly-cost">Employee hourly cost</label><div className="currency-input"><span>₹</span><input id="hourly-cost" type="number" min={0} max={100000} step={100} value={hourly} onChange={(event) => setHourly(Math.max(0, Number(event.target.value) || 0))} /><span>/ hr</span></div></div>
            <div className="roi-results"><div className="roi-result-primary"><span>EST. TIME SAVED / MONTH</span><b>{formatHours(hoursSavedPerMonth)}<small> hrs</small></b><small>{formatHours(hoursSavedPerMonth * 12)} hours per year</small></div><div className="roi-result-secondary"><span>EST. GROSS PRODUCTIVITY VALUE</span><b>₹{formatCurrency(hoursSavedPerMonth * hourly)}</b><small>per month · before costs</small></div></div>
            <p className="calculator-disclaimer">Illustrative calculation based on the inputs above. Actual results vary; excludes software, model, and implementation costs.</p>
          </div>
        </div>
      </div>
    </section>
  );
}

function SliderInput({ label, value, min, max, step, suffix, onChange }: { label: string; value: number; min: number; max: number; step: number; suffix: string; onChange: (value: number) => void }) {
  return <div className="slider-input"><div className="slider-label"><label>{label}</label><span>{value}{suffix}</span></div><input aria-label={label} type="range" min={min} max={max} step={step} value={value} onChange={(event) => onChange(Number(event.target.value))} style={{ "--range-progress": `${((value - min) / (max - min)) * 100}%` } as CSSProperties} /></div>;
}

function FAQSection() {
  const faqs = [
    { question: "What is MeetBrain AI?", answer: "MeetBrain AI turns text meeting transcripts into structured summaries, decisions, action items, and open questions. You can also ask questions across stored meeting history and review source-grounded answers." },
    { question: "How is MeetBrain different from a meeting summarizer?", answer: "A summary is only one output. MeetBrain also extracts owners and deadlines, keeps meeting knowledge searchable, answers historical questions with evidence, and can prepare follow-up drafts. More advanced integrations are planned." },
    { question: "Can I ask questions across previous meetings?", answer: "Yes. The current backend supports historical question answering with hybrid retrieval and source citations. The interactive page uses sample, prewritten responses and is not connected to a live AI service." },
    { question: "How does MeetBrain reduce hallucinations?", answer: "Answers are grounded in retrieved transcript excerpts, and the system can abstain when supporting evidence is not found. Citations help people verify responses. This reduces risk; it does not guarantee every answer is correct." },
    { question: "Does MeetBrain AI support audio recordings?", answer: "Not in the current MVP. Audio transcription, speaker diarization, and real-time processing are roadmap capabilities. Today, the product accepts text transcripts." },
    { question: "How is meeting data protected?", answer: "Accounts use hashed passwords and expiring sessions. API requests are scoped to the account’s organization. Role-based permissions and verified encryption controls are not claimed as complete. Review the deployment and do not submit sensitive content unless its controls meet your needs." },
    { question: "Can MeetBrain create tasks automatically?", answer: "MeetBrain can extract and track action items today and generate follow-up email drafts. Sending messages or creating external tasks is not enabled; integrations and approval-gated actions are planned." },
  ];
  return (
    <section className="section faq-section">
      <div className="container faq-layout">
        <div className="faq-intro"><SectionHeading eyebrow="The useful details" title={<>Good questions.<br />Clear answers.</>} description="Know what’s available now and what’s still taking shape." /><span className="faq-contact">Contact details have not been provided.</span></div>
        <div className="faq-list">{faqs.map((item, index) => <details className="faq-item" key={item.question} open={index === 0}><summary>{item.question}<span className="faq-toggle"><Plus size={14} /></span></summary><p>{item.answer}</p></details>)}</div>
      </div>
    </section>
  );
}

function CTASection() {
  return <section className="cta-section"><div className="cta-grid" /><div className="cta-orb" /><div className="cta-content"><span className="cta-icon"><BrandMark /></span><Eyebrow>Make every meeting matter</Eyebrow><h2>Good conversations<br />should go somewhere.</h2><p>Keep the context. Carry the commitments forward.<br className="desktop-break" /> Make the next decision with everything you know.</p><div className="cta-actions"><a className="button button-primary" href="/signup">Create your account <ArrowRight size={15} /></a><TryDemoLink>Try Demo</TryDemoLink></div><span className="cta-caption"><LockKeyhole size={11} /> Explore freely—try the live workspace without an account.</span><a className="cta-preview-link" href="#demo">Or explore the sample product preview</a></div></section>;
}

export default function Home() {
  return <main><HeroSection /><ProblemSection /><FeatureBentoGrid /><WorkflowSection /><InteractiveDemo /><IntegrationsSection /><SecuritySection /><ROICalculator /><div id="faq"><FAQSection /></div><CTASection /></main>;
}
