import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SafetyIQ — Industrial Monitor",
  description: "AI-powered real-time worker safety monitoring",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body style={{ background: "#f8fafc", minHeight: "100vh" }}>{children}</body>
    </html>
  );
}
