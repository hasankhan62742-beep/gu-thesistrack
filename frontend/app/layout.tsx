import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { StoreProvider } from "@/lib/store";
import ToastHost from "@/components/ToastHost";

// Inter via next/font/google. If the font fetch ever fails at build time,
// the build must not fail over it — the system font stack in tailwind.config.js
// is the fallback (see DEPLOY_NOTES.md).
const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  title: "GU ThesisTrack — Research Lifecycle & Thesis Governance",
  description: "Prototype — Proposed for Ghazi University. Postgraduate thesis lifecycle and governance. Demo build with fictional data — demo auth only.",
  icons: { icon: "/gu-logo.png" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="font-sans">
        <StoreProvider>
          {children}
          <ToastHost />
        </StoreProvider>
      </body>
    </html>
  );
}
