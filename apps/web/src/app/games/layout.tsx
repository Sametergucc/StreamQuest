import { Providers } from "@/components/providers";
import "../games.css";
import "../room.css";

export default function GamesLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <Providers>{children}</Providers>;
}
