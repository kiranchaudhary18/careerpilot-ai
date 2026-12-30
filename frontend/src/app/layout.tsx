import type { Metadata } from "next";
import { Manrope } from "next/font/google";
import { AuthProvider } from "@/lib/auth-context";
import "./globals.css";

const manrope = Manrope({
  variable: "--font-manrope",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
});

export const metadata: Metadata = {
  title: "CareerPilot AI — Your AI Career Companion",
  description:
    "Your AI Career Companion. From Resume to Opportunity. Analyze resumes, discover matching jobs, identify skill gaps, and prepare for interviews.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${manrope.variable} h-full antialiased`}>
      <body className="min-h-full bg-cream text-olive font-sans">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
