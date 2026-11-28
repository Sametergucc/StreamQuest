"use client";

import { useEffect, useState } from "react";
import { Check, Upload } from "lucide-react";
import Image from "next/image";
import { useConnection } from "@solana/wallet-adapter-react";
import {
  loadEvidenceContent,
  loadQuestEvidence,
  loadQuestVerification,
  resolveQuestReview,
  submitQuestVerification,
  uploadQuestEvidence,
  type VerificationStatus,
} from "@/lib/verification";
import type { WalletSigner } from "@/lib/quest-transactions";

type Props = { questId: string; wallet: WalletSigner | null };

function localDateTime(date: Date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

export function EvidenceUpload({ questId, wallet }: Props) {
  const { connection } = useConnection();
  const [file, setFile] = useState<File | null>(null);
  const [started, setStarted] = useState(() => localDateTime(new Date(Date.now() - 60_000)));
  const [ended, setEnded] = useState(() => localDateTime(new Date()));
  const [status, setStatus] = useState<VerificationStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const next = await loadQuestVerification(questId);
        if (active) setStatus(next);
      } catch {
        // A signed-in streamer session may not exist until the wallet is connected.
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [questId]);

  const submit = async () => {
    if (!file || !wallet) {
      setError("Connect the designated streamer wallet and choose evidence first.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await uploadQuestEvidence(
        questId,
        file,
        new Date(started),
        new Date(ended),
        wallet,
      );
      setStatus({ id: result.verification_job_id, status: result.status, result: {}, review_deadline: "", chain_signature: null });
      setFile(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Evidence upload failed.");
    } finally {
      setBusy(false);
    }
  };

  const expireForRefund = async () => {
    if (!wallet) return;
    setBusy(true);
    setError("");
    try {
      await submitQuestVerification(questId, wallet, connection, true);
      setStatus(await loadQuestVerification(questId));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Quest expiry failed.");
    } finally {
      setBusy(false);
    }
  };

  const chooseFile = (selected: File | null) => {
    setFile(selected);
    if (!selected?.type.startsWith("video/")) return;
    const url = URL.createObjectURL(selected);
    const preview = document.createElement("video");
    preview.preload = "metadata";
    preview.onloadedmetadata = () => {
      if (Number.isFinite(preview.duration)) {
        const end = new Date();
        setEnded(localDateTime(end));
        setStarted(localDateTime(new Date(end.getTime() - preview.duration * 1000)));
      }
      URL.revokeObjectURL(url);
    };
    preview.onerror = () => URL.revokeObjectURL(url);
    preview.src = url;
  };

  return (
    <section className="evidence-panel" aria-label="Quest evidence">
      <div className="evidence-heading"><div><b>GAMEPLAY EVIDENCE</b><small>Private upload · GTA V RACE_WIN</small></div><span>{status?.status.replaceAll("_", " ").toUpperCase() ?? "NO EVIDENCE"}</span></div>
      {!status && <>
        <label>SCREENSHOT OR CLIP<input type="file" accept="image/png,image/jpeg,image/webp,video/mp4,video/webm" onChange={(event) => chooseFile(event.target.files?.[0] ?? null)} disabled={busy} /></label>
        <div className="capture-times"><label>CAPTURE START<input type="datetime-local" value={started} onChange={(event) => setStarted(event.target.value)} disabled={busy} /></label><label>CAPTURE END<input type="datetime-local" value={ended} onChange={(event) => setEnded(event.target.value)} disabled={busy} /></label></div>
        <button className="evidence-submit" onClick={() => void submit()} disabled={busy || !file}><Upload size={14} /> {busy ? "UPLOADING…" : "UPLOAD PRIVATE EVIDENCE"}</button>
      </>}
      {status?.result.status && <p className="evidence-result"><Check size={14} /> {status.result.status.replaceAll("_", " ")} {status.result.final_position ? `· ${status.result.final_position} place` : ""}{status.result.reasons?.length ? ` · Review: ${status.result.reasons.join(", ")}` : ""}</p>}
      {status?.chain_signature && <code className="evidence-signature">{status.chain_signature}</code>}
      {status?.status === "manual_review" && <p className="evidence-note">Unclear evidence requires an admin review. If no review finishes before the on-chain deadline, anyone can expire the quest to enable contributor refunds.</p>}
      {status?.status === "manual_review" && status.review_deadline && Date.now() >= new Date(status.review_deadline).getTime() && <button className="evidence-submit" disabled={busy || !wallet} onClick={() => void expireForRefund()}><Check size={14} /> EXPIRE QUEST AND ENABLE REFUNDS</button>}
      {error && <p className="evidence-error" role="alert">{error}</p>}
    </section>
  );
}

export function VerificationDecision({ questId, wallet }: Props) {
  const { connection } = useConnection();
  const [status, setStatus] = useState<VerificationStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const next = await loadQuestVerification(questId);
        if (active) setStatus(next);
      } catch {
        // The status endpoint is limited to the streamer, admin, and configured verifier.
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [questId]);

  const submit = async () => {
    if (!wallet) return;
    setBusy(true);
    setError("");
    try {
      await submitQuestVerification(questId, wallet, connection);
      setStatus(await loadQuestVerification(questId));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Verifier transaction failed.");
    } finally {
      setBusy(false);
    }
  };

  if (!status || !["decision_ready", "completed", "timed_out"].includes(status.status)) return null;
  return (
    <section className="evidence-panel" aria-label="Authorized verifier action">
      <div className="evidence-heading"><div><b>TRUSTED VERIFIER</b><small>{status.result.decision_source === "authorized_admin_review" ? "Manual review decision" : "OCR-assisted decision"}</small></div><span>{status.status.replaceAll("_", " ").toUpperCase()}</span></div>
      {status.status === "decision_ready" && <button className="evidence-submit" onClick={() => void submit()} disabled={busy || !wallet}><Check size={14} /> {busy ? "WAITING FOR VERIFIER WALLET…" : `SUBMIT ${status.result.status ?? "RESULT"} ON SOLANA`}</button>}
      {status.status === "completed" && <p className="evidence-result"><Check size={14} /> Finalized chain result: {status.result.status?.replaceAll("_", " ")}</p>}
      {status.chain_signature && <code className="evidence-signature">{status.chain_signature}</code>}
      {error && <p className="evidence-error" role="alert">{error}</p>}
    </section>
  );
}

