import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "StreamQuest — Choose the next challenge",
  description: "Watch streams across GTA VI, GTA V, and more. Suggest challenges and vote on what creators take on next.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
