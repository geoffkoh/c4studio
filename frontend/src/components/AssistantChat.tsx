import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from "react";

import {
  ApiError,
  clearAssistantChat,
  decideAssistantProposal,
  sendAssistantMessage,
} from "../api";
import { collapseUnchanged, diffLines, diffStats } from "../lineDiff";
import type { AssistantChatReply, AssistantProposal } from "../types";
import { ChatMarkdown } from "./ChatMarkdown";

/** What the Studio tells the assistant with each message. */
export interface AssistantContext {
  /** Unsaved buffers, which the assistant sees in place of disk. */
  buffers: { path: string; content: string }[];
  /** The view on screen, as "Title (key)". */
  view: string | null;
  /** The file in the editor, when the editor is showing. */
  editorPath: string | null;
}

interface AssistantChatProps {
  open: boolean;
  onClose: () => void;
  /** Read at the moment a message is sent, so it is never stale. */
  context: () => AssistantContext;
  /** The editor's text for a file, if it has a buffer: a proposal made
      against older text says so before it is applied. */
  currentText: (path: string) => string | null;
  /** Put a proposal in the editor, unsaved. The person's save writes it. */
  onApply: (path: string, content: string) => Promise<void>;
}

interface Turn {
  id: number;
  role: "user" | "assistant" | "notice";
  text: string;
  reply?: AssistantChatReply;
  decision?: "applied" | "rejected";
}

interface Frame {
  x: number;
  y: number;
  width: number;
  height: number;
}

const FRAME_KEY = "c4studio.assistantWindow";
const MIN_WIDTH = 320;
const MIN_HEIGHT = 280;
/** How much of the title bar must stay on screen, so it can be dragged back. */
const KEEP_VISIBLE = 48;

function defaultFrame(): Frame {
  const width = Math.min(440, window.innerWidth - 32);
  const height = Math.min(600, window.innerHeight - 96);
  return { x: window.innerWidth - width - 24, y: 72, width, height };
}

function readFrame(): Frame {
  try {
    const raw = JSON.parse(window.localStorage.getItem(FRAME_KEY) ?? "null") as Frame | null;
    if (raw && [raw.x, raw.y, raw.width, raw.height].every(Number.isFinite)) return raw;
  } catch {
    // A corrupt value, or no storage: the default is fine.
  }
  return defaultFrame();
}

/** Keep the title bar reachable, whatever the window size is now. */
function clampFrame(frame: Frame): Frame {
  const width = Math.max(MIN_WIDTH, Math.min(frame.width, window.innerWidth));
  const height = Math.max(MIN_HEIGHT, Math.min(frame.height, window.innerHeight));
  const x = Math.min(Math.max(frame.x, KEEP_VISIBLE - width), window.innerWidth - KEEP_VISIBLE);
  const y = Math.min(Math.max(frame.y, 0), window.innerHeight - KEEP_VISIBLE);
  return { x, y, width, height };
}

/**
 * The assistant as a floating chat window (PP-301).
 *
 * It floats over the whole Studio, so a question can be asked with the
 * editor closed, from any page. Drag it by its title bar; resize it from
 * its corner; both are remembered in this browser. Closing it keeps the
 * conversation; **Clear** forgets it, here and on the server.
 *
 * A proposal is shown as a diff and applied to the editor's buffer, never
 * saved: applying is the same thing typing does, so the save, its
 * conflict detection and the live reload need no special path.
 */