export function AdminVerificationReview({ questId }: { questId: string }) {
  const [status, setStatus] = useState<VerificationStatus | null>(null);
  const [preview, setPreview] = useState<{ url: string; type: string } | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const next = await loadQuestVerification(questId);
        if (active) setStatus(next);
      } catch {
        // The API still enforces the admin role if this panel is mounted incorrectly.
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [questId]);

  useEffect(() => {
    if (status?.status !== "manual_review") return;
    let active = true;
    let objectUrl: string | null = null;
    const loadPreview = async () => {
      try {
        const evidence = (await loadQuestEvidence(questId))[0];
        if (!evidence) throw new Error("Private evidence metadata is unavailable.");
        const blob = await loadEvidenceContent(evidence.id);
        objectUrl = URL.createObjectURL(blob);
        if (active) setPreview({ url: objectUrl, type: evidence.content_type });
        else URL.revokeObjectURL(objectUrl);
      } catch (cause) {
        if (active) setError(cause instanceof Error ? cause.message : "Unable to load private evidence.");
      }
    };
    void loadPreview();
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [questId, status?.id, status?.status]);

  const decide = async (decision: "SUCCESS" | "FAILURE") => {
    setBusy(true);
    setError("");
    try {
      await resolveQuestReview(questId, decision, note.trim());
      setStatus(await loadQuestVerification(questId));
      setNote("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save the review decision.");
    } finally {
      setBusy(false);
    }
  };

  if (status?.status !== "manual_review") return null;
  const expired = Boolean(status.review_deadline && Date.now() >= new Date(status.review_deadline).getTime());
  return (
    <section className="evidence-panel" aria-label="Admin evidence review">
      <div className="evidence-heading"><div><b>ADMIN MANUAL REVIEW</b><small>Inspect the private result screen before recording a decision</small></div><span>{expired ? "REVIEW EXPIRED" : "REVIEW REQUIRED"}</span></div>
      {preview?.type.startsWith("video/") ? <video className="review-preview" controls preload="metadata" src={preview.url} /> : preview && <Image unoptimized width={1280} height={720} className="review-preview" src={preview.url} alt="Private GTA V quest result evidence" />}
      {!preview && !error && <p className="evidence-note">Loading private evidence…</p>}
      {status.additional_rules && <p className="evidence-note">
        Additional rules to verify alongside the race win: {status.additional_rules}
      </p>}
      {status.result.reasons?.length ? <p className="evidence-note">Automated review reasons: {status.result.reasons.join(", ")}</p> : null}
      {expired ? <p className="evidence-note">The review deadline passed. Refund recovery requires the separate finalized on-chain expiry action.</p> : <>
        <label>REVIEW NOTE<input value={note} onChange={(event) => setNote(event.target.value)} minLength={8} maxLength={1000} placeholder="Describe the result visible in the evidence" disabled={busy} /></label>
        <div className="review-actions"><button className="evidence-submit" onClick={() => void decide("SUCCESS")} disabled={busy || note.trim().length < 8}>{busy ? "SAVING…" : "REVIEW AS SUCCESS"}</button><button className="evidence-submit review-failure" onClick={() => void decide("FAILURE")} disabled={busy || note.trim().length < 8}>{busy ? "SAVING…" : "REVIEW AS FAILURE"}</button></div>
        <p className="evidence-note">This records an audited admin decision only. The configured verifier must still sign the on-chain result.</p>
      </>}
      {error && <p className="evidence-error" role="alert">{error}</p>}
    </section>
  );
}
