// Notification chime — a short, pleasant two-tone sound generated with
// WebAudio (no audio file, no external hotlink). Browsers block audio
// until the user interacts with the page, so the AudioContext is
// created/resumed on the first pointer/key interaction; after that a
// chime can play whenever a new notification arrives while the app is
// open. The user can mute it from the top bar; the choice persists.

const MUTE_KEY = "gu-thesistrack-notif-sound";

let ctx: AudioContext | null = null;
let unlockInstalled = false;

export function isNotificationSoundMuted(): boolean {
  try {
    return localStorage.getItem(MUTE_KEY) === "off";
  } catch {
    return false;
  }
}

export function setNotificationSoundMuted(muted: boolean): void {
  try {
    localStorage.setItem(MUTE_KEY, muted ? "off" : "on");
  } catch { /* storage blocked: choice lasts for this tab only */ }
}

function ensureContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  try {
    if (!ctx) {
      const AC = window.AudioContext
        || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
    }
    if (ctx.state === "suspended") void ctx.resume().catch(() => undefined);
    return ctx;
  } catch {
    return null;
  }
}

/** Call once when the app shell mounts: unlock audio on first interaction. */
export function installNotificationSoundUnlock(): void {
  if (typeof window === "undefined" || unlockInstalled) return;
  unlockInstalled = true;
  const unlock = () => { ensureContext(); };
  window.addEventListener("pointerdown", unlock, { once: true });
  window.addEventListener("keydown", unlock, { once: true });
}

/** Play the chime (unless muted). Safe to call anytime; silently does
 *  nothing if audio is still locked or unsupported. */
export function playNotificationChime(): void {
  if (isNotificationSoundMuted()) return;
  const audio = ensureContext();
  if (!audio || audio.state !== "running") return;
  try {
    const t0 = audio.currentTime;
    // Two soft sine tones (E6 -> A6), like a gentle bell.
    const notes: [number, number][] = [[1318.5, 0], [1760, 0.14]];
    for (const [freq, offset] of notes) {
      const osc = audio.createOscillator();
      const gain = audio.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      const start = t0 + offset;
      gain.gain.setValueAtTime(0, start);
      gain.gain.linearRampToValueAtTime(0.12, start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.45);
      osc.connect(gain).connect(audio.destination);
      osc.start(start);
      osc.stop(start + 0.5);
    }
  } catch { /* audio unavailable: the bell badge still shows */ }
}
