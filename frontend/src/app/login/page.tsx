"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle, ArrowRight, CheckCircle2, Loader2, Lock, Mail } from "lucide-react";
import { BrandMark } from "@/components/shared/BrandMark";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/lib/auth-context";
import { ApiError } from "@/lib/api-client";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = searchParams.get("next") || "/dashboard";
  const { login, isAuthenticated, isLoading } = useAuth();

  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace(nextPath.startsWith("/") ? nextPath : "/dashboard");
    }
  }, [isLoading, isAuthenticated, nextPath, router]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      router.replace(nextPath.startsWith("/") ? nextPath : "/dashboard");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Sign in failed. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-cream text-olive grid lg:grid-cols-12">
      {/* Editorial Deep Olive left panel */}
      <aside className="hidden lg:flex lg:col-span-5 flex-col justify-between bg-olive text-cream p-12">
        <Link href="/">
          <BrandMark theme="dark" />
        </Link>
        <div className="space-y-6">
          <p className="inline-flex items-center rounded-md bg-sage/25 px-3 py-1 text-xs font-semibold text-sage">
            AI-Powered Career Workspace
          </p>
          <h2 className="text-3xl font-bold leading-tight tracking-tight text-cream">
            Calm clarity from resume review to your next opportunity.
          </h2>
          <ul className="space-y-3 text-sm text-cream/80">
            {[
              "Structured resume intelligence and ATS feedback",
              "Live matching across Youth4work and Jobicy",
              "Personalized mock interview preparation",
            ].map((item) => (
              <li key={item} className="flex items-start gap-2.5">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sage" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-cream/55">
          CareerPilot AI · Private, grounded career guidance.
        </p>
      </aside>

      {/* Cream right form surface */}
      <div className="lg:col-span-7 flex flex-col">
        <header className="flex h-16 items-center justify-between border-b border-olive/10 px-6 lg:px-12">
          <div className="lg:hidden">
            <Link href="/">
              <BrandMark theme="light" />
            </Link>
          </div>
          <span className="hidden lg:inline text-xs font-medium text-olive/60">
            Welcome back
          </span>
          <Link
            href="/register"
            className="text-sm font-semibold text-olive hover:text-olive-soft transition-colors"
          >
            Create account
          </Link>
        </header>

        <main className="flex-1 flex items-center justify-center px-6 py-12">
          <Card padding="lg" className="w-full max-w-md space-y-6">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-olive">
                Sign in to CareerPilot AI
              </h1>
              <p className="mt-1.5 text-sm text-olive/70">
                Access your resume analyses, live job matches, interviews, and AI career assistant.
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
              <div className="relative">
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
                <Mail className="pointer-events-none absolute right-3 top-[34px] h-4 w-4 text-olive/40" />
              </div>

              <div className="relative">
                <Input
                  label="Password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  disabled={submitting}
                />
                <Lock className="pointer-events-none absolute right-3 top-[34px] h-4 w-4 text-olive/40" />
              </div>

              <Button type="submit" variant="primary" fullWidth disabled={submitting}>
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Signing in...
                  </>
                ) : (
                  <>
                    Sign In
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </Button>
            </form>

            <p className="text-center text-xs text-olive/68">
              New to CareerPilot AI?{" "}
              <Link
                href="/register"
                className="font-semibold text-olive hover:underline underline-offset-4"
              >
                Create a free account
              </Link>
            </p>
          </Card>
        </main>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <React.Suspense
      fallback={
        <div className="min-h-screen bg-cream flex items-center justify-center text-sm text-olive/65">
          Loading sign in...
        </div>
      }
    >
      <LoginForm />
    </React.Suspense>
  );
}
