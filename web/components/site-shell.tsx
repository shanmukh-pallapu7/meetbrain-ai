"use client";

import { useState } from "react";
import { ArrowRight, Menu, X } from "lucide-react";
import { BrandMark } from "@/components/brand-mark";
import { ThemeToggle } from "@/components/theme-toggle";
import { TryDemoLink } from "@/components/try-demo-link";

const navigationLinks = [
  ["Product", "/#product"],
  ["Features", "/#features"],
  ["How it works", "/#how-it-works"],
  ["Integrations", "/#integrations"],
  ["Security", "/#security"],
];

function Logo() {
  return (
    <a className="brand" href="/#top" aria-label="MeetBrain AI home">
      <span className="brand-mark" aria-hidden="true">
        <BrandMark />
      </span>
      <span className="brand-name">meetbrain<span>ai</span></span>
    </a>
  );
}

export function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="navbar">
      <div className="nav-inner">
        <Logo />
        <nav
          className={`nav-links${menuOpen ? " mobile-open" : ""}`}
          aria-label="Main navigation"
        >
          {navigationLinks.map(([label, href]) => (
            <a key={label} href={href} onClick={() => setMenuOpen(false)}>
              {label}
            </a>
          ))}
          <a
            className="mobile-nav-cta"
            href="/signup"
            onClick={() => setMenuOpen(false)}
          >
            Create account <ArrowRight size={13} />
          </a>
          <TryDemoLink className="mobile-demo-cta" showPlayIcon={false}>
            Try Demo
          </TryDemoLink>
        </nav>
        <div className="nav-actions">
          <ThemeToggle />
          <a className="sign-in" href="/login">Sign in</a>
          <a className="nav-cta" href="/signup">
            Get started <ArrowRight size={13} />
          </a>
          <TryDemoLink className="nav-demo">Try Demo</TryDemoLink>
          <button
            className="mobile-menu"
            type="button"
            aria-label={menuOpen ? "Close menu" : "Open menu"}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X size={19} /> : <Menu size={19} />}
          </button>
        </div>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-main">
          <div className="footer-brand">
            <Logo />
            <p>Turn conversations into intelligence.<br />A clearer memory for work that matters.</p>
            <span className="footer-status"><i /> Built with care, still evolving</span>
          </div>
          <div className="footer-links">
            <div>
              <b>Explore</b>
              <a href="/#product">Product</a>
              <a href="/#how-it-works">How it works</a>
              <a href="/#integrations">Integrations</a>
              <a href="/#security">Security</a>
            </div>
            <div>
              <b>Resources</b>
              <a href="/#demo">Interactive demo</a>
              <a href="/#faq">FAQs</a>
              <span className="footer-muted">Contact details not provided</span>
            </div>
            <div>
              <b>Project</b>
              <span className="footer-muted">GitHub repository not provided</span>
            </div>
          </div>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} MeetBrain AI</span>
          <span>Thoughtful software for thoughtful teams.</span>
          <div>
            <span>Privacy policy not provided</span>
            <span>Terms not provided</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
