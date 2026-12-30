"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import {
  AlertCircle,
  ArrowRight,
  Loader2,
  Lock,
  Mail,
  Sparkles,
} from "lucide-react";
import { AuthInput } from "@/components/auth/AuthInput";
import { AuthVisualPanel } from "@/components/auth/AuthVisualPanel";
import { BrandMark } from "@/components/shared/BrandMark";
import { ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

const REMEMBER_EMAIL_KEY = "cp_remembered_email";
const EASE = [0.22, 1, 0.36, 1] as const;

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = searchParams.get("next") || "/dashboard";
  const { login, isAuthenticated, isLoading } = useAuth();

  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [rememberEmail, setRememberEmail] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = React.useState<{
    email?: string;
    password?: string;
  }>({});

  // Restore remembered email only (never passwords or tokens)
  React.useEffect(() => {
    let active = true;
    try {
      const saved = window.localStorage.getItem(REMEMBER_EMAIL_KEY);
      if (saved) {
        queueMicrotask(() => {
          if (!active) return;
          setEmail((prev) => prev || saved);
          setRememberEmail(true);
        });
      }
    } catch {
      // Ignore storage access errors
    }
    return () => {
      active = false;
    };
  }, []);

  React.useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace(nextPath.startsWith("/") ? nextPath : "/dashboard");
    }
  }, [isLoading, isAuthenticated, nextPath, router]);

  const validate = (): boolean => {
    const next: { email?: string; password?: string } = {};
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      next.email = "Please enter your email address.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      next.email = "Please enter a valid email address.";
    }
    if (!password) {
      next.password = "Please enter your password.";
    }
    setFieldErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setError(null);
    if (!validate()) return;

    setSubmitting(true);
    try {
      try {
        if (rememberEmail) {
          window.localStorage.setItem(REMEMBER_EMAIL_KEY, email.trim());
        } else {
          window.localStorage.removeItem(REMEMBER_EMAIL_KEY);
        }
      } catch {
        // Ignore storage errors
      }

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
    <MotionConfig reducedMotion="user">
      <div className="grid min-h-dvh overflow-x-hidden bg-cream text-olive lg:h-dvh lg:grid-cols-12 lg:overflow-hidden">
        {/* Left: Login Form Column */}
        <div className="relative flex flex-col lg:col-span-6 lg:h-full">
          {/* Subtle organic Soft Cream corner tint */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -left-24 -top-24 h-72 w-72 rounded-full bg-sage/14 blur-3xl"
          />

          <header className="relative flex h-14 shrink-0 items-center justify-between px-6 sm:px-10 lg:px-12">
            <Link href="/" className="inline-flex items-center">
              <BrandMark theme="light" />
            </Link>
            <Link
              href="/register"
              className="rounded-xl px-3.5 py-1.5 text-xs font-semibold text-olive/80 transition-colors hover:bg-sage/20 hover:text-olive"
            >
              Create Account
            </Link>
          </header>

          <main className="relative flex flex-1 items-center justify-center px-6 py-4 sm:px-10">
            <motion.div
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, ease: EASE }}
              className="w-full max-w-[410px]"
            >
              <span className="inline-flex items-center gap-2 rounded-full border border-olive/16 bg-cream-elevated px-3 py-1 text-[10.5px] font-bold uppercase tracking-[0.14em] text-olive/80">
                <Sparkles className="h-3 w-3 text-sage" />
                Welcome Back
              </span>

              <h1 className="mt-3.5 text-3xl font-extrabold tracking-[-0.03em] text-olive sm:text-[2.25rem]">
                Welcome Back<span className="text-sage">.</span>
              </h1>
              <p className="mt-1.5 text-sm leading-relaxed text-olive/72">
                Your next career opportunity is waiting. Continue your journey
                with CareerPilot AI.
              </p>

              <AnimatePresence>
                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: -6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    role="alert"
                    className="mt-5 flex items-start gap-2.5 rounded-2xl border border-olive/30 bg-cream-muted px-4 py-3 text-xs font-medium text-olive"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
                    <span>{error}</span>
                  </motion.div>
                )}
              </AnimatePresence>

              <form onSubmit={handleSubmit} noValidate className="mt-5 space-y-3.5">
                <AuthInput
                  label="Email Address"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value);
                    if (fieldErrors.email) {
                      setFieldErrors((prev) => ({ ...prev, email: undefined }));
                    }
                  }}
                  placeholder="you@example.com"
                  leftIcon={<Mail className="h-4 w-4" />}
                  error={fieldErrors.email}
                  disabled={submitting}
                />

                <AuthInput
                  label="Password"
                  isPassword
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (fieldErrors.password) {
                      setFieldErrors((prev) => ({ ...prev, password: undefined }));
                    }
                  }}
                  placeholder="Enter your password"
                  leftIcon={<Lock className="h-4 w-4" />}
                  error={fieldErrors.password}
                  disabled={submitting}
                />

                <div className="flex items-center justify-between gap-2 pt-0.5">
                  <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-olive/78 select-none">
                    <input
                      type="checkbox"
                      checked={rememberEmail}
                      onChange={(e) => setRememberEmail(e.target.checked)}
                      disabled={submitting}
                      className="h-4 w-4 cursor-pointer rounded border-olive/30 accent-olive focus-visible:outline-olive"
                    />
                    <span>Remember me</span>
                  </label>

                  <Link
                    href="/forgot-password"
                    className="text-xs font-semibold text-olive/78 underline decoration-sage decoration-2 underline-offset-4 transition-colors hover:text-olive"
                  >
                    Forgot password?
                  </Link>
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="group mt-1 inline-flex h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-olive px-5 text-sm font-semibold text-cream shadow-[0_12px_28px_rgba(61,74,50,0.20)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-olive-soft hover:shadow-[0_16px_36px_rgba(61,74,50,0.26)] disabled:cursor-not-allowed disabled:opacity-70 disabled:hover:translate-y-0"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Signing in...
                    </>
                  ) : (
                    <>
                      Sign In
                      <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
                    </>
                  )}
                </button>
              </form>

              <p className="mt-5 text-center text-xs text-olive/70">
                Don&apos;t have an account?{" "}
                <Link
                  href="/register"
                  className="font-bold text-olive underline decoration-sage decoration-2 underline-offset-4 transition-colors hover:text-olive-soft"
                >
                  Create Account
                </Link>
              </p>
            </motion.div>
          </main>

          <footer className="relative flex shrink-0 items-center justify-between px-6 py-3 text-[11px] text-olive/55 sm:px-10 lg:px-12">
            <span>CareerPilot AI</span>
            <Link href="/" className="transition-colors hover:text-olive">
              ← Back to home
            </Link>
          </footer>
        </div>

        {/* Right: Deep Olive Animated Visual Panel */}
        <AuthVisualPanel mode="login" />
      </div>
    </MotionConfig>
  );
}

export default function LoginPage() {
  return (
    <React.Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-cream text-sm text-olive/65">
          Loading sign in...
        </div>
      }
    >
      <LoginForm />
    </React.Suspense>
  );
}
