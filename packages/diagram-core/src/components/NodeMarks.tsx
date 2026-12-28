import { useCallback } from "react";
import { useStore } from "reactflow";

import { boundaryMarkPrims, hasMarks, markPrims, type MarkedData } from "../marks";
import { measureText, nodeDrawnBox } from "../nodeMetrics";
import { Drawing } from "./Drawing";

/** `.node__perspective`'s font, and its padding and gap. */
const PERSPECTIVE_SIZE = 10;
const PERSPECTIVE_ROOM = 18;

/**
 * What an element's properties put on its outline (PP-367 on), as
 * `c4 render` draws it. Beside the box, not in it: a shape drawn with a
 * clip-path would clip it.
 */
export function NodeMarks({
  id,
  data,
  boundary = false,
}: {
  id: string;
  data: MarkedData & { opacity?: number; perspective?: { name: string; value?: string } };
  boundary?: boolean;
}) {
  const wanted = hasMarks(data);
  // The size the browser gave the node, once it has.
  const key = useStore(
    useCallback(
      (state) => {
        const node = wanted ? state.nodeInternals.get(id) : undefined;
        return node?.width && node.height ? `${node.width}x${node.height}` : "";
      },
      [id, wanted],
    ),
  );
  if (!key) return null;
  const [width, height] = key.split("x").map(Number);
  const top = boundary ? 0 : nodeDrawnBox(data, width).bodyTop;
  const box = { x: 0, y: top, width, height: height - top };
  const shown = data.perspective?.value || data.perspective?.name;
  const taken = shown ? measureText(shown, PERSPECTIVE_SIZE) + PERSPECTIVE_ROOM : 0;
  const faded = !boundary && data.opacity !== undefined && data.opacity < 100;
  return (
    <svg
      className="node__marks"
      width={width}
      height={height}
      style={faded ? { opacity: Math.max(0, data.opacity ?? 100) / 100 } : undefined}
    >
      <Drawing prims={boundary ? boundaryMarkPrims(data, box) : markPrims(data, box, taken)} />
    </svg>
  );
}
