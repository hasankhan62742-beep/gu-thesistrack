"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Shell from "@/components/Shell";
import { useStore } from "@/lib/store";
import { api, ApiError, isLiveBackend } from "@/lib/api-client";
import { Card, Btn, Field, inputCls } from "@/components/ui";
import { KeyRound, Eye, EyeOff, Loader2, CheckCircle2 } from "lucide-react";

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

/** Mirrors the backend strong-password policy (backend/app/passwords.py). */
function policyProblem(pw: string): string | null {
  if (pw.length < 12) return "New password must be at least 12 characters long.";
  if (!/[A-Z]/.test(pw)) return "New password must contain at least one upper-case letter.";
  if (!/[a-z]/.test(pw)) return "New password must contain at least one lower-case letter.";
  if (!/[0-9]/.test(pw)) return "New password must contain at least one digit.";
  if (!/[^A-Za-z0-9]/.test(pw)) return "New password must contain at least one special character.";
  return null;
}

export default function ChangePasswordPage() {
  const store = useStore();
  const router = useRouter();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [loading, setLoading] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  const signOutToLogin = () => {
    // The backend revoked every session on password change; clear the
    // local session too (logout tolerates the already-revoked token).
    store.logout();
    router.replace("/login");
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!current) { setError("Enter your current password."); return; }
    if (next === current) { setError("New password must be different from your current password."); return; }
    const problem = policyProblem(next);
    if (problem) { setError(problem); return; }
    if (next !== confirm) { setError("New passwords do not match."); return; }
    setLoading(true);
    try {
      await api.changePassword(current, next);
      setDone(true);
      timer.current = setTimeout(signOutToLogin, 3000);
    } catch (err) {
      setError(errorMessage(err, "Could not change your password. Try again."));
    } finally {
      setLoading(false);
    }
  };

  const pwField = (
    label: string,
    value: string,
    setValue: (v: string) => void,
    placeholder: string,
    autoComplete: string,
    hint?: string,
  ) => (
    <Field label={label} hint={hint}>
      <div className="relative">
        <input className={`${inputCls} pr-11`} type={showPw ? "text" : "password"}
          value={value} onChange={(e) => setValue(e.target.value)}
          placeholder={placeholder} autoComplete={autoComplete} disabled={loading} />
        <button type="button" onClick={() => setShowPw(!showPw)}
          className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink"
          aria-label={showPw ? "Hide passwords" : "Show passwords"}>
          {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
    </Field>
  );

  return (
    <Shell>
      <div className="mx-auto w-full max-w-md">
        <h1 className="mb-1 text-xl font-bold text-navy-900">Change password</h1>
        <p className="mb-4 text-sm text-muted">
          Signed in as {store.user?.email}. After changing, you will be signed
          out everywhere and must sign in again with the new password.
        </p>
        <Card className="p-6">
          {!isLiveBackend ? (
            <p className="text-sm text-muted">
              Password change needs the live backend, which is not connected
              in this demo build. Sign in on the live site to change your
              password.
            </p>
          ) : done ? (
            <div className="space-y-4">
              <p role="status" className="flex items-start gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                Password changed. Please sign in again with your new password.
              </p>
              <Btn type="button" className="w-full justify-center" onClick={signOutToLogin}>
                Sign in again
              </Btn>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              {pwField("Current password", current, setCurrent, "Your current password", "current-password")}
              {pwField("New password", next, setNext, "Choose a new password", "new-password",
                "At least 12 characters, with upper + lower case, a digit and a special character.")}
              {pwField("Confirm new password", confirm, setConfirm, "Repeat the new password", "new-password")}
              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              <Btn type="submit" className="w-full justify-center" disabled={loading}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />}
                {loading ? "Changing password…" : "Change password"}
              </Btn>
            </form>
          )}
        </Card>
      </div>
    </Shell>
  );
}
