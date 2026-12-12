"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Image from "next/image";
import { useStore, type DemoAccount } from "@/lib/store";
import { isLiveBackend, isDemoMode, api as apiClient } from "@/lib/api-client";
import { Card, Btn, Field, inputCls } from "@/components/ui";
import { LogIn, ShieldAlert, Eye, EyeOff, Loader2 } from "lucide-react";

export default function LoginPage() {
  const store = useStore();
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [picked, setPicked] = useState("");
  const [loading, setLoading] = useState(false);
  const [forgot, setForgot] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotMsg, setForgotMsg] = useState("");
  // Live-mode MFA step: set when the backend challenges the login for a
  // second factor (admin / BASR / ORIC roles with TOTP enrolled).
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [totp, setTotp] = useState("");
  // Self-signup account whose email is not verified yet (403 from login).
  const [emailNotVerified, setEmailNotVerified] = useState(false);
  const [verifiedNotice, setVerifiedNotice] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);
  useEffect(() => {
    if (!isDemoMode) return;
    void import("@/lib/seed").then((m) => setDemoAccounts(m.DEMO_ACCOUNTS));
  }, []);

  useEffect(() => {
    // Arriving from /register after a successful verification.
    if (new URLSearchParams(window.location.search).get("verified") === "1") {
      setVerifiedNotice(true);
    }
  }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (isLiveBackend) {
      // REAL login: email + password against POST /api/v1/auth/login (JWT).
      // demo123 is NOT a login path in live mode.
      if (!username.trim().includes("@")) { setError("Enter your university email address."); return; }
      if (!password) { setError("Enter your password."); return; }
      setLoading(true);
      const r = await store.loginLive(username, password);
      if (r.ok) {
        await store.syncLiveData();
        router.push("/dashboard");
      } else if (r.mfaRequired && r.mfaToken) {
        // Password accepted; the account requires a TOTP code.
        setMfaToken(r.mfaToken);
        setTotp("");
        setLoading(false);
      } else if (r.emailNotVerified) {
        setLoading(false);
        setEmailNotVerified(true);
        setError(r.error ?? "Please verify your email first.");
      } else {
        setLoading(false);
        setError(r.error ?? "Login failed.");
      }
      return;
    }
    if (!username.trim()) { setError("Enter a demo account username (for example basr, stu1 or sup1)."); return; }
    if (!password) { setError("Enter the demo password (demo123)."); return; }
    setLoading(true);
    setTimeout(() => {
      const r = store.login(username, password, demoAccounts);
      setLoading(false);
      if (r.ok) router.push("/dashboard");
      else setError(r.error ?? "Login failed.");
    }, 450);
  };

  const mfaSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mfaToken) return;
    if (!/^\d{6}$/.test(totp.trim())) { setError("Enter the 6-digit code from your authenticator app."); return; }
    setError("");
    setLoading(true);
    const r = await store.verifyMfaLive(mfaToken, totp.trim(), username);
    if (r.ok) {
      await store.syncLiveData();
      router.push("/dashboard");
    } else {
      setLoading(false);
      setError(r.error ?? "Two-factor verification failed.");
    }
  };

  const forgotSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!forgotEmail.includes("@")) { setForgotMsg("Enter a valid email address."); return; }
    if (isLiveBackend) { setForgotMsg("Password reset is not available in this build yet — contact your university admin to reset your password. No reset link was sent."); return; }
    setForgotMsg("Demo only: password reset is not available in this build — email is NOT configured and no reset link was sent. All demo accounts use the password demo123.");
  };

  // Unverified self-signup account: resend the code, then go to code entry.
  const goVerify = async () => {
    setLoading(true);
    try { await apiClient.resendVerification(username.trim().toLowerCase()); } catch { /* code screen still lets them resend */ }
    router.push(`/register?email=${encodeURIComponent(username.trim().toLowerCase())}&step=verify`);
  };

  const roles = demoAccounts.filter((a) => !a.username.startsWith("stu") && !a.username.startsWith("sup"));
  const students = demoAccounts.filter((a) => a.username.startsWith("stu"));
  const supervisors = demoAccounts.filter((a) => a.username.startsWith("sup"));

  return (
    <div className="flex min-h-screen flex-col bg-navy-900">
      <div className="bg-gold px-3 py-1 text-center text-[11px] font-semibold leading-tight text-navy-950">
        {isDemoMode ? "DEMO — fictional data, demo auth only. Prototype — Proposed for Ghazi University." : "Prototype — Proposed for Ghazi University."}
      </div>
      <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col items-center justify-center gap-6 px-4 py-10">
        <div className="flex flex-col items-center text-center">
          <Image src="/gu-logo.png" alt="Ghazi University emblem — authentic logo from gudgk.edu.pk" width={84} height={78} className="h-[78px] w-auto object-contain" priority />
          <p className="mt-4 text-2xl font-bold text-white">GU ThesisTrack</p>
          <p className="mt-1 text-sm text-slate-300">Research Lifecycle &amp; Thesis Governance</p>
          <p className="mt-2 inline-block rounded-full bg-gold/20 px-3 py-1 text-xs font-semibold text-gold-light">Prototype — Proposed for Ghazi University</p>
        </div>

        <Card className="w-full max-w-md p-6">
          {!isDemoMode ? null : (
            <div className="mb-4 flex items-start gap-2 rounded-lg border border-[#F3C48F] bg-[#FDF1E4] px-3 py-2.5 text-sm text-[#A34E08]">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <span><strong>DEMO AUTH — not real authentication.</strong> Pick any demo account below; the password for every demo account is <code className="font-mono font-bold">demo123</code>.</span>
            </div>
          )}
          {!forgot ? (
            mfaToken ? (
            <form onSubmit={mfaSubmit} className="space-y-4">
              <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                Password accepted. Enter the 6-digit code from your authenticator app to finish signing in as <strong>{username}</strong>.
              </p>
              <Field label="Authenticator code">
                <input className={`${inputCls} font-mono tracking-[0.3em]`} value={totp} onChange={(e) => setTotp(e.target.value.replace(/\D/g, "").slice(0, 6))} placeholder="123456" inputMode="numeric" autoComplete="one-time-code" disabled={loading} autoFocus />
              </Field>
              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              <Btn type="submit" className="w-full justify-center" disabled={loading}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <LogIn className="h-4 w-4" />}
                {loading ? "Verifying…" : "Verify and sign in"}
              </Btn>
              <p className="text-center text-sm">
                <button type="button" onClick={() => { setMfaToken(null); setTotp(""); setError(""); }} className="font-medium text-emerald-700 hover:underline">Back to password sign in</button>
              </p>
            </form>
            ) : (
            <form onSubmit={submit} className="space-y-4">
              <Field label={isDemoMode ? "Demo account (username)" : "Email"}>
                <input className={inputCls} value={username} onChange={(e) => setUsername(e.target.value)} placeholder={isDemoMode ? "e.g. basr, stu1, sup1" : "you@gudgk.edu.pk"} autoComplete="username" disabled={loading} />
              </Field>
              <Field label="Password">
                <div className="relative">
                  <input className={`${inputCls} pr-11`} type={showPw ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder={isDemoMode ? "demo123" : "Your account password"} autoComplete="current-password" disabled={loading} />
                  <button type="button" onClick={() => setShowPw(!showPw)} className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink" aria-label={showPw ? "Hide password" : "Show password"}>
                    {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </Field>
              {verifiedNotice ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">Email verified — you can now sign in.</p> : null}
              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              {emailNotVerified ? (
                <Btn type="button" variant="secondary" className="w-full justify-center" disabled={loading} onClick={goVerify}>
                  Resend verification code
                </Btn>
              ) : null}
              <Btn type="submit" className="w-full justify-center" disabled={loading}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <LogIn className="h-4 w-4" />}
                {loading ? "Signing in…" : isDemoMode ? "Sign in (demo)" : "Sign in"}
              </Btn>
              <p className="text-center text-sm">
                <button type="button" onClick={() => setForgot(true)} className="font-medium text-emerald-700 hover:underline">Forgot password?</button>
              </p>
              {isLiveBackend ? (
                <p className="text-center text-sm text-muted">
                  New here? <Link href="/register" className="font-medium text-emerald-700 hover:underline">Create account</Link>
                </p>
              ) : null}
            </form>
            )
          ) : (
            <form onSubmit={forgotSubmit} className="space-y-4">
              <p className="text-sm text-muted">{isLiveBackend ? "Password reset is not available in this build — contact your university admin to reset your password." : "Password reset is not available in this demo — email is NOT configured. Enter your email to see the demo notice."}</p>
              <Field label="Email">
                <input className={inputCls} type="email" value={forgotEmail} onChange={(e) => setForgotEmail(e.target.value)} placeholder="you@example.com" />
              </Field>
              {forgotMsg ? <p role="alert" className="rounded-lg bg-[#FDF1E4] px-3 py-2 text-sm text-[#A34E08]">{forgotMsg}</p> : null}
              <Btn type="submit" className="w-full justify-center">{isLiveBackend ? "Request reset" : "Request reset (demo)"}</Btn>
              <p className="text-center text-sm"><button type="button" onClick={() => { setForgot(false); setForgotMsg(""); }} className="font-medium text-emerald-700 hover:underline">Back to sign in</button></p>
            </form>
          )}
          <p className="mt-3 text-center text-xs text-muted">
            <Link href="/" className="text-emerald-700 hover:underline">Back to landing</Link>{isLiveBackend ? <> · <Link href="/register" className="text-emerald-700 hover:underline">Create account</Link></> : " · No real accounts exist in this demo."}
          </p>
        </Card>

        {isDemoMode ? (
          <div className="w-full max-w-5xl space-y-4">
          <div>
            <p className="mb-2 text-sm font-semibold text-white">12 demo roles — tap to fill the username</p>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {roles.map((a) => (
                <button key={a.username} type="button"
                  onClick={() => { setUsername(a.username); setPassword("demo123"); setPicked(a.username); setError(""); }}
                  className={`rounded-xl border bg-white px-4 py-3 text-left shadow-sm transition hover:border-emerald-600 ${picked === a.username ? "border-emerald-700 ring-2 ring-emerald-200" : "border-line"}`}>
                  <span className="block text-sm font-semibold text-navy-900">{a.roleLabel}</span>
                  <span className="block text-xs text-muted">{a.name}</span>
                  <span className="mt-1 block font-mono text-xs text-emerald-700">{a.username} / demo123</span>
                </button>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-2 text-sm font-semibold text-white">Supervisor accounts (sup1–sup8)</p>
            <div className="flex flex-wrap gap-2">
              {supervisors.map((a) => (
                <button key={a.username} type="button" onClick={() => { setUsername(a.username); setPassword("demo123"); setPicked(a.username); }}
                  className="rounded-full border border-line bg-white px-3 py-1.5 font-mono text-xs text-navy-900 hover:border-emerald-600">{a.username} — {a.name}</button>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-2 text-sm font-semibold text-white">Student accounts (stu1–stu25)</p>
            <div className="flex flex-wrap gap-2">
              {students.map((a) => (
                <button key={a.username} type="button" onClick={() => { setUsername(a.username); setPassword("demo123"); setPicked(a.username); }}
                  className="rounded-full border border-line bg-white px-3 py-1.5 font-mono text-xs text-navy-900 hover:border-emerald-600">{a.username} — {a.name}</button>
              ))}
            </div>
          </div>
          </div>
        ) : null}
      </div>
      <footer className="px-4 py-4 text-center text-xs text-slate-400">
        GU ThesisTrack — Research Lifecycle &amp; Thesis Governance · Prototype — Proposed for Ghazi University · Pilot build — live database, no student records yet.
      </footer>
    </div>
  );
}
