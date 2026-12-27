import { useCallback, useEffect, useRef, type MutableRefObject } from "react";
import type { Node } from "reactflow";

import type { SetNodes } from "./types";

// Expand/collapse and re-layout transitions tween between the old and new
// layouts instead of jumping.
const TWEEN_MS = 320;

function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

interface Tween {
  from: { x: number; y: number };
  to: { x: number; y: number };
  fromWidth?: number;
  fromHeight?: number;
  toWidth?: number;
  toHeight?: number;
}

/** Moving the nodes from one layout of a view to the next. */
export function useNodeTween(nodesRef: MutableRefObject<Node[]>, setNodes: SetNodes) {
  const animationRef = useRef(0);
  // Where the running tween ends, given what the canvas holds; null when
  // none is running.
  const arriveRef = useRef<((current: Node[]) => Node[]) | null>(null);

  useEffect(() => () => cancelAnimationFrame(animationRef.current), []);

  /**
   * Replace the graph with `next`, tweening nodes that survive the change
   * from their old geometry to the new one. Entering nodes (and nodes
   * whose parent changed, where relative coordinates are incomparable)
   * fade in instead. Boundary width/height interpolate alongside, so an
   * expansion visibly grows out of the collapsed element.
   */
  const animateToNodes = useCallback(
    (next: Node[]) => {
      cancelAnimationFrame(animationRef.current);
      const prevById = new Map(nodesRef.current.map((n) => [n.id, n]));
      const tweens = new Map<string, Tween>();

      const prepared = next.map((n) => {
        const before = prevById.get(n.id);
        const sameParent =
          before !== undefined &&
          (before.parentNode ?? null) === (n.parentNode ?? null);
        if (!before || !sameParent) {
          const entering = ["node-enter", n.className]
            .filter(Boolean)
            .join(" ");
          return { ...n, className: entering };
        }
        const toWidth = Number(n.style?.width) || undefined;
        const toHeight = Number(n.style?.height) || undefined;
        const fromWidth =
          before.width ?? (Number(before.style?.width) || undefined);
        const fromHeight =
          before.height ?? (Number(before.style?.height) || undefined);
        tweens.set(n.id, {
          from: before.position,
          to: n.position,
          fromWidth,
          fromHeight,
          toWidth,
          toHeight,
        });
        return n;
      });

      // The nodes `k` of the way there. Each frame keeps what the canvas
      // holds of a node: the size React Flow measured (handed over without
      // it, a node is hidden, lines and all, until measured again: the
      // tween blinked on every other frame) and whether it is selected (a
      // click during the tween was otherwise undone by the next frame).
      const frameAt = (current: Node[], k: number): Node[] => {
        const shown = new Map(current.map((n) => [n.id, n]));
        return prepared.map((fresh) => {
          const was = shown.get(fresh.id);
          const n = was
            ? {
                ...fresh,
                selected: was.selected,
                ...(was.width && was.height ? { width: was.width, height: was.height } : {}),
              }
            : fresh;
          const tween = tweens.get(n.id);
          if (!tween) return n;
          const frame: Node = {
            ...n,
            position: {
              x: tween.from.x + (tween.to.x - tween.from.x) * k,
              y: tween.from.y + (tween.to.y - tween.from.y) * k,
            },
          };
          if (
            tween.toWidth !== undefined &&
            tween.toHeight !== undefined &&
            tween.fromWidth !== undefined &&
            tween.fromHeight !== undefined
          ) {
            frame.style = {
              ...n.style,
              width:
                tween.fromWidth + (tween.toWidth - tween.fromWidth) * k,
              height:
                tween.fromHeight + (tween.toHeight - tween.fromHeight) * k,
            };
          }
          return frame;
        });
      };

      const start = performance.now();
      const step = (now: number) => {
        const t = Math.min(1, (now - start) / TWEEN_MS);
        const k = easeInOutCubic(t);
        setNodes((current) => frameAt(current, k));
        if (t < 1) {
          animationRef.current = requestAnimationFrame(step);
        } else {
          arriveRef.current = null;
        }
      };
      arriveRef.current = (current) => frameAt(current, 1);
      animationRef.current = requestAnimationFrame(step);
    },
    [setNodes],
  );

  /** Stop where the nodes are, for a view that is being replaced. */
  const stopTween = useCallback(() => {
    cancelAnimationFrame(animationRef.current);
    arriveRef.current = null;
  }, []);

  /**
   * The nodes, with a tween still running ended at once where it was going
   * (PP-361). For whatever moves a node or saves the layout: the next frame
   * would put the node back, and half way is not a layout to save.
   */
  const landTween = useCallback((): Node[] => {
    const arrive = arriveRef.current;
    if (arrive) {
      stopTween();
      // A boundary was last measured half way, and that is what is saved.
      const landed = arrive(nodesRef.current).map((n) => {
        const width = Number(n.style?.width);
        const height = Number(n.style?.height);
        return width > 0 && height > 0 ? { ...n, width, height } : n;
      });
      nodesRef.current = landed;
      setNodes(landed);
    }
    return nodesRef.current;
  }, [setNodes, stopTween]);

  return { animateToNodes, landTween, stopTween };
}
