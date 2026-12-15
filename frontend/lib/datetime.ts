// All user-facing times are Pakistan time (Asia/Karachi, PKT) with
// AM/PM, matching the university. Stored values are UTC instants.
export function formatPkt(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return (
    d.toLocaleString("en-GB", {
      timeZone: "Asia/Karachi",
      day: "2-digit", month: "short", year: "numeric",
      hour: "numeric", minute: "2-digit", hour12: true,
    }) + " PKT"
  );
}

// A datetime-local value ("YYYY-MM-DDTHH:MM") entered in the viva form
// is Pakistan wall-clock time, whatever the browser timezone is.
export function pktLocalToIso(value: string): string {
  const v = value.length === 16 ? `${value}:00` : value;
  return new Date(`${v}+05:00`).toISOString();
}
