"use client";
import { useEffect, useMemo, useState } from "react";
import { ConnectionProvider, WalletProvider } from "@solana/wallet-adapter-react";
import { WalletModalProvider } from "@solana/wallet-adapter-react-ui";
import { clusterApiUrl } from "@solana/web3.js";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "@solana/wallet-adapter-react-ui/styles.css";

function WalletDialogs({ children }: { children: React.ReactNode }) {
  const [container, setContainer] = useState("body");
  useEffect(() => {
    const update = () => setContainer(
      document.fullscreenElement?.matches(".broadcast-stage")
        ? ".broadcast-stage:fullscreen"
        : "body",
    );
    document.addEventListener("fullscreenchange", update);
    return () => document.removeEventListener("fullscreenchange", update);
  }, []);
  return <WalletModalProvider container={container}>{children}</WalletModalProvider>;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const network = process.env.NEXT_PUBLIC_SOLANA_NETWORK || "localnet";
  if (network !== "localnet" && network !== "devnet") throw new Error("StreamQuest supports localnet and Devnet test assets only.");
  const endpoint = process.env.NEXT_PUBLIC_SOLANA_RPC_URL || (network === "localnet" ? "http://127.0.0.1:8899" : clusterApiUrl("devnet"));
  const rpcUrl = new URL(endpoint);
  if (network === "localnet" && !["localhost", "127.0.0.1", "[::1]"].includes(rpcUrl.hostname)) throw new Error("Localnet RPC must use a loopback address.");
  if (network === "devnet" && endpoint !== clusterApiUrl("devnet")) throw new Error("Use the official Devnet RPC endpoint for this MVP.");
  const wallets = useMemo(() => [], []);
  const query = useMemo(() => new QueryClient(), []);
  return <QueryClientProvider client={query}><ConnectionProvider endpoint={endpoint}><WalletProvider wallets={wallets} autoConnect><WalletDialogs>{children}</WalletDialogs></WalletProvider></ConnectionProvider></QueryClientProvider>;
}
