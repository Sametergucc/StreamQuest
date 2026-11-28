"use client";

import { useState } from "react";
import { useWallet } from "@solana/wallet-adapter-react";
import { WalletMultiButton } from "@solana/wallet-adapter-react-ui";
import { Check, LogIn } from "lucide-react";
import "./wallet-controls.css";

function encodeBase58(bytes: Uint8Array) {
  const alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  let value = BigInt(0);
  for (const byte of bytes) value = value * BigInt(256) + BigInt(byte);
  let encoded = "";
  while (value > BigInt(0)) { const remainder = Number(value % BigInt(58)); encoded = alphabet[remainder] + encoded; value /= BigInt(58); }
  for (const byte of bytes) { if (byte !== 0) break; encoded = `1${encoded}`; }
  return encoded || "1";
}

export function WalletControls({ onNotice }: { onNotice: (message: string) => void }) {
  const wallet = useWallet();
  const [authenticated, setAuthenticated] = useState(false);
  const [busy, setBusy] = useState(false);
  const signIn = async () => {
    if (!wallet.publicKey || !wallet.signMessage) { onNotice("Connect a message-signing Solana wallet first"); return; }
    const api = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
    setBusy(true);
    try {
      const challenge = await fetch(`${api}/auth/challenge`, { method: "POST", credentials: "include", headers: { "content-type": "application/json" }, body: JSON.stringify({ wallet: wallet.publicKey.toBase58(), cluster: process.env.NEXT_PUBLIC_SOLANA_NETWORK || "localnet" }) });
      if (!challenge.ok) throw new Error(`Challenge request failed (${challenge.status})`);
      const { data } = await challenge.json() as { data: { message: string } };
      const signature = await wallet.signMessage(new TextEncoder().encode(data.message));
      const verify = await fetch(`${api}/auth/verify`, { method: "POST", credentials: "include", headers: { "content-type": "application/json" }, body: JSON.stringify({ wallet: wallet.publicKey.toBase58(), message: data.message, signature: encodeBase58(signature) }) });
      if (!verify.ok) throw new Error(`Wallet verification failed (${verify.status})`);
      setAuthenticated(true); onNotice("Wallet authenticated with StreamQuest API");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Wallet sign-in failed"); }
    finally { setBusy(false); }
  };
  return <>{wallet.connected&&<button className="sign-in" disabled={busy||authenticated} onClick={signIn}>{authenticated?<><Check size={13}/> SIGNED IN</>:<><LogIn size={13}/>{busy?"SIGNING IN":"SIGN IN"}</>}</button>}<WalletMultiButton className="wallet-button"/></>;
}
