// Tiny toast bus — no state in the store, no persistence.
type Listener = (msg: string, tone: "success" | "info" | "error") => void;
const listeners = new Set<Listener>();
export function pushToast(msg: string, tone: "success" | "info" | "error" = "success") {
  listeners.forEach((l) => l(msg, tone));
}
export function subscribeToast(l: Listener): () => void {
  listeners.add(l);
  return () => { listeners.delete(l); };
}