export function AssistantChat({
  open,
  onClose,
  context,
  currentText,
  onApply,
}: AssistantChatProps) {
  const [frame, setFrame] = useState<Frame>(() => clampFrame(readFrame()));
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const windowRef = useRef<HTMLDivElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(1);
  const drag = useRef<{ dx: number; dy: number } | null>(null);

  useEffect(() => {
    try {
      window.localStorage.setItem(FRAME_KEY, JSON.stringify(frame));
    } catch {
      // Private browsing: the position still applies this session.
    }
  }, [frame]);

  // A smaller browser window must not strand the title bar off screen.
  useEffect(() => {
    const onResize = () => setFrame((current) => clampFrame(current));
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  // The corner handle is the browser's own (`resize: both`); follow it.
  useEffect(() => {
    const node = windowRef.current;
    if (!node) return;
    const observer = new ResizeObserver(() => {
      const width = Math.round(node.offsetWidth);
      const height = Math.round(node.offsetHeight);
      setFrame((current) =>
        current.width === width && current.height === height
          ? current
          : { ...current, width, height },
      );
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // The newest message in view.
  useLayoutEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [turns, busy]);

  const push = (turn: Omit<Turn, "id">) =>
    setTurns((current) => [...current, { ...turn, id: nextId.current++ }]);

  const onDragStart = (event: ReactPointerEvent<HTMLDivElement>) => {
    if ((event.target as HTMLElement).closest("button")) return;
    drag.current = { dx: event.clientX - frame.x, dy: event.clientY - frame.y };
    event.currentTarget.setPointerCapture(event.pointerId);
  };
  const onDragMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const start = drag.current;
    if (!start) return;
    setFrame((current) =>
      clampFrame({ ...current, x: event.clientX - start.dx, y: event.clientY - start.dy }),
    );
  };
  const onDragEnd = () => {
    drag.current = null;
  };

  const send = useCallback(async () => {
    const message = draft.trim();
    if (!message || busy) return;
    setDraft("");
    push({ role: "user", text: message });
    setBusy(true);
    const where = context();
    try {
      const reply = await sendAssistantMessage({
        conversation_id: conversationId,
        message,
        buffers: where.buffers,
        view: where.view,
        editor_path: where.editorPath,
      });
      setConversationId(reply.conversationId);
      push({ role: "assistant", text: reply.text, reply });
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 404 && conversationId) {
        setConversationId(null);
        push({
          role: "notice",
          text: "The server restarted, so this conversation was lost. Send your message again to start a new one.",
        });
      } else {
        push({
          role: "notice",
          text: err instanceof ApiError ? err.message : "The request failed.",
        });
      }
      setDraft((current) => current || message);
    } finally {
      setBusy(false);
    }
    // `push` only appends, through a functional update.
  }, [draft, busy, context, conversationId]);

  const decide = (turn: Turn, decision: "applied" | "rejected") => {
    const proposal = turn.reply?.proposal;
    if (!proposal || !conversationId) return;
    setTurns((current) => current.map((t) => (t.id === turn.id ? { ...t, decision } : t)));
    // Best effort: it only tells the assistant, on the next message.
    decideAssistantProposal(conversationId, proposal.id, decision).catch(() => undefined);
  };

  const clear = () => {
    if (conversationId) clearAssistantChat(conversationId).catch(() => undefined);
    setConversationId(null);
    setTurns([]);
  };

  return (
    <div
      ref={windowRef}
      className="assistant-chat"
      role="dialog"
      aria-label="Assistant"
      hidden={!open}
      style={{ left: frame.x, top: frame.y, width: frame.width, height: frame.height }}
    >
      <div
        className="assistant-chat__bar"
        onPointerDown={onDragStart}
        onPointerMove={onDragMove}
        onPointerUp={onDragEnd}
        onPointerCancel={onDragEnd}
        title="Drag to move"
      >
        <strong className="assistant-chat__title">Assistant</strong>
        <span
          className="assistant-chat__note"
          title="The one feature that uses the network. Each message costs a little on your Anthropic account."
        >
          sends your workspace to Anthropic
        </span>
        <span className="editor__spacer" />
        <button
          className="assistant-chat__action"
          onClick={clear}
          disabled={busy || turns.length === 0}
          title="Forget this conversation and start a new one"
        >
          Clear
        </button>
        <button className="assistant-chat__action" onClick={onClose} aria-label="Close assistant">
          ✕
        </button>
      </div>

      <div className="assistant-chat__log" ref={logRef} aria-live="polite">
        {turns.length === 0 ? (
          <div className="assistant-chat__empty">
            <p>
              Ask about the architecture, or ask for a change. A change comes
              back as a diff you apply to the editor or reject; nothing is
              saved for you.
            </p>
            <p className="muted">
              Your first message sends every file of the loaded workspace,
              with your unsaved edits; later ones send only what changed. The
              conversation is kept until you clear it or the server stops.
            </p>
          </div>
        ) : null}
        {turns.map((turn) => (
          <TurnView
            key={turn.id}
            turn={turn}
            currentText={currentText}
            onApply={async (proposal) => {
              await onApply(proposal.path, proposal.content);
              decide(turn, "applied");
            }}
            onReject={() => decide(turn, "rejected")}
          />
        ))}
        {busy ? <div className="assistant-chat__thinking">Thinking…</div> : null}
      </div>

      <div className="assistant-chat__compose">
        <textarea
          className="assistant-chat__input"
          value={draft}
          rows={2}
          placeholder="Ask about the architecture, or for a change…"
          aria-label="Message to the assistant"
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void send();
            }
          }}
        />
        <button
          className="dialog__button dialog__button--primary"
          onClick={() => void send()}
          disabled={busy || !draft.trim()}
        >
          Send
        </button>
      </div>
    </div>
  );
}

