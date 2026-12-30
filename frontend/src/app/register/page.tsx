"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowRight, CheckCircle2, Loader2 } from "lucide-react";
import { BrandMark } from "@/components/shared/BrandMark";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/lib/auth-context";
import { ApiError } from "@/lib/api-client";

export default function RegisterPage() {
  const router = useRouter();
  const { register, isAuthenticated, isLoading } = useAuth();

  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace("/dashboard");
    }
  }, [isLoading, isAuthenticated, router]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        confirm_password: confirmPassword,
      });
      router.replace("/dashboard");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Registration failed. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-cream text-olive grid lg:grid-cols-12">
      <aside className="hidden lg:flex lg:col-span-5 flex-col justify-between bg-olive text-cream p-12">
        <Link href="/">
          <BrandMark theme="dark" />
        </Link>
        <div className="space-y-6">
          <p className="inline-flex items-center rounded-md bg-sage/25 px-3 py-1 text-xs font-semibold text-sage">
            Start Free
          </p>
          <h2 className="text-3xl font-bold leading-tight tracking-tight text-cream">
            Build your next career move with grounded intelligence.
          </h2>
          <ul className="space-y-3 text-sm text-cream/80">
            {[
              "Upload PDF or DOCX resumes securely",
              "Deterministic matching with Youth4work & Jobicy",
              "Private RAG knowledge base & mock interviews",
            ].map((item) => (
              <li key={item} className="flex items-start gap-2.5">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sage" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-cream/55">
          CareerPilot AI · Grounded guidance built on your resume.
        </p>
      </aside>

      <div className="lg:col-span-7 flex flex-col">
        <header className="flex h-16 items-center justify-between border-b border-olive/10 px-6 lg:px-12">
          <div className="lg:hidden">
            <Link href="/">
              <BrandMark theme="light" />
            </Link>
          </div>
          <span className="hidden lg:inline text-xs font-medium text-olive/60">
            Get started
          </span>
          <Link
            href="/login"
            className="text-sm font-semibold text-olive hover:text-olive-soft transition-colors"
          >
            Sign in
          </Link>
        </header>

        <main className="flex-1 flex items-center justify-center px-6 py-12">
          <Card padding="lg" className="w-full max-w-md space-y-6">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-olive">
                Create your account
              </h1>
              <p className="mt-1.5 text-sm text-olive/70">
                Start analyzing your resume and tracking your career growth in one serene workspace.
              </p>
            </div>

            {error && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl border border-dashed border-olive/40 bg-cream-muted px-3.5 py-3 text-xs font-medium text-olive"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <Input
                label="Full Name"
                type="text"
                autoComplete="name"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your full name"
                disabled={submitting}
              />
              <Input
                label="Email Address"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                disabled={submitting}
              />
              <Input
                label="Password"
                type="password"
                autoComplete="new-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 chars, upper, lower, digit, symbol"
                helperText="Use 8+ characters with uppercase, lowercase, number, and symbol."
                disabled={submitting}
              />
              <Input
                label="Confirm Password"
                type="password"
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                disabled={submitting}
              />

              <Button type="submit" variant="primary" fullWidth disabled={submitting}>
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Creating account...
                  </>
                ) : (
                  <>
                    Create Account
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </Button>
            </form>

            <p className="text-center text-xs text-olive/68">
              Already have an account?{" "}
              <Link
                href="/login"
                className="font-semibold text-olive hover:underline underline-offset-4"
              >
                Sign in
              </Link>
            </p>
          </Card>
        </main>
      </div>
    </div>
  );
}
