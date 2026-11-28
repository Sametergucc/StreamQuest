export const NATIVE_SOL_MINT = "So11111111111111111111111111111111111111112";

export type RewardAsset = "SOL" | "SQUSD";

export function rewardAssetFromMint(mint?: string | null): RewardAsset {
  return mint === NATIVE_SOL_MINT ? "SOL" : "SQUSD";
}

export function parseBaseUnits(value: string, asset: RewardAsset) {
  const decimals = asset === "SOL" ? 9 : 6;
  const normalized = value.trim();
  if (!/^\d+(?:\.\d+)?$/.test(normalized)) throw new Error("Enter a positive reward amount.");
  const [whole, fraction = ""] = normalized.split(".");
  if (fraction.length > decimals) throw new Error(`Enter up to ${decimals} decimal places for ${asset}.`);
  const amount = BigInt(whole) * 10n ** BigInt(decimals) + BigInt(fraction.padEnd(decimals, "0"));
  if (amount <= 0n || amount > 9223372036854775807n) {
    throw new Error(`Amount is outside the allowed ${asset} range.`);
  }
  return amount;
}

export function formatReward(value: string, asset: RewardAsset) {
  const decimals = asset === "SOL" ? 9 : 6;
  const scale = 10n ** BigInt(decimals);
  const units = BigInt(value);
  const whole = units / scale;
  const fraction = (units % scale).toString().padStart(decimals, "0").replace(/0+$/, "");
  return `${whole}${fraction ? `.${fraction}` : ""} ${asset}`;
}
