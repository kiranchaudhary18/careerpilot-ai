"use client";

import * as React from "react";
import Link from "next/link";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  RefreshCw,
} from "lucide-react";
import { AuthInput } from "@/components/auth/AuthInput";
import { AuthVisualPanel } from "@/components/auth/AuthVisualPanel";
import { BrandMark } from "@/components/shared/BrandMark";
import { ApiError, apiRequest } from "@/lib/api-client";

const EASE = [0.22, 1, 0.36, 1] as const;

function getPasswordChecks(password: string) {
  return [
    { label: "8+ chars", met: password.length >= 8 },
    { label: "Uppercase", met: /[A-Z]/.test(password) },
    { label: "Lowercase", met: /[a-z]/.test(password) },
    { label: "Number", met: /\d/.test(password) },
    { label: "Symbol", met: /[^A-Za-z0-9]/.test(password) },
  ];
}

export default function ForgotPasswordPage() {
  const [step, setStep] = React.useState<"request" | "verify" | "done">("request");
  const [email, setEmail] = React.useState("");
  const [otp, setOtp] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [cooldown, setCooldown] = React.useState(0);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [info, setInfo] = React.useState<string | null>(null);

  const checks = React.useMemo(() => getPasswordChecks(newPassword), [newPassword]);
  const allChecksMet = checks.every((c) => c.met);

  React.useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  const sendOtp = async (isResend = false) => {
    setError(null);
    setInfo(null);
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await apiRequest<{ status: string; message: string }>(
        "/api/v1/auth/forgot-password",
        {
          method: "POST",
          body: { email: trimmedEmail },
          skipAuth: true,
          skipAuthRedirect: true,
        }
      );
      setStep("verify");
      setCooldown(60);
      setInfo(
        isResend
          ? "A new 6-digit verification code has been sent if this email is registered."
          : res.message
      );
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.retryAfterSeconds) {
          setCooldown(err.retryAfterSeconds);
        }
      } else {
        setError("Could not send verification code. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleRequestSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    await sendOtp(false);
  };

  const handleResetSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setError(null);
    setInfo(null);

    const cleanedOtp = otp.replace(/\D/g, "").slice(0, 6);
    if (cleanedOtp.length !== 6) {
      setError("Please enter the 6-digit OTP sent to your email.");
      return;
    }
    if (!allChecksMet) {
      setError("Please meet all password requirements below.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await apiRequest<{ status: string; message: string }>(
        "/api/v1/auth/reset-password",
        {
          method: "POST",
          body: {
            email: email.trim(),
            otp: cleanedOtp,
            new_password: newPassword,
            confirm_password: confirmPassword,
          },
          skipAuth: true,
          skipAuthRedirect: true,
        }
      );
      setStep("done");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Password reset failed. Please verify the OTP and try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <MotionConfig reducedMotion="user">
      <div className="grid min-h-dvh overflow-x-hidden bg-cream text-olive lg:h-dvh lg:grid-cols-12 lg:overflow-hidden">
        {/* Left: Forgot Password Form Column */}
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

          <main className="relative flex flex-1 items-center justify-center px-6 py-4 sm:px-10">
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, ease: EASE }}
              className="w-full max-w-[440px]"
            >
              <AnimatePresence mode="wait">
                {step === "request" && (
                  <motion.div
                    key="request"
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                    transition={{ duration: 0.24, ease: EASE }}
                  >
                    <span className="inline-flex items-center gap-2 rounded-full border border-olive/16 bg-cream-elevated px-3 py-1 text-[10.5px] font-bold uppercase tracking-[0.14em] text-olive/80">
                      <KeyRound className="h-3 w-3 text-sage" />
                      Account Recovery
                    </span>

                    <h1 className="mt-3.5 text-3xl font-extrabold tracking-[-0.03em] text-olive">
                      Reset Password<span className="text-sage">.</span>
                    </h1>
                    <p className="mt-1.5 text-sm leading-relaxed text-olive/72">
                      Enter your registered email address and we&apos;ll send a
                      6-digit verification code so you can create a new password.
                    </p>

                    {error && (
                      <div
                        role="alert"
                        className="mt-4 flex items-start gap-2 rounded-xl border border-olive/30 bg-cream-muted px-3.5 py-2.5 text-xs font-medium text-olive"
                      >
                        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                        <span>{error}</span>
                      </div>
                    )}

                    <form onSubmit={handleRequestSubmit} noValidate className="mt-5 space-y-4">
                      <AuthInput
                        label="Registered Email Address"
                        type="email"
                        autoComplete="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                        leftIcon={<Mail className="h-4 w-4" />}
                        disabled={submitting}
                      />

                      <button
                        type="submit"
                        disabled={submitting}
                        className="group inline-flex h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-olive px-5 text-sm font-semibold text-cream shadow-[0_12px_28px_rgba(61,74,50,0.20)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-olive-soft disabled:cursor-not-allowed disabled:opacity-70"
                      >
                        {submitting ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Sending OTP...
                          </>
                        ) : (
                          <>
                            Send Verification Code
                            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
                          </>
                        )}
                      </button>
                    </form>
                  </motion.div>
                )}

                {step === "verify" && (
                  <motion.div
                    key="verify"
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                    transition={{ duration: 0.24, ease: EASE }}
                  >
                    <span className="inline-flex items-center gap-2 rounded-full border border-olive/16 bg-cream-elevated px-3 py-0.5 text-[10.5px] font-bold uppercase tracking-[0.14em] text-olive/80">
                      <KeyRound className="h-3 w-3 text-sage" />
                      Verify OTP
                    </span>

                    <h1 className="mt-2.5 text-2xl font-extrabold tracking-[-0.03em] text-olive sm:text-[1.95rem]">
                      Enter Code &amp; New Password<span className="text-sage">.</span>
                    </h1>
                    <p className="mt-1 text-[12.5px] text-olive/72">
                      Code sent to <strong className="font-semibold text-olive">{email}</strong>. Expires in 10 minutes.
                    </p>

                    {info && (
                      <div
                        role="status"
                        className="mt-3 flex items-start gap-2 rounded-xl border border-sage/60 bg-sage/18 px-3.5 py-2 text-[11.5px] font-medium text-olive"
                      >
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{info}</span>
                      </div>
                    )}

                    {error && (
                      <div
                        role="alert"
                        className="mt-3 flex items-start gap-2 rounded-xl border border-olive/30 bg-cream-muted px-3.5 py-2 text-[11.5px] font-medium text-olive"
                      >
                        <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{error}</span>
                      </div>
                    )}

                    <form onSubmit={handleResetSubmit} noValidate className="mt-4 space-y-2.5">
                      <AuthInput
                        label="6-Digit Email OTP"
                        type="text"
                        inputMode="numeric"
                        autoComplete="one-time-code"
                        maxLength={6}
                        required
                        value={otp}
                        onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                        placeholder="000000"
                        className="font-mono text-base font-bold tracking-[0.42em]"
                        leftIcon={<KeyRound className="h-4 w-4" />}
                        disabled={submitting}
                      />

                      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                        <AuthInput
                          label="New Password"
                          isPassword
                          autoComplete="new-password"
                          required
                          value={newPassword}
                          onChange={(e) => setNewPassword(e.target.value)}
                          placeholder="New password"
                          leftIcon={<Lock className="h-4 w-4" />}
                          disabled={submitting}
                        />
                        <AuthInput
                          label="Confirm Password"
                          isPassword
                          autoComplete="new-password"
                          required
                          value={confirmPassword}
                          onChange={(e) => setConfirmPassword(e.target.value)}
                          placeholder="Re-enter password"
                          leftIcon={<Lock className="h-4 w-4" />}
                          disabled={submitting}
                        />
                      </div>

                      <div className="flex flex-wrap gap-x-2.5 gap-y-1 rounded-xl border border-olive/12 bg-cream-elevated/80 px-3 py-2">
                        {checks.map((rule) => (
                          <span
                            key={rule.label}
                            className={`inline-flex items-center gap-1 text-[10px] ${
                              rule.met ? "font-semibold text-olive" : "text-olive/52"
                            }`}
                          >
                            <span
                              className={`inline-flex h-3 w-3 items-center justify-center rounded-full border ${
                                rule.met
                                  ? "border-olive bg-sage text-olive"
                                  : "border-olive/25"
                              }`}
                            >
                              {rule.met && <Check className="h-2 w-2" />}
                            </span>
                            {rule.label}
                          </span>
                        ))}
                      </div>

                      <button
                        type="submit"
                        disabled={submitting}
                        className="group inline-flex h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-olive px-5 text-sm font-semibold text-cream shadow-[0_12px_28px_rgba(61,74,50,0.20)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-olive-soft disabled:cursor-not-allowed disabled:opacity-70"
                      >
                        {submitting ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Updating Password...
                          </>
                        ) : (
                          <>
                            Verify OTP &amp; Reset Password
                            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
                          </>
                        )}
                      </button>
                    </form>

                    <div className="mt-3.5 flex items-center justify-between text-xs text-olive/72">
                      <button
                        type="button"
                        onClick={() => {
                          setStep("request");
                          setError(null);
                          setInfo(null);
                        }}
                        className="cursor-pointer font-medium hover:text-olive"
                      >
                        ← Change email
                      </button>
                      <button
                        type="button"
                        disabled={cooldown > 0 || submitting}
                        onClick={() => void sendOtp(true)}
                        className="inline-flex cursor-pointer items-center gap-1.5 font-semibold text-olive disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend OTP"}
                      </button>
                    </div>
                  </motion.div>
                )}

                {step === "done" && (
                  <motion.div
                    key="done"
                    initial={{ opacity: 0, scale: 0.96 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 0.35, ease: EASE }}
                    className="rounded-3xl border border-sage/60 bg-cream-elevated p-7 text-center shadow-[0_16px_40px_rgba(61,74,50,0.08)]"
                  >
                    <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-sage text-olive">
                      <CheckCircle2 className="h-7 w-7" />
                    </span>
                    <h1 className="mt-4 text-2xl font-extrabold tracking-tight text-olive">
                      Password Updated
                    </h1>
                    <p className="mt-2 text-sm text-olive/72">
                      Your new password is now active. You can sign in to your
                      CareerPilot AI workspace right away.
                    </p>
                    <Link
                      href="/login"
                      className="mt-6 inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-olive px-5 text-sm font-semibold text-cream transition-colors hover:bg-olive-soft"
                    >
                      Continue to Sign In
                      <ArrowRight className="h-4 w-4" />
                    </Link>
                  </motion.div>
                )}
              </AnimatePresence>

              {step !== "done" && (
                <p className="mt-4 text-center text-xs text-olive/70">
                  Remember your password?{" "}
                  <Link
                    href="/login"
                    className="font-bold text-olive underline decoration-sage decoration-2 underline-offset-4 hover:text-olive-soft"
                  >
                    Back to Sign In
                  </Link>
                </p>
              )}
            </motion.div>
          </main>

          <footer className="relative flex shrink-0 items-center justify-between px-6 py-3 text-[11px] text-olive/55 sm:px-10 lg:px-12">
            <span>CareerPilot AI</span>
            <Link href="/" className="inline-flex items-center gap-1 transition-colors hover:text-olive">
              <ArrowLeft className="h-3 w-3" /> Back to home
            </Link>
          </footer>
        </div>

        {/* Right: Deep Olive Animated Visual Panel */}
        <AuthVisualPanel mode="login" />
      </div>
    </MotionConfig>
  );
}
