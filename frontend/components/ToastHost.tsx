"use client";
import { useEffect, useState } from "react";
import { subscribeToast } from "@/lib/toast";
import { CheckCircle2, Info, XCircle } from "lucide-react";

export default function ToastHost() {
  const [toasts, setToasts] = useState<{ id: number; msg: string; tone: string }[]>([]);
  useEffect(() => {
    return subscribeToast((msg, tone) => {
      const id = Date.now() + Math.random();
      setToasts((t) => [...t, { id, msg, tone }]);
      setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500);
    });
  }, []);
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className="pointer-events-auto flex items-start gap-2 rounded-lg border border-line bg-white px-4 py-3 text-sm text-ink shadow-lg">
          {t.tone === "success" ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
            : t.tone === "error" ? <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
            : <Info className="mt-0.5 h-4 w-4 shrink-0 text-info" />}
          <span>{t.msg}</span>
        </div>
      ))}
    </div>
  );
}
