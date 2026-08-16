import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { AuthHydrator } from "@/components/providers/auth-hydrator";
import { Toaster } from "@/components/ui/toaster";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "CogniCall — AI Voice Workforce Platform",
  description: "Enterprise-grade AI voice agents for BPOs, call centers, and enterprises.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <AuthHydrator />
        {children}
        <Toaster />
      </body>
    </html>
  );
}
