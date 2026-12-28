import { EdgeLabelRenderer } from "reactflow";

import { hatchPattern } from "../hatch";
import { Drawing } from "./Drawing";

/**
 * The hatch pattern every hatched box on the canvas refers to. A child of
 * `<ReactFlow>`; drawn inside its viewport, so an exported image has it too.
 */
export function HatchDefs() {
  return (
    <EdgeLabelRenderer>
      <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
        <defs>
          <Drawing prims={[hatchPattern()]} />
        </defs>
      </svg>
    </EdgeLabelRenderer>
  );
}
