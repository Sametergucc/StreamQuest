import Link from "next/link";
import "./brand-link.css";

export function BrandLink({ className }: { className: string }) {
  return (
    <Link className={`streamquest-brand ${className}`} href="/" aria-label="StreamQuest home">
      <span className="streamquest-logo" aria-hidden="true" />
    </Link>
  );
}
