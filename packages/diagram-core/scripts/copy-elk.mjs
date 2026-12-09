// Ship elkjs once, beside the headless renderer in the Python package
// (PP-277). `c4 render` loads it from there and the Studio's server
// serves the same file to the browser, so neither bundle carries a copy.
// Its EPL-2.0 licence travels with it.
import { copyFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const here = dirname(fileURLToPath(import.meta.url));
const target = join(here, "../../../src/c4studio/renderer");
const elk = require.resolve("elkjs/lib/elk.bundled.js");

copyFileSync(elk, join(target, "elk.bundled.js"));
copyFileSync(join(dirname(elk), "../LICENSE.md"), join(target, "elkjs-LICENSE.md"));
