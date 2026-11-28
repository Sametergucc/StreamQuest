import type { ReactNode } from "react";
import { Radio } from "lucide-react";
import type { VoteFeedback } from "@/components/broadcast-challenges";

export function BroadcastHostPanel({
  status, feedback, children,
}: { status: string; feedback?: VoteFeedback | null; children?: ReactNode }) {
  return (
    <div className="broadcast-host-panel" role="group" aria-label="Streamer panel">
      <strong><Radio size={16} aria-hidden="true" /> Streamer panel</strong>
      <span>{status}</span>
      {children && <div className="broadcast-host-actions">{children}</div>}
      {feedback && <span role={feedback.kind}>{feedback.message}</span>}
    </div>
  );
}
