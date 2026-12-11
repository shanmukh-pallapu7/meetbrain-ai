import type { Metadata } from "next";
import type { ReactNode } from "react";
import { SiteFooter, SiteHeader } from "@/components/site-shell";
import "./globals.css";

export const metadata: Metadata = {
  title: "MeetBrain AI — Turn conversations into intelligence",
  description:
    "Turn every meeting into structured insights, actionable commitments, and searchable organizational knowledge.",
  openGraph: {
    title: "MeetBrain AI — Turn conversations into intelligence",
    description:
      "Your team's intelligent memory. Source-grounded meeting insights, clear commitments, and answers you can trace back to the conversation.",
    type: "website",
    siteName: "MeetBrain AI",
  },
  robots: { index: true, follow: true },
};

export default function RootLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html:
              '(function(){try{var t=localStorage.getItem("meetbrain-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}})()',
          }}
        />
      </head>
      <body>
        <SiteHeader />
        {children}
        <SiteFooter />
      </body>
    </html>
  );
}
