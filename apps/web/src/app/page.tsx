import Link from "next/link";
import { Flag, ShieldCheck, Vote } from "lucide-react";
import { BrandLink } from "@/components/brand-link";
import { CinematicBackdrop } from "@/components/ui/cinematic-backdrop";
import { ScrollTimeline } from "@/components/ui/scroll-timeline";
import "./welcome.css";

const steps = [
  {
    icon: Flag,
    title: "Suggest a challenge",
    description: "Pick a game, find a stream, and suggest a challenge for the creator.",
  },
  {
    icon: Vote,
    title: "Vote on what’s next",
    description: "Vote with the community. The streamer decides whether to accept the chosen challenge.",
  },
  {
    icon: ShieldCheck,
    title: "Follow the result",
    description: "Watch the creator attempt the challenge. Funded GTA V races add verified results and rewards on Solana.",
  },
];

export default function Home() {
  return (
    <main className="welcome" id="home">
      <section className="welcome-hero" aria-labelledby="welcome-title">
        <header className="welcome-nav">
          <BrandLink className="welcome-brand" />
          <nav aria-label="Main navigation" className="welcome-nav-links">
            <a href="#how-it-works">How it works</a>
            <a href="#for-streamers">For streamers</a>
          </nav>
          <Link className="welcome-button welcome-button-glass" href="/enter">Enter</Link>
        </header>

        <div className="welcome-copy">
          <h1 id="welcome-title">Don’t just watch.<br />Choose the challenge.</h1>
          <p className="welcome-intro">Watch streams across GTA VI, GTA V, and more. Suggest challenges and vote on what creators take on next.</p>
          <div className="welcome-actions">
            <Link className="welcome-button welcome-button-primary" href="/enter">Enter StreamQuest</Link>
            <a className="welcome-button welcome-button-glass" href="#how-it-works">How it works</a>
          </div>
        </div>
        <CinematicBackdrop />
      </section>

      <section className="welcome-how" id="how-it-works" aria-labelledby="how-title">
        <div className="welcome-sky" aria-hidden="true" />
        <div className="welcome-how-content">
          <h2 id="how-title">How a quest works</h2>
          <ScrollTimeline steps={steps.map(({ icon: Icon, title, description }) => ({
            id: title,
            content: <>
              <Icon size={24} strokeWidth={1.65} aria-hidden="true" />
              <h3>{title}</h3>
              <p>{description}</p>
            </>,
          }))} />
          <div className="welcome-creator" id="for-streamers">
            <div>
              <h2>For streamers</h2>
              <p>Publish a Twitch or YouTube stream, see what viewers vote for, and choose which challenges to take on.</p>
            </div>
            <Link className="welcome-button welcome-button-primary" href="/enter">Enter StreamQuest</Link>
          </div>
        </div>
      </section>

      <footer className="welcome-footer">
        <span>Rewards on Solana</span>
        <a href="https://preview.21st.dev/%40gughigug/components/elsewhere-hero" target="_blank" rel="noreferrer">Video reference by Guglielmo Giannattasio</a>
      </footer>
    </main>
  );
}
