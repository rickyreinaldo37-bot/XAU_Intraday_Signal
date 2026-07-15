import type { Metadata } from "next";
import "./globals.css";
import TopBar from "@/components/TopBar";

export const metadata: Metadata = {
  title: "Gold AI Terminal",
  description:
    "AI-powered intraday decision support for XAU/USD - technicals, macro, Fed expectations and geopolitical news in one explainable signal.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <div className="app-shell">
          <TopBar />
          <main className="main">{children}</main>
        </div>
      </body>
    </html>
  );
}
