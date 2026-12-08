import Image from "next/image";
import Link from "next/link";
import { Button } from "@astryxdesign/core/Button";

export default function NotFound() {
  return (
    <main className="container cv-main" style={{ maxWidth: 720, textAlign: "center" }}>
      <div className="aurora glass gold-ring" style={{ padding: "52px 28px" }}>
        <div style={{ position: "relative", zIndex: 1, display: "grid", justifyItems: "center", gap: 16 }}>
          <Image src="/brand/cineverity-mark.png" alt="" width={72} height={72} className="brand-mark floaty" priority />
          <div className="eyebrow">404 · Lost reel</div>
          <div className="gold-text" style={{ fontSize: "clamp(64px,12vw,120px)", fontWeight: 800, lineHeight: 1 }}>404</div>
          <h1 style={{ margin: 0, fontSize: 24 }}>This scene never made the cut</h1>
          <p className="muted" style={{ margin: 0, maxWidth: 440, lineHeight: 1.65 }}>
            The page you are looking for is not in this film. Head back to a scene that exists.
          </p>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", justifyContent: "center" }}>
            <Link href="/">
              <Button label="Back home" variant="primary" size="lg" />
            </Link>
            <Link href="/app">
              <Button label="Dashboard" variant="secondary" size="lg" />
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
