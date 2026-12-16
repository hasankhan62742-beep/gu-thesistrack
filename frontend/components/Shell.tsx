// Authenticated app shell: collapsible role-aware sidebar + top bar
// (breadcrumbs, global search, notifications, session, profile menu).
// Brand: GU ThesisTrack — Research Lifecycle & Thesis Governance.
// Prototype — Proposed for Ghazi University. Logo: authentic GU emblem,
// public/gu-logo.png (official gudgk.edu.pk file, unmodified).
"use client";
import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { useStore, visibleCases, type DemoAccount } from "@/lib/store";
import { isLiveBackend, isDemoMode } from "@/lib/api-client";
import {
  installNotificationSoundUnlock, isNotificationSoundMuted,
  playNotificationChime, setNotificationSoundMuted,
} from "@/lib/notification-sound";
import type { RoleId, Tenant } from "@/lib/catalog";
import {
  LayoutDashboard, FolderKanban, FileText, Send, TrendingUp, GraduationCap,
  Landmark, BookOpen, UserCheck, Mic, ShieldCheck, Fingerprint, Bell, LifeBuoy,
  BarChart3, Settings, ScrollText, BookMarked, FlaskConical, LogOut, RotateCcw,
  Users, Building2, Route, ClipboardList, CalendarDays, Gavel, FileCheck2,
  Search, ChevronLeft, ChevronRight, ChevronDown, Menu, Lock, X, KeyRound,
  UserRound, Volume2, VolumeX,
} from "lucide-react";
import { Skeleton } from "@/components/ui";

interface NavItem { href: string; label: string; icon: React.ComponentType<{ className?: string }>; roles: RoleId[] | "all"; demoOnly?: boolean; }
interface NavGroup { title: string; items: NavItem[]; }

const ALL: RoleId[] = ["super_admin", "university_admin", "basr_director", "oric_admin", "dean", "hod", "coordinator", "supervisor", "co_supervisor", "external_examiner", "student", "coe_staff"];
const STAFF: RoleId[] = ["super_admin", "university_admin", "basr_director", "oric_admin", "dean", "hod", "coordinator"];
const GOV: RoleId[] = ["super_admin", "university_admin", "basr_director", "coordinator", "hod", "dean"];
const EXAM: RoleId[] = ["super_admin", "university_admin", "basr_director", "coordinator", "coe_staff", "supervisor", "external_examiner"];

const NAV_GROUPS: NavGroup[] = [
  {
    title: "Overview",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, roles: "all" },
      { href: "/cases", label: "My Research", icon: FolderKanban, roles: "all" },
      { href: "/journey", label: "Research Pipeline", icon: Route, roles: "all" },
    ],
  },
  {
    title: "Research Management",
    items: [
      { href: "/students", label: "Students", icon: Users, roles: STAFF },
      { href: "/supervisor", label: "Supervisors", icon: GraduationCap, roles: ["super_admin", "university_admin", "dean", "hod", "coordinator", "supervisor", "co_supervisor"] },
      { href: "/departments", label: "Departments", icon: Building2, roles: STAFF },
      { href: "/proposals", label: "Proposals", icon: ClipboardList, roles: ["super_admin", "university_admin", "basr_director", "dean", "hod", "coordinator", "supervisor", "student"] },
      { href: "/submissions", label: "Thesis Submissions", icon: FileText, roles: "all" },
    ],
  },
  {
    title: "BASR & Governance",
    items: [
      { href: "/basr", label: "BASR Workspace", icon: Landmark, roles: GOV },
      { href: "/basr/meetings", label: "Meetings", icon: CalendarDays, roles: GOV },
      { href: "/basr/queue", label: "Approval Queue", icon: Gavel, roles: GOV },
      { href: "/basr/decisions", label: "Decisions & Minutes", icon: FileCheck2, roles: GOV },
      { href: "/policy", label: "Policy & Compliance", icon: BookMarked, roles: "all" },
    ],
  },
  {
    title: "Research Quality",
    items: [
      { href: "/compliance", label: "AI Compliance", icon: ShieldCheck, roles: "all" },
      { href: "/integrity", label: "Citation Verification", icon: Fingerprint, roles: "all" },
      { href: "/progress", label: "Research Progress", icon: TrendingUp, roles: "all" },
    ],
  },
  {
    title: "Examination",
    items: [
      { href: "/examiner", label: "Examiner Management", icon: UserCheck, roles: EXAM },
      { href: "/viva", label: "Viva Voce", icon: Mic, roles: EXAM },
    ],
  },
  {
    title: "Administration",
    items: [
      { href: "/reports", label: "Reports & Analytics", icon: BarChart3, roles: ["super_admin", "university_admin", "basr_director", "oric_admin", "dean", "hod", "coordinator"] },
      { href: "/documents", label: "Document Center", icon: FileText, roles: "all" },
      { href: "/notifications", label: "Notifications", icon: Bell, roles: "all" },
      { href: "/tickets", label: "Support Tickets", icon: LifeBuoy, roles: "all" },
      { href: "/audit", label: "Audit Logs", icon: ScrollText, roles: ["super_admin", "university_admin", "basr_director"] },
      { href: "/admin", label: "Admin", icon: Settings, roles: ["super_admin", "university_admin"] },
      { href: "/qa", label: "QA Checks", icon: FlaskConical, roles: "all", demoOnly: true },
      { href: "/docs", label: "Docs & Schema", icon: BookMarked, roles: "all" },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/profile", label: "My Profile", icon: UserRound, roles: "all" },
      { href: "/change-password", label: "Change Password", icon: KeyRound, roles: "all" },
    ],
  },
];

