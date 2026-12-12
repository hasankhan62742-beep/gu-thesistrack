"use client";
import { useEffect, useRef, useState } from "react";
import Shell from "@/components/Shell";
import { useStore } from "@/lib/store";
import {
  api, ApiError, isLiveBackend,
  type FacultyWithDepartments, type UserProfile,
} from "@/lib/api-client";
import { Card, CardHeader, Btn, Badge, Field, inputCls } from "@/components/ui";
import { Camera, Loader2, CheckCircle2, Save, Trash2 } from "lucide-react";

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

/** Resize the chosen picture in the browser (max 256×256, JPEG) so the
 *  upload stays small; the server re-checks type and size. */
function fileToAvatarDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const scale = Math.min(1, 256 / Math.max(img.width, img.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(img.width * scale));
      canvas.height = Math.max(1, Math.round(img.height * scale));
      const ctx = canvas.getContext("2d");
      if (!ctx) { reject(new Error("Could not process that image.")); return; }
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      resolve(canvas.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("That file could not be read as an image. Choose a JPEG or PNG picture."));
    };
    img.src = url;
  });
}

export default function ProfilePage() {
  const store = useStore();
  const role = store.user?.role;
  const isAdmin = role === "super_admin" || role === "university_admin";
  const showStudentFields = isAdmin || role === "student";
  const showDesignation = isAdmin || role !== "student";

  const [loading, setLoading] = useState(isLiveBackend);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [intakeNote, setIntakeNote] = useState("");
  const [faculties, setFaculties] = useState<FacultyWithDepartments[]>([]);
  const [fullName, setFullName] = useState("");
  const [facultyId, setFacultyId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [semester, setSemester] = useState("");
  const [designation, setDesignation] = useState("");
  const [registrationNumber, setRegistrationNumber] = useState("");
  const [avatar, setAvatar] = useState<string | null>(null);
  const [mfaEnabled, setMfaEnabled] = useState<boolean | null>(null);
  const [mfaPassword, setMfaPassword] = useState("");
  const [mfaSecret, setMfaSecret] = useState<{ secret: string; otpauth_url: string; recovery_codes: string[] } | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [mfaMsg, setMfaMsg] = useState("");
  const [mfaBusy, setMfaBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!isLiveBackend) return;
    let cancelled = false;
    Promise.all([api.me().then((me) => { setMfaEnabled(Boolean(me.mfa_enabled)); return me; }), api.listDepartments()])
      .then(([me, facs]) => {
        if (cancelled) return;
        const p: UserProfile = me.profile;
        setFullName(me.full_name ?? "");
        setFacultyId(p.faculty_id ?? "");
        setDepartmentId(p.department_id ?? "");
        setSemester(p.semester ? String(p.semester) : "");
        setDesignation(p.designation ?? "");
        setRegistrationNumber(p.registration_number ?? "");
        setAvatar(p.avatar_data_url ?? null);
        setFaculties(facs);
      })
      .catch((e) => { if (!cancelled) setError(errorMessage(e, "Could not load your profile.")); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  const departments = faculties.find((f) => f.id === facultyId)?.departments ?? [];
  const initials = (fullName || store.user?.name || "?")
    .split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();

  const pickPhoto = async (file: File | undefined) => {
    if (!file) return;
    setError(""); setSaved(false);
    if (!["image/jpeg", "image/png"].includes(file.type)) {
      setError("Profile picture must be a JPEG or PNG image.");
      return;
    }
    try {
      setAvatar(await fileToAvatarDataUrl(file));
    } catch (e) {
      setError(errorMessage(e, "Could not process that image."));
    }
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setSaved(false);
    if (!fullName.trim()) { setError("Enter your name."); return; }
    setSaving(true);
    try {
      // Only send the fields this role sees, so saving never clears a
      // value that is simply not shown (e.g. after a role change).
      const me = await api.updateProfile({
        full_name: fullName.trim(),
        faculty_id: facultyId || null,
        department_id: departmentId || null,
        ...(showStudentFields
          ? {
              semester: semester ? Number(semester) : null,
              registration_number: registrationNumber.trim() || null,
            }
          : {}),
        ...(showDesignation
          ? { designation: designation.trim() || null }
          : {}),
        avatar_data_url: avatar,
      });
      setFullName(me.full_name ?? fullName);
      // Top bar picture/designation update immediately, no re-login.
      void store.refreshIdentity(me);
      // Intake: tell the user exactly where their research record stands.
      const stu = me.intake?.student;
      const sup = me.intake?.supervisor;
      if (stu) {
        setIntakeNote(stu.profile_complete
          ? stu.active_case_ref
            ? `Your student record is ready and case ${stu.active_case_ref} is active.`
            : "Your student record is ready — you can now start your research case from the dashboard."
          : `To start a research case, still add: ${stu.missing_fields.join(", ")}.`);
      } else if (sup) {
        setIntakeNote(sup.profile_complete
          ? "Your supervisor record is ready — coordinators can now assign you to cases."
          : `To be assignable as a supervisor, still add: ${sup.missing_fields.join(", ")}.`);
      } else {
        setIntakeNote("");
      }
      setSaved(true);
    } catch (err) {
      setError(errorMessage(err, "Could not save your profile. Try again."));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Shell>
      <div className="mx-auto w-full max-w-xl">
        <h1 className="mb-1 text-xl font-bold text-navy-900">My profile</h1>
        <p className="mb-4 text-sm text-muted">
          Build your profile — your name, faculty and department
          {showStudentFields ? ", registration number and semester" : ""}
          {showDesignation ? " and your designation" : ""}. The university
          admin can see these details.
        </p>
        <Card className="p-6">
          {!isLiveBackend ? (
            <p className="text-sm text-muted">
              Profiles need the live backend, which is not connected in this
              demo build. Sign in on the live site to build your profile.
            </p>
          ) : loading ? (
            <p className="flex items-center gap-2 text-sm text-muted">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading your profile…
            </p>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              <div className="flex items-center gap-4">
                {avatar ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={avatar} alt="Your profile picture"
                    className="h-20 w-20 rounded-full object-cover" />
                ) : (
                  <span className="flex h-20 w-20 items-center justify-center rounded-full bg-emerald-700 text-2xl font-bold text-white">
                    {initials}
                  </span>
                )}
                <div className="space-y-2">
                  <input ref={fileRef} type="file" accept="image/jpeg,image/png"
                    className="hidden" aria-label="Choose profile picture"
                    onChange={(e) => { void pickPhoto(e.target.files?.[0]); e.target.value = ""; }} />
                  <Btn type="button" variant="secondary" disabled={saving}
                    onClick={() => fileRef.current?.click()}>
                    <Camera className="h-4 w-4" /> {avatar ? "Change photo" : "Add photo"}
                  </Btn>
                  {avatar ? (
                    <Btn type="button" variant="secondary" disabled={saving}
                      onClick={() => setAvatar(null)}>
                      <Trash2 className="h-4 w-4" /> Remove photo
                    </Btn>
                  ) : null}
                  <p className="text-xs text-muted">JPEG or PNG. It is resized automatically.</p>
                </div>
              </div>

              <Field label="Full name">
                <input className={inputCls} value={fullName} disabled={saving}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Your full name" autoComplete="name" />
              </Field>

              {showStudentFields ? (
                <Field label="Registration number">
                  <input className={inputCls} value={registrationNumber} disabled={saving}
                    onChange={(e) => setRegistrationNumber(e.target.value)}
                    placeholder="e.g. 2024-GU-1234" />
                </Field>
              ) : null}

              <Field label="Faculty">
                <select className={inputCls} value={facultyId} disabled={saving}
                  onChange={(e) => { setFacultyId(e.target.value); setDepartmentId(""); }}>
                  <option value="">Select faculty…</option>
                  {faculties.map((f) => (
                    <option key={f.id} value={f.id}>{f.name}</option>
                  ))}
                </select>
              </Field>

              <Field label="Department">
                <select className={inputCls} value={departmentId} disabled={saving || !facultyId}
                  onChange={(e) => setDepartmentId(e.target.value)}>
                  <option value="">{facultyId ? "Select department…" : "Select a faculty first"}</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
              </Field>

              {showStudentFields ? (
                <Field label="Semester">
                  <select className={inputCls} value={semester} disabled={saving}
                    onChange={(e) => setSemester(e.target.value)}>
                    <option value="">Select semester…</option>
                    {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => (
                      <option key={n} value={n}>Semester {n}</option>
                    ))}
                  </select>
                </Field>
              ) : null}

              {showDesignation ? (
                <Field label="Designation">
                  <input className={inputCls} value={designation} disabled={saving}
                    onChange={(e) => setDesignation(e.target.value)}
                    placeholder="e.g. Assistant Professor" />
                </Field>
              ) : null}

              {error ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
              {saved ? (
                <p role="status" className="flex items-start gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>Profile saved.{intakeNote ? ` ${intakeNote}` : ""}</span>
                </p>
              ) : null}
              <Btn type="submit" className="w-full justify-center" disabled={saving}>
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                {saving ? "Saving…" : "Save profile"}
              </Btn>
            </form>
          )}
        </Card>

        {isLiveBackend ? (
          <Card className="mt-4">
            <CardHeader title="Two-factor authentication (MFA)"
              sub="Protect your account with an authenticator app code at sign-in"
              action={mfaEnabled === null ? undefined : <Badge tone={mfaEnabled ? "green" : "amber"}>{mfaEnabled ? "Enabled" : "Not enabled"}</Badge>} />
            <div className="space-y-3 px-5 py-4">
              {mfaMsg ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{mfaMsg}</p> : null}
              {!mfaEnabled && !mfaSecret ? (
                <>
                  <Field label="Confirm your password to start MFA setup">
                    <input className={inputCls} type="password" value={mfaPassword} onChange={(e) => setMfaPassword(e.target.value)} autoComplete="current-password" />
                  </Field>
                  <Btn disabled={mfaBusy || !mfaPassword} onClick={async () => {
                    setMfaBusy(true); setMfaMsg("");
                    try { setMfaSecret(await api.mfaSetup(mfaPassword)); }
                    catch (e) { setMfaMsg(errorMessage(e, "Could not start MFA setup.")); }
                    finally { setMfaBusy(false); }
                  }}>{mfaBusy ? "Starting…" : "Start MFA setup"}</Btn>
                </>
              ) : null}
              {mfaSecret ? (
                <>
                  <p className="text-sm text-navy-900">Add this secret to your authenticator app (Google Authenticator, Authy, etc.), then enter the 6-digit code it shows:</p>
                  <p className="break-all rounded-lg bg-slate-50 px-3 py-2 font-mono text-sm">{mfaSecret.secret}</p>
                  <p className="text-sm text-muted">Save these one-time recovery codes somewhere safe — each works once if you lose your phone:</p>
                  <p className="break-all rounded-lg bg-[#FDF1E4] px-3 py-2 font-mono text-sm text-[#A34E08]">{mfaSecret.recovery_codes.join("  ")}</p>
                  <Field label="6-digit code from your authenticator app">
                    <input className={inputCls} inputMode="numeric" value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="123456" />
                  </Field>
                  <Btn disabled={mfaBusy || mfaCode.trim().length < 6} onClick={async () => {
                    setMfaBusy(true); setMfaMsg("");
                    try {
                      await api.mfaVerifySetup(mfaCode.trim());
                      setMfaEnabled(true); setMfaSecret(null); setMfaPassword(""); setMfaCode("");
                      setMfaMsg("Two-factor authentication is now enabled. You will be asked for a code at sign-in.");
                    } catch (e) { setMfaMsg(errorMessage(e, "That code did not verify. Try the current code from your app.")); }
                    finally { setMfaBusy(false); }
                  }}>{mfaBusy ? "Verifying…" : "Verify and enable MFA"}</Btn>
                </>
              ) : null}
              {mfaEnabled ? (
                <>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Field label="Password">
                      <input className={inputCls} type="password" value={mfaPassword} onChange={(e) => setMfaPassword(e.target.value)} autoComplete="current-password" />
                    </Field>
                    <Field label="Current authenticator code">
                      <input className={inputCls} inputMode="numeric" value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="123456" />
                    </Field>
                  </div>
                  <Btn variant="danger" disabled={mfaBusy || !mfaPassword || mfaCode.trim().length < 6} onClick={async () => {
                    setMfaBusy(true); setMfaMsg("");
                    try {
                      await api.mfaDisable(mfaPassword, mfaCode.trim());
                      setMfaEnabled(false); setMfaPassword(""); setMfaCode("");
                      setMfaMsg("Two-factor authentication disabled.");
                    } catch (e) { setMfaMsg(errorMessage(e, "Could not disable MFA.")); }
                    finally { setMfaBusy(false); }
                  }}>{mfaBusy ? "Disabling…" : "Disable MFA"}</Btn>
                </>
              ) : null}
            </div>
          </Card>
        ) : null}
      </div>
    </Shell>
  );
}
