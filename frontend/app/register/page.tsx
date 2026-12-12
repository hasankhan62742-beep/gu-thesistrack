"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Image from "next/image";
import { api, ApiError, isLiveBackend } from "@/lib/api-client";
import { Card, Btn, Field, inputCls } from "@/components/ui";
import { UserPlus, MailCheck, Eye, EyeOff, Loader2 } from "lucide-react";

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

export default function RegisterPage() {
  const router = useRouter();
  const [step, setStep] = useState<"form" | "code">("form");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  // Arriving from the login page's "verify your email" path:
  // /register?email=...&step=verify goes straight to code entry.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const em = params.get("email");
    if (em) setEmail(em);
    if (params.get("step") === "verify") setStep("code");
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

  const submitRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setNotice("");
    if (fullName.trim().length < 2) { setError("Enter your full name."); return; }
    if (!email.trim().includes("@")) { setError("Enter your email address."); return; }
    if (password !== confirm) { setError("Passwords do not match."); return; }
    setLoading(true);
    try {
      const r = await api.register(fullName.trim(), email.trim().toLowerCase(), password);
      setNotice(r.message);
      setStep("code");
      startCooldown();
    } catch (err) {
      setError(errorMessage(err, "Could not create your account. Try again."));
    } finally {
      setLoading(false);
    }
  };

  const submitCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setNotice("");
    if (!/^\d{6}$/.test(code.trim())) { setError("Enter the 6-digit code from your email."); return; }
    setLoading(true);
    try {
      await api.verifyEmail(email.trim().toLowerCase(), code.trim());
      router.push("/login?verified=1");
    } catch (err) {
      setError(errorMessage(err, "That code is invalid or expired. Request a new code and try again."));
    } finally {
      setLoading(false);
    }
  };

  const resend = async () => {
    if (cooldown > 0 || loading) return;
    setError(""); setNotice("");
    setLoading(true);
    try {
      const r = await api.resendVerification(email.trim().toLowerCase());
      setNotice(r.message);
      startCooldown();
    } catch (err) {
      setError(errorMessage(err, "Could not resend the code. Try again in a minute."));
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
              Account creation needs the live backend, which is not connected in
              this build. <Link href="/login" className="font-medium text-emerald-700 hover:underline">Back to sign in</Link>
            </p>
          ) : step === "form" ? (
            <form onSubmit={submitRegister} className="space-y-4">
              <h1 className="text-lg font-bold text-navy-900">Create account</h1>
              <Field label="Full name">
                <input className={inputCls} value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Your full name" autoComplete="name" disabled={loading} />
              </Field>
              <Field label="Email">
                <input className={inputCls} type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" disabled={loading} />
              </Field>
              <Field label="Password" hint="At least 12 characters, with upper + lower case, a digit and a special character.">
                <div className="relative">
                  <input className={`${inputCls} pr-11`} type={showPw ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Choose a password" autoComplete="new-password" disabled={loading} />
                  <button type="button" onClick={() => setShowPw(!showPw)} className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink" aria-label={showPw ? "Hide password" : "Show password"}>
                    {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </Field>
              <Field label="Confirm password">
                <input className={inputCls} type={showPw ? "text" : "password"} value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="Repeat your password" autoComplete="new-password" disabled={loading} />
              </Field>
              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              {notice ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p> : null}
              <Btn type="submit" className="w-full justify-center" disabled={loading}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserPlus className="h-4 w-4" />}
                {loading ? "Creating account…" : "Create account"}
              </Btn>
              <p className="text-center text-sm text-muted">
                Already have an account? <Link href="/login" className="font-medium text-emerald-700 hover:underline">Sign in</Link>
              </p>
            </form>
          ) : (
            <form onSubmit={submitCode} className="space-y-4">
              <h1 className="text-lg font-bold text-navy-900">Verify your email</h1>
              <p className="text-sm text-muted">
                We sent a 6-digit code to <strong className="text-navy-900">{email}</strong>.
                Enter it below — it expires in 15 minutes.
              </p>
              <Field label="Verification code">
                <input className={`${inputCls} font-mono tracking-[0.3em]`} value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  placeholder="123456" inputMode="numeric" autoComplete="one-time-code"
                  disabled={loading} autoFocus />
              </Field>
              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              {notice ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p> : null}
              <Btn type="submit" className="w-full justify-center" disabled={loading}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <MailCheck className="h-4 w-4" />}
                {loading ? "Verifying…" : "Verify email"}
              </Btn>
              <p className="text-center text-sm text-muted">
                Didn&apos;t get the code?{" "}
                <button type="button" onClick={resend} disabled={cooldown > 0 || loading}
                  className="font-medium text-emerald-700 hover:underline disabled:cursor-not-allowed disabled:opacity-50">
                  {cooldown > 0 ? `Resend code (${cooldown}s)` : "Resend code"}
                </button>
              </p>
              <p className="text-center text-sm text-muted">
                Already have an account? <Link href="/login" className="font-medium text-emerald-700 hover:underline">Sign in</Link>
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
