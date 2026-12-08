import type { ReactNode } from "react";

/** Route transition wrapper: re-mounts per navigation for a smooth page-in. */
export default function Template({ children }: { children: ReactNode }) {
  return <div className="cv-route">{children}</div>;
}
