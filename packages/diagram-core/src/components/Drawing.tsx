import { createElement, type ReactNode } from "react";

import type { Prim } from "../drawing";

/** The elements of a drawing, inside an `<svg>` the caller provides. */
export function Drawing({ prims }: { prims: readonly Prim[] }): ReactNode {
  return prims.map(({ tag, attrs, text, children }, index) =>
    createElement(
      tag,
      { key: index, ...attrs },
      text ?? (children ? <Drawing prims={children} /> : undefined),
    ),
  );
}
