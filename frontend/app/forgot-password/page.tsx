"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Image from "next/image";
import { api, ApiError, isLiveBackend } from "@/lib/api-client";
import { Card, Btn, Field, inputCls } from "@/components/ui";
import { KeyRound, MailCheck, Eye, EyeOff, Loader2 } from "lucide-react";

function errorMessage(e: unknown, fallback: string): string {
  if (e instanceof ApiError) {
    const d = e.detail as { message?: string } | Array<{ msg?: string }> | string;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) {
      if (d[0]?.msg) return d[0].msg.replace(/^Value error,\s*/, "");
    } else if (d && typeof d === "object" && d.message) {
      return d.message;
    }
  }
  return e instanceof Error ? e.message : fallback;
}

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [step, setStep] = useState<"email" | "code">("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    const em = new URLSearchParams(window.location.search).get("email");
    if (em) setEmail(em);
  }, []);

  useEffect(() => () => { if (timer.current) clearInterval(timer.current); }, []);

  const startCooldown = () => {
    setCooldown(60);
    if (timer.current) clearInterval(timer.current);
    timer.current = setInterval(() => {
      setCooldown((c) => {
        if (c <= 1 && timer.current) clearInterval(timer.current);
        return Math.max(0, c - 1);
      });
    }, 1000);
  };

  const requestCode = async (e?: React.FormEvent) => {
    e?.preventDefault();
    setError(""); setNotice("");
    if (!email.trim().includes("@")) { setError("Enter your email address."); return; }
    setLoading(true);
    try {
      const r = await api.forgotPassword(email.trim().toLowerCase());
      setNotice(r.message);
      setStep("code");
      startCooldown();
    } catch (err) {
      setError(errorMessage(err, "Could not request a reset code. Try again in a minute."));
    } finally {
      setLoading(false);
    }
  };

  const submitReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setNotice("");
    if (!/^\d{6}$/.test(code.trim())) { setError("Enter the 6-digit code from your email."); return; }
    if (password !== confirm) { setError("Passwords do not match."); return; }
    setLoading(true);
    try {
      await api.resetPassword(email.trim().toLowerCase(), code.trim(), password);
      router.push("/login?reset=1");
    } catch (err) {
      setError(errorMessage(err, "That code is invalid or expired. Request a new code and try again."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-navy-900">
      <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col items-center justify-center gap-6 px-4 py-10">
        <div className="flex flex-col items-center text-center">
          <Image src="/gu-logo.png" alt="Ghazi University emblem — authentic logo from gudgk.edu.pk" width={84} height={78} className="h-[78px] w-auto object-contain" priority />
          <p className="mt-4 text-2xl font-bold text-white">GU ThesisTrack</p>
          <p className="mt-1 text-sm text-slate-300">Research Lifecycle &amp; Thesis Governance</p>
          <p className="mt-2 inline-block rounded-full bg-gold/20 px-3 py-1 text-xs font-semibold text-gold-light">Prototype — Proposed for Ghazi University</p>
        </div>

        <Card className="w-full max-w-md p-6">
          {!isLiveBackend ? (
            <p className="text-sm text-muted">
              Password reset needs the live backend, which is not connected in
              this build — no reset code can be sent here.{" "}
              <Link href="/login" className="font-medium text-emerald-700 hover:underline">Back to sign in</Link>
            </p>
          ) : step === "email" ? (
            <form onSubmit={requestCode} className="space-y-4">
              <h1 className="text-lg font-bold text-navy-900">Forgot password?</h1>
              <p className="text-sm text-muted">
                Enter your account email and we will send a 6-digit reset code.
                The code expires in 15 minutes.
              </p>
              <Field label="Email">
                <input className={inputCls} type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" disabled={loading} autoFocus />
              </Field>
              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              {notice ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p> : null}
              <Btn type="submit" className="w-full justify-center" disabled={loading}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <MailCheck className="h-4 w-4" />}
                {loading ? "Sending code…" : "Send reset code"}
              </Btn>
              <p className="text-center text-sm text-muted">
                Remembered it? <Link href="/login" className="font-medium text-emerald-700 hover:underline">Sign in</Link>
              </p>
            </form>
          ) : (
            <form onSubmit={submitReset} className="space-y-4">
              <h1 className="text-lg font-bold text-navy-900">Choose a new password</h1>
              <p className="text-sm text-muted">
                If an account exists for <strong className="text-navy-900">{email}</strong>,
                a 6-digit code was sent to it. Enter the code and your new
                password — the code expires in 15 minutes. Resetting signs
                out every existing session.
              </p>
              <Field label="Reset code">
                <input className={`${inputCls} font-mono tracking-[0.3em]`} value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  placeholder="123456" inputMode="numeric" autoComplete="one-time-code"
                  disabled={loading} autoFocus />
              </Field>
              <Field label="New password" hint="At least 12 characters, with upper + lower case, a digit and a special character.">
                <div className="relative">
                  <input className={`${inputCls} pr-11`} type={showPw ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Choose a new password" autoComplete="new-password" disabled={loading} />
                  <button type="button" onClick={() => setShowPw(!showPw)} className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink" aria-label={showPw ? "Hide password" : "Show password"}>
                    {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </Field>
              <Field label="Confirm new password">
                <input className={inputCls} type={showPw ? "text" : "password"} value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="Repeat your new password" autoComplete="new-password" disabled={loading} />
              </Field>
              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              {notice ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p> : null}
              <Btn type="submit" className="w-full justify-center" disabled={loading}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />}
                {loading ? "Resetting password…" : "Reset password"}
              </Btn>
              <p className="text-center text-sm text-muted">
                Didn&apos;t get the code?{" "}
                <button type="button" onClick={() => void requestCode()} disabled={cooldown > 0 || loading}
                  className="font-medium text-emerald-700 hover:underline disabled:cursor-not-allowed disabled:opacity-50">
                  {cooldown > 0 ? `Resend code (${cooldown}s)` : "Resend code"}
                </button>
              </p>
              <p className="text-center text-sm text-muted">
                <Link href="/login" className="font-medium text-emerald-700 hover:underline">Back to sign in</Link>
              </p>
            </form>
          )}
        </Card>
      </div>
      <footer className="px-4 py-4 text-center text-xs text-slate-400">
        GU ThesisTrack — Research Lifecycle &amp; Thesis Governance · Prototype — Proposed for Ghazi University
      </footer>
    </div>
  );
}