function TurnView({
  turn,
  currentText,
  onApply,
  onReject,
}: {
  turn: Turn;
  currentText: (path: string) => string | null;
  onApply: (proposal: AssistantProposal) => Promise<void>;
  onReject: () => void;
}) {
  if (turn.role === "user") {
    return <div className="assistant-chat__msg assistant-chat__msg--user">{turn.text}</div>;
  }
  if (turn.role === "notice") {
    return <div className="assistant-chat__msg assistant-chat__msg--notice">{turn.text}</div>;
  }
  const reply = turn.reply!;
  return (
    <div className="assistant-chat__msg assistant-chat__msg--assistant">
      {reply.refused ? (
        <p className="assistant-chat__refused">
          The assistant declined this request.
          {reply.refusalReason ? ` ${reply.refusalReason}` : ""}
        </p>
      ) : null}
      {turn.text ? <ChatMarkdown text={turn.text} /> : null}
      {reply.proposal ? (
        <ProposalView
          proposal={reply.proposal}
          decision={turn.decision}
          current={currentText(reply.proposal.path)}
          onApply={onApply}
          onReject={onReject}
        />
      ) : null}
      {reply.note ? <p className="assistant-chat__note-line">{reply.note}</p> : null}
      <div className="assistant-chat__meta">
        {reply.model}
        {reply.filesSent.length
          ? ` · sent ${reply.filesSent.length} ${reply.filesSent.length === 1 ? "file" : "files"}`
          : ""}
        {` · ${reply.usage.inputTokens + reply.usage.cacheReadTokens} in, ${reply.usage.outputTokens} out`}
      </div>
    </div>
  );
}

function ProposalView({
  proposal,
  decision,
  current,
  onApply,
  onReject,
}: {
  proposal: AssistantProposal;
  decision?: "applied" | "rejected";
  current: string | null;
  onApply: (proposal: AssistantProposal) => Promise<void>;
  onReject: () => void;
}) {
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const lines = diffLines(proposal.original, proposal.content);
  const stats = diffStats(lines);
  const rows = collapseUnchanged(lines, 2);
  const moved = current !== null && current !== proposal.original;

  return (
    <div className="assistant-chat__proposal">
      <div className="assistant-chat__proposal-head">
        <span className="assistant-chat__path">{proposal.path}</span>
        <span className="assistant__added">+{stats.added}</span>
        <span className="assistant__removed">−{stats.removed}</span>
      </div>
      {proposal.summary ? <div className="assistant-chat__summary">{proposal.summary}</div> : null}
      {proposal.findings && proposal.findings.length > 0 ? (
        <div className="assistant-chat__findings" role="note">
          <span className="assistant-chat__findings-head">c4studio found problems in this edit:</span>
          <ul>
            {proposal.findings.map((finding, index) => (
              <li key={index}>{finding}</li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="assistant__diff assistant-chat__diff">
        {rows.map((row, index) =>
          row.kind === "gap" ? (
            <div key={index} className="assistant__gap">
              ⋯ {row.hidden} unchanged {row.hidden === 1 ? "line" : "lines"}
            </div>
          ) : (
            <div key={index} className={`assistant__line assistant__line--${row.kind}`}>
              <span className="assistant__gutter">{row.before ?? ""}</span>
              <span className="assistant__gutter">{row.after ?? ""}</span>
              <span className="assistant__mark">
                {row.kind === "added" ? "+" : row.kind === "removed" ? "−" : " "}
              </span>
              <span className="assistant__text">{row.text || " "}</span>
            </div>
          ),
        )}
      </div>
      {decision ? (
        <div className="assistant-chat__decided">
          {decision === "applied"
            ? "Applied to the editor. Save to keep it."
            : "Rejected."}
        </div>
      ) : (
        <>
          {moved ? (
            <div className="assistant-chat__warn">
              The file has changed since this was proposed. Applying replaces it
              with the proposal.
            </div>
          ) : null}
          {error ? <div className="dialog__error">{error}</div> : null}
          <div className="assistant-chat__proposal-actions">
            <button className="dialog__button" onClick={onReject} disabled={applying}>
              Reject
            </button>
            <button
              className="dialog__button dialog__button--primary"
              disabled={applying}
              onClick={() => {
                setApplying(true);
                setError(null);
                onApply(proposal)
                  .catch((err: unknown) =>
                    setError(err instanceof ApiError ? err.message : "Could not open the file."),
                  )
                  .finally(() => setApplying(false));
              }}
            >
              Apply to editor
            </button>
          </div>
        </>
      )}
    </div>
  );
}
