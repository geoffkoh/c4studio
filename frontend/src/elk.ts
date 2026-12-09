// Loads elkjs for views laid out with the ELK engine (PP-277).
//
// Not bundled: the server serves the one copy the Python package ships
// (beside the headless renderer, which loads the same file), and it is
// fetched only the first time a view asks for ELK. It is a UMD script, so
// it is loaded as a classic <script> and read back off `window.ELK`.

import type { ElkEngine } from "@c4studio/diagram-core";

const ELK_URL = "/api/vendor/elk.bundled.js";

let pending: Promise<new () => ElkEngine> | undefined;

function loadScript(): Promise<new () => ElkEngine> {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = ELK_URL;
    script.async = true;
    script.onload = () => {
      const ELK = (window as unknown as { ELK?: new () => ElkEngine }).ELK;
      if (ELK) resolve(ELK);
      else reject(new Error("elkjs loaded but defined no ELK"));
    };
    script.onerror = () => reject(new Error(`could not load ${ELK_URL}`));
    document.head.appendChild(script);
  });
}

/** An ELK instance, loading elkjs on first use. A failed load is retried
    on the next call rather than remembered. */
export async function loadElk(): Promise<ElkEngine> {
  pending ??= loadScript().catch((error: unknown) => {
    pending = undefined;
    throw error;
  });
  return new (await pending)();
}