function canSee(item: NavItem, roles: string[]): boolean {
  return item.roles === "all" || item.roles.some((r) => roles.includes(r));
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const store = useStore();
  const pathname = usePathname();
  const router = useRouter();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);
  const [demoTenants, setDemoTenants] = useState<Tenant[]>([]);
  useEffect(() => {
    if (!isDemoMode) return;
    void import("@/lib/seed").then((m) => { setDemoAccounts(m.DEMO_ACCOUNTS); setDemoTenants(m.TENANTS); });
  }, []);
  const [searchFocus, setSearchFocus] = useState(false);
  const [soundMuted, setSoundMuted] = useState(false);
  useEffect(() => { setSoundMuted(isNotificationSoundMuted()); }, []);
  const toggleSound = () => {
    const next = !soundMuted;
    setSoundMuted(next);
    setNotificationSoundMuted(next);
    // Turning sound on also unlocks audio and confirms with a chime.
    if (!next) playNotificationChime();
  };
  const profileRef = useRef<HTMLDivElement>(null);
  const unread = store.notifications.filter((n) => !n.read).length;
  const role = store.user?.role;

  useEffect(() => {
    // Wait for session restore: on refresh the store starts empty and
    // rehydrates from storage a tick later — redirecting before that
    // sent every refresh to /login even with a valid session.
    if (store.hydrated && !store.user) router.replace("/login");
  }, [store.hydrated, store.user, router]);

  // Profile picture/designation for the top bar: populated at login and
  // after a profile save; after a page reload the avatar is missing
  // (never persisted), so fetch identity once from /auth/me.
  const identityFetched = useRef(false);
  useEffect(() => {
    if (isLiveBackend && store.user && store.user.avatarUrl === undefined && !identityFetched.current) {
      identityFetched.current = true;
      void store.refreshIdentity();
    }
  }, [store]);

  // Roles granted since login (e.g. by an admin in another tab/device)
  // must take effect without refresh or re-login: refresh the session
  // on navigation and when the tab regains focus, and refetch live data
  // on focus so buttons/capabilities reflect the current state.
  const lastFocusSync = useRef(0);
  useEffect(() => {
    if (isLiveBackend && store.user) void store.refreshSession();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);
  useEffect(() => {
    if (!isLiveBackend) return;
    const onFocus = () => {
      if (!store.user || Date.now() - lastFocusSync.current < 15000) return;
      lastFocusSync.current = Date.now();
      void store.syncLiveData();
    };
    const onVisible = () => { if (document.visibilityState === "visible") onFocus(); };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisible);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [store.user?.email]);

  // Notification chime: unlock audio on first interaction (browser
  // autoplay rule), then poll notifications every 30s while the tab is
  // visible so a new notification arrives with a sound, no refresh.
  useEffect(() => { installNotificationSoundUnlock(); }, []);
  useEffect(() => {
    if (!isLiveBackend || !store.user) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void store.pollNotifications();
    }, 30000);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [store.user?.email]);

  useEffect(() => {
    const close = (e: MouseEvent) => { if (profileRef.current && !profileRef.current.contains(e.target as Node)) setProfileOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const searchResults = useMemo(() => {
    if (!query.trim() || !store.user) return [];
    const q = query.toLowerCase();
    return visibleCases(store).filter((c) => (c.title + c.caseRef + c.studentName + c.researchArea).toLowerCase().includes(q)).slice(0, 6);
  }, [query, store]);

  const crumbs = useMemo(() => {
    const parts = pathname.split("/").filter(Boolean);
    const out: { label: string; href: string }[] = [{ label: "Home", href: "/dashboard" }];
    let acc = "";
    for (const p of parts) {
      acc += `/${p}`;
      const caseRef = store.cases.find((c) => c.id === p)?.caseRef;
      out.push({ label: caseRef ?? p.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()), href: acc });
    }
    return out;
  }, [pathname, store.cases]);

  if (!store.user) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-paper px-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-4 w-48" />
        <p className="text-sm text-muted">Loading your session…</p>
      </div>
    );
  }

  const sidebar = (
    <>
      <div className={`flex items-center gap-2 px-4 pb-4 pt-5 ${collapsed ? "justify-center px-2" : ""}`}>
        <Image src="/gu-logo.png" alt="Ghazi University emblem (authentic, from gudgk.edu.pk)" width={36} height={36} className="h-9 w-9 shrink-0 object-contain" />
        {!collapsed ? (
          <span className="min-w-0">
            <span className="block truncate text-[15px] font-bold leading-tight text-white">GU ThesisTrack</span>
            <span className="block text-[11px] leading-tight text-slate-400">Research Lifecycle &amp; Thesis Governance</span>
            <span className="mt-0.5 inline-block rounded bg-gold/20 px-1.5 py-0.5 text-[10px] font-semibold text-gold-light">Prototype — Proposed for Ghazi University</span>
          </span>
        ) : null}
      </div>
      <nav className="flex-1 overflow-y-auto overscroll-contain px-3 pb-4 [-webkit-overflow-scrolling:touch]">
        {NAV_GROUPS.map((g) => {
          const items = role ? g.items.filter((i) => canSee(i, store.user?.roles?.length ? store.user.roles : [role]) && (!i.demoOnly || isDemoMode)) : [];
          if (items.length === 0) return null;
          return (
            <div key={g.title} className="mb-4">
              {!collapsed ? <p className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{g.title}</p> : <div className="mx-2 mb-2 border-t border-navy-700" />}
              {items.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(item.href + "/"));
                return (
                  <Link key={`${g.title}-${item.href}-${item.label}`} href={item.href} title={item.label}
                    className={`mb-0.5 flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition ${active ? "bg-emerald-700 text-white" : "text-slate-300 hover:bg-navy-800 hover:text-white"} ${collapsed ? "justify-center px-2" : ""}`}>
                    <Icon className="h-4 w-4 shrink-0" />
                    {!collapsed ? <span className="truncate">{item.label}</span> : null}
                    {!collapsed && item.href === "/notifications" && unread > 0 ? (
                      <span className="ml-auto rounded-full bg-gold px-1.5 py-0.5 text-[10px] font-bold text-navy-900">{unread}</span>
                    ) : null}
                  </Link>
                );
              })}
            </div>
          );
        })}
        {role ? (
          <div className="rounded-lg border border-navy-700 px-3 py-2.5 text-[11px] leading-relaxed text-slate-400">
            {!collapsed ? (
              <>Signed in as <span className="break-words text-slate-200">{store.user.name}</span> ({store.user.roleLabel}). Items above are limited to what this role may access; other areas show a permission message when opened directly.</>
            ) : <Lock className="mx-auto h-4 w-4" />}
          </div>
        ) : null}
      </nav>
      <div className="border-t border-navy-800 px-4 py-3 text-[11px] leading-relaxed text-slate-400">
        {!collapsed ? (isLiveBackend ? "Live pilot — real database. Email verification is on. WhatsApp / Turnitin not configured yet." : isDemoMode ? "Demo mode — local data. WhatsApp / Email / Turnitin NOT configured." : "Backend not configured.") : null}
      </div>
    </>
  );

  return (
    <div className="flex min-h-screen bg-paper">
      <aside className={`fixed inset-y-0 left-0 z-30 hidden flex-col bg-navy-900 text-white transition-all md:flex ${collapsed ? "w-[68px]" : "w-64"}`}>
        {sidebar}
      </aside>
      {mobileOpen ? (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 flex w-72 flex-col bg-navy-900 text-white">
            <button onClick={() => setMobileOpen(false)} className="absolute right-3 top-4 rounded p-1 text-slate-300 hover:bg-navy-800" aria-label="Close menu"><X className="h-5 w-5" /></button>
            {sidebar}
          </aside>
        </div>
      ) : null}

      <div className={`flex min-h-screen flex-1 flex-col transition-all ${collapsed ? "md:pl-[68px]" : "md:pl-64"}`}>
        <div className="bg-gold px-3 py-1 text-center text-[11px] font-semibold leading-tight text-navy-950">
          {isLiveBackend ? "Prototype — Proposed for Ghazi University." : isDemoMode ? "DEMO — fictional data, demo auth only. Prototype — Proposed for Ghazi University. WhatsApp / Email / Turnitin NOT configured." : "Backend not configured — set NEXT_PUBLIC_API_URL. Prototype — Proposed for Ghazi University."}
        </div>
        <header className="sticky top-0 z-20 border-b border-line bg-white px-3 py-2 sm:px-4">
          <div className="flex items-center gap-2 sm:gap-3">
            <button className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-line text-ink hover:bg-paper md:hidden" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
            <button className="hidden rounded-lg border border-line p-2 text-ink hover:bg-paper md:block" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
              {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
            </button>
            <nav aria-label="Breadcrumb" className="hidden items-center gap-1 text-sm lg:flex">
              {crumbs.map((c, i) => (
                <span key={c.href} className="flex items-center gap-1">
                  {i > 0 ? <span className="text-muted">/</span> : null}
                  <Link href={c.href} className={i === crumbs.length - 1 ? "font-semibold text-ink" : "text-muted hover:text-ink"}>{c.label}</Link>
                </span>
              ))}
            </nav>

            <div className="relative ml-auto min-w-0 flex-1 sm:max-w-64">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
              <input
                className="w-full rounded-lg border border-line bg-white py-2 pl-9 pr-3 text-sm text-ink placeholder:text-muted"
                placeholder="Search cases…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onFocus={() => setSearchFocus(true)}
                onBlur={() => setTimeout(() => setSearchFocus(false), 150)}
                aria-label="Global search"
              />
              {searchFocus && query.trim() ? (
                <div className="absolute right-0 top-full z-30 mt-1 w-full overflow-hidden rounded-lg border border-line bg-white shadow-lg sm:w-80">
                  {searchResults.length === 0 ? (
                    <p className="px-4 py-3 text-sm text-muted">No cases match “{query}”.</p>
                  ) : searchResults.map((c) => (
                    <Link key={c.id} href={`/cases/${c.id}`} onClick={() => setQuery("")} className="block px-4 py-2.5 hover:bg-paper">
                      <span className="block text-sm font-medium text-ink">{c.title}</span>
                      <span className="block text-xs text-muted">{c.caseRef} · {c.studentName}</span>
                    </Link>
                  ))}
                  <Link href="/cases" onClick={() => setQuery("")} className="block border-t border-line bg-paper px-4 py-2 text-sm font-medium text-emerald-700">See all cases</Link>
                </div>
              ) : null}
            </div>

            <button type="button" onClick={toggleSound}
              className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-line text-ink hover:bg-paper"
              aria-label={soundMuted ? "Notification sound off — turn on" : "Notification sound on — turn off"}
              title={soundMuted ? "Notification sound: off" : "Notification sound: on"}>
              {soundMuted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
            </button>

            <Link href="/notifications" className="relative grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-line text-ink hover:bg-paper" aria-label={`Notifications, ${unread} unread`}>
              <Bell className="h-4 w-4" />
              {unread > 0 ? <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-danger text-[10px] font-bold text-white">{unread > 9 ? "9+" : unread}</span> : null}
            </Link>

            {isDemoMode ? (
              <>
                <select aria-label="Switch tenant" value={store.tenantId} onChange={(e) => store.switchTenant(e.target.value)}
                  className="rounded-lg border border-line bg-white px-2.5 py-2 text-xs font-medium text-ink">
                  {demoTenants.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
                <select aria-label="Switch demo role" value={store.user.username} onChange={(e) => store.switchRole(e.target.value, demoAccounts)}
                  className="rounded-lg border border-line bg-white px-2.5 py-2 text-xs font-medium text-ink">
                  {demoAccounts.map((a) => <option key={a.username} value={a.username}>{a.roleLabel} — {a.name}</option>)}
                </select>
              </>
            ) : null}

            {/* Static on mobile so the dropdown anchors to the full-width
                sticky header (never off-screen); relative from sm up. */}
            <div className="sm:relative" ref={profileRef}>
              <button onClick={() => setProfileOpen(!profileOpen)} className="flex shrink-0 items-center gap-2 rounded-lg border border-line px-2 py-1 text-xs font-medium text-ink hover:bg-paper" aria-label="Profile menu">
                {/* Identity: profile picture with the designation (or role)
                    blinking in GU orange directly below it, on every page. */}
                <span className="flex flex-col items-center gap-0.5">
                  {store.user.avatarUrl ? (
                    // Avatar is a data URL from the API — plain img, no optimizer.
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={store.user.avatarUrl} alt="" className="h-9 w-9 rounded-full object-cover ring-2 ring-gold" />
                  ) : (
                    <span className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-700 text-xs font-bold text-white ring-2 ring-gold">{store.user.name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase()}</span>
                  )}
                  <span className="motion-safe:identity-blink max-w-[84px] truncate rounded-full bg-gold px-1.5 py-px text-[10px] font-bold leading-tight text-navy-950">
                    {store.user.designation || store.user.roleLabel}
                  </span>
                </span>
                <span className="hidden text-left lg:block">
                  <span className="block max-w-[140px] truncate text-[13px] font-semibold leading-tight">{store.user.name}</span>
                  <span className="block text-[11px] leading-tight text-muted">{store.user.roleLabel}</span>
                </span>
                <ChevronDown className="h-3.5 w-3.5 shrink-0 text-muted" />
              </button>
              {profileOpen ? (
                <div className="absolute inset-x-4 top-full z-30 mt-1 overflow-hidden rounded-lg border border-line bg-white shadow-lg sm:inset-x-auto sm:right-0 sm:w-64 sm:max-w-[calc(100vw-2rem)]">
                  <div className="border-b border-line px-4 py-3">
                    <div className="flex items-center gap-3">
                      {store.user.avatarUrl ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={store.user.avatarUrl} alt="" className="h-11 w-11 shrink-0 rounded-full object-cover ring-2 ring-gold" />
                      ) : (
                        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-sm font-bold text-white ring-2 ring-gold">{store.user.name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase()}</span>
                      )}
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-ink">{store.user.name}</p>
                        <p className="truncate text-xs text-muted">{store.user.email}</p>
                        <p className="motion-safe:identity-blink mt-1 inline-block max-w-full truncate rounded-full bg-gold px-1.5 py-px text-[10px] font-bold leading-tight text-navy-950">{store.user.designation || store.user.roleLabel}</p>
                      </div>
                    </div>
                    <p className="mt-2 text-xs text-muted">{store.user.roleLabel} · {store.live ? "Live tenant" : store.tenantId === "gu-tenant-001" ? "Ghazi University" : "Demo University — North Campus (fictional)"}</p>
                    {isLiveBackend ? (
                      <p className="mt-1 inline-block rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">LIVE AUTH — real JWT session</p>
                    ) : (
                      <p className="mt-1 inline-block rounded bg-gold/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#A34E08]">DEMO AUTH — not real authentication</p>
                    )}
                  </div>
                  {isDemoMode ? (
                    <button onClick={() => { setProfileOpen(false); if (confirm("Clear all demo data? This empties the workspace — you can load demo data again afterwards.")) store.resetDemo(); }}
                      className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-ink hover:bg-paper">
                      <RotateCcw className="h-4 w-4" /> Reset demo data
                    </button>
                  ) : null}
                  <Link href="/profile" onClick={() => setProfileOpen(false)}
                    className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-ink hover:bg-paper">
                    <UserRound className="h-4 w-4" /> My profile
                  </Link>
                  <Link href="/change-password" onClick={() => setProfileOpen(false)}
                    className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-ink hover:bg-paper">
                    <KeyRound className="h-4 w-4" /> Change password
                  </Link>
                  <button onClick={() => { store.logout(); router.replace("/login"); }}
                    className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-danger hover:bg-paper">
                    <LogOut className="h-4 w-4" /> Sign out
                  </button>
                </div>
              ) : null}
            </div>

            <span className={`hidden shrink-0 rounded-full px-2.5 py-1 text-[11px] font-semibold sm:inline-block ${isLiveBackend ? "bg-emerald-100 text-emerald-800" : "bg-gold/15 text-[#A34E08]"}`}>
              {isLiveBackend ? "Live" : isDemoMode ? "Demo mode" : "Not configured"}
            </span>
          </div>
        </header>
        <main className="mx-auto w-full min-w-0 max-w-6xl flex-1 px-4 py-6">{children}</main>
        <footer className="border-t border-line bg-white px-4 py-3 text-center text-xs text-muted">
          GU ThesisTrack — Research Lifecycle &amp; Thesis Governance · Prototype — Proposed for Ghazi University · Signed in as {store.user.name} ({store.user.roleLabel}) · Pilot build — live database.
        </footer>
      </div>
    </div>
  );
}
