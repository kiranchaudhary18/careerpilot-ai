"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import {
  AlertCircle,
  ArrowRight,
  Check,
  Loader2,
  Lock,
  Mail,
  Sparkles,
  User,
} from "lucide-react";
import { AuthInput } from "@/components/auth/AuthInput";
import { AuthVisualPanel } from "@/components/auth/AuthVisualPanel";
import { BrandMark } from "@/components/shared/BrandMark";
import { ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

const EASE = [0.22, 1, 0.36, 1] as const;

interface PasswordRule {
  label: string;
  met: boolean;
}

function getPasswordChecks(password: string): PasswordRule[] {
  return [
    { label: "8+ characters", met: password.length >= 8 },
    { label: "Uppercase letter", met: /[A-Z]/.test(password) },
    { label: "Lowercase letter", met: /[a-z]/.test(password) },
    { label: "Number", met: /\d/.test(password) },
    { label: "Special symbol", met: /[^A-Za-z0-9]/.test(password) },
  ];
}

function getStrengthMeta(metCount: number): {
  label: string;
  segments: number;
} {
  if (metCount <= 1) return { label: "Weak", segments: metCount === 0 ? 0 : 1 };
  if (metCount <= 3) return { label: "Fair", segments: 2 };
  if (metCount === 4) return { label: "Good", segments: 3 };
  return { label: "Strong", segments: 4 };
}

export default function RegisterPage() {
  const router = useRouter();
  const { register, isAuthenticated, isLoading } = useAuth();

  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [acceptedTerms, setAcceptedTerms] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = React.useState<{
    fullName?: string;
    email?: string;
    password?: string;
    confirmPassword?: string;
    terms?: string;
  }>({});

  const checks = React.useMemo(() => getPasswordChecks(password), [password]);
  const metCount = checks.filter((c) => c.met).length;
  const strength = getStrengthMeta(metCount);

  React.useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace("/dashboard");
    }
  }, [isLoading, isAuthenticated, router]);

  const validate = (): boolean => {
    const next: typeof fieldErrors = {};
    if (fullName.trim().length < 2) {
      next.fullName = "Full name must be at least 2 characters.";
    }
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      next.email = "Please enter a valid email address.";
    }
    if (metCount < checks.length) {
      next.password = "Please meet all password requirements below.";
    }
    if (!confirmPassword) {
      next.confirmPassword = "Please confirm your password.";
    } else if (password !== confirmPassword) {
      next.confirmPassword = "Passwords do not match.";
    }
    if (!acceptedTerms) {
      next.terms = "Please accept the terms and privacy notice to continue.";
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
    <MotionConfig reducedMotion="user">
      <div className="grid min-h-dvh overflow-x-hidden bg-cream text-olive lg:h-dvh lg:grid-cols-12 lg:overflow-hidden">
        {/* Left: Registration Form Column */}
        <div className="relative flex flex-col lg:col-span-6 lg:h-full">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -left-24 -top-24 h-72 w-72 rounded-full bg-sage/14 blur-3xl"
          />

          <header className="relative flex h-14 shrink-0 items-center justify-between px-6 sm:px-10 lg:px-12">
            <Link href="/" className="inline-flex items-center">
              <BrandMark theme="light" />
            </Link>
            <Link
              href="/login"
              className="rounded-xl px-3.5 py-1.5 text-xs font-semibold text-olive/80 transition-colors hover:bg-sage/20 hover:text-olive"
            >
              Sign In
            </Link>
          </header>

          <main className="relative flex flex-1 items-center justify-center px-6 py-3 sm:px-10">
            <motion.div
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, ease: EASE }}
              className="w-full max-w-[460px]"
            >
              <span className="inline-flex items-center gap-2 rounded-full border border-olive/16 bg-cream-elevated px-3 py-0.5 text-[10.5px] font-bold uppercase tracking-[0.14em] text-olive/80">
                <Sparkles className="h-3 w-3 text-sage" />
                Create Account
              </span>

              <h1 className="mt-2.5 text-2xl font-extrabold tracking-[-0.03em] text-olive sm:text-[2rem]">
                Start Your Career Journey<span className="text-sage">.</span>
              </h1>
              <p className="mt-1 text-[13px] leading-snug text-olive/72">
                Create your account and let AI help you discover what comes
                next.
              </p>

              <AnimatePresence>
                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: -6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    role="alert"
                    className="mt-3 flex items-start gap-2 rounded-xl border border-olive/30 bg-cream-muted px-3.5 py-2 text-xs font-medium text-olive"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
                    <span>{error}</span>
                  </motion.div>
                )}
              </AnimatePresence>

              <form onSubmit={handleSubmit} noValidate className="mt-4 space-y-2.5">
                <AuthInput
                  label="Full Name"
                  type="text"
                  autoComplete="name"
                  required
                  value={fullName}
                  onChange={(e) => {
                    setFullName(e.target.value);
                    if (fieldErrors.fullName) {
                      setFieldErrors((prev) => ({ ...prev, fullName: undefined }));
                    }
                  }}
                  placeholder="Your full name"
                  leftIcon={<User className="h-4 w-4" />}
                  error={fieldErrors.fullName}
                  disabled={submitting}
                />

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

                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <AuthInput
                    label="Password"
                    isPassword
                    autoComplete="new-password"
                    required
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (fieldErrors.password) {
                        setFieldErrors((prev) => ({ ...prev, password: undefined }));
                      }
                    }}
                    placeholder="Create password"
                    leftIcon={<Lock className="h-4 w-4" />}
                    error={fieldErrors.password}
                    disabled={submitting}
                  />

                  <AuthInput
                    label="Confirm Password"
                    isPassword
                    autoComplete="new-password"
                    required
                    value={confirmPassword}
                    onChange={(e) => {
                      setConfirmPassword(e.target.value);
                      if (fieldErrors.confirmPassword) {
                        setFieldErrors((prev) => ({
                          ...prev,
                          confirmPassword: undefined,
                        }));
                      }
                    }}
                    placeholder="Re-enter password"
                    leftIcon={<Lock className="h-4 w-4" />}
                    error={fieldErrors.confirmPassword}
                    disabled={submitting}
                  />
                </div>

                {/* Compact Password Strength Meter & Live Requirements */}
                <div className="rounded-xl border border-olive/12 bg-cream-elevated/80 px-3 py-2">
                  <div className="flex items-center justify-between text-[10.5px]">
                    <span className="font-semibold text-olive/72">
                      Password strength
                    </span>
                    <span className="font-mono text-[9.5px] font-bold uppercase tracking-wider text-olive">
                      {password ? strength.label : "Required"}
                    </span>
                  </div>
                  <div className="mt-1.5 grid grid-cols-4 gap-1.5" aria-hidden="true">
                    {[1, 2, 3, 4].map((seg) => (
                      <div
                        key={seg}
                        className={`h-1 rounded-full transition-colors duration-300 ${
                          seg <= strength.segments
                            ? strength.segments === 4
                              ? "bg-olive"
                              : "bg-sage"
                            : "bg-olive/12"
                        }`}
                      />
                    ))}
                  </div>
                  <ul className="mt-2 flex flex-wrap gap-x-2.5 gap-y-1">
                    {checks.map((rule) => (
                      <li
                        key={rule.label}
                        className={`inline-flex items-center gap-1 text-[10px] transition-colors ${
                          rule.met ? "font-semibold text-olive" : "text-olive/52"
                        }`}
                      >
                        <span
                          className={`inline-flex h-3 w-3 items-center justify-center rounded-full border ${
                            rule.met
                              ? "border-olive bg-sage text-olive"
                              : "border-olive/25 bg-transparent"
                          }`}
                        >
                          {rule.met && <Check className="h-2 w-2" />}
                        </span>
                        <span>{rule.label}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-1">
                  <label className="flex cursor-pointer items-start gap-2 text-[11.5px] leading-snug text-olive/78 select-none">
                    <input
                      type="checkbox"
                      checked={acceptedTerms}
                      onChange={(e) => {
                        setAcceptedTerms(e.target.checked);
                        if (fieldErrors.terms) {
                          setFieldErrors((prev) => ({ ...prev, terms: undefined }));
                        }
                      }}
                      disabled={submitting}
                      className="mt-0.5 h-3.5 w-3.5 shrink-0 cursor-pointer rounded border-olive/30 accent-olive focus-visible:outline-olive"
                    />
                    <span>
                      I agree to use CareerPilot AI responsibly and keep my
                      account data private.
                    </span>
                  </label>
                  {fieldErrors.terms && (
                    <p role="alert" className="pl-5 text-[10.5px] font-semibold text-olive">
                      {fieldErrors.terms}
                    </p>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="group inline-flex h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-olive px-5 text-sm font-semibold text-cream shadow-[0_12px_28px_rgba(61,74,50,0.20)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-olive-soft hover:shadow-[0_16px_36px_rgba(61,74,50,0.26)] disabled:cursor-not-allowed disabled:opacity-70 disabled:hover:translate-y-0"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Creating account...
                    </>
                  ) : (
                    <>
                      Create Account
                      <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
                    </>
                  )}
                </button>
              </form>

              <p className="mt-4 text-center text-xs text-olive/70">
                Already have an account?{" "}
                <Link
                  href="/login"
                  className="font-bold text-olive underline decoration-sage decoration-2 underline-offset-4 transition-colors hover:text-olive-soft"
                >
                  Sign In
                </Link>
              </p>
            </motion.div>
          </main>

          <footer className="relative flex shrink-0 items-center justify-between px-6 py-2.5 text-[11px] text-olive/55 sm:px-10 lg:px-12">
            <span>CareerPilot AI</span>
            <Link href="/" className="transition-colors hover:text-olive">
              ← Back to home
            </Link>
          </footer>
        </div>

        {/* Right: Deep Olive Animated Career Growth Panel */}
        <AuthVisualPanel mode="register" />
      </div>
    </MotionConfig>
  );
}
