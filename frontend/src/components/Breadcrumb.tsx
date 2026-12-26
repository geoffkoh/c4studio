import { crumbLabel } from "../navigation";
import type { ViewInfo, Workspace } from "../types";

interface BreadcrumbProps {
  view: ViewInfo;
  /** From the widest view down to this one. */
  trail: ViewInfo[];
  workspace: Workspace | null;
  onNavigate: (view: ViewInfo) => void;
}

/** Where this view sits, and the way back out; nothing at the top level. */
export function Breadcrumb({ view, trail, workspace, onNavigate }: BreadcrumbProps) {
  if (trail.length <= 1) return null;
  return (
    <nav className="breadcrumb" aria-label="Breadcrumb">
      {trail.map((crumb, index) => (
        <span key={crumb.key} className="breadcrumb__item">
          {index > 0 ? <span className="breadcrumb__sep">›</span> : null}
          {crumb.key === view.key ? (
            <span className="breadcrumb__crumb breadcrumb__crumb--current">
              {crumbLabel(crumb, workspace)}
            </span>
          ) : (
            <button
              className="breadcrumb__crumb"
              onClick={() => onNavigate(crumb)}
            >
              {crumbLabel(crumb, workspace)}
            </button>
          )}
        </span>
      ))}
    </nav>
  );
}
