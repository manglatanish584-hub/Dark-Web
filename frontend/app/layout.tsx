import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Dark Web Threat Actor Intelligence System",
  description: "Defensive cybersecurity threat intelligence platform",
  keywords: ["cybersecurity", "threat intelligence", "dark web", "DWTIS"],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-dark text-dark-text min-h-screen antialiased">
        <div className="container mx-auto p-4">{children}</div>
      </body>
    </html>
  );
}