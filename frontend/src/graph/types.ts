import type { Dispatch, SetStateAction } from "react";
import type { Edge, Node } from "reactflow";

export type SetNodes = Dispatch<SetStateAction<Node[]>>;
export type SetEdges = Dispatch<SetStateAction<Edge[]>>;

/** Save the layout on screen, or the lines and boxes given instead of it. */
export type SaveCurrentLayout = (
  edgeOverride?: Edge[],
  nodeOverride?: Node[],
) => Promise<boolean>;
