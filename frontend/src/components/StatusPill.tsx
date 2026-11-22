const TONES: Record<string, string> = {
  active: "ok",
  succeeded: "ok",
  running: "warn",
  provisioning: "warn",
  queued: "info",
  destroying: "warn",
  failed: "danger",
  stopped: "muted",
  terminated: "muted",
  destroyed: "muted",
  pending: "muted",
  unknown: "muted",
};

export default function StatusPill({ status }: { status: string }) {
  const tone = TONES[status] ?? "muted";
  return <span className={`pill pill--${tone}`}>{status}</span>;
}
