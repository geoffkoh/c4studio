"""The assistant's chat (PP-301)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from c4studio.webapp import assistant as assistant_module
from c4studio.webapp.bodies import ChatBuffer, ChatRequest, ProposalDecision
from c4studio.webapp.paths import locks_itself, read_source, safe_resolve
from c4studio.webapp.state import AppState, require_assistant

router = APIRouter()


#: Assistant conversations kept in memory at once (PP-301).
_MAX_CHATS = 8


def _chat_files(
    state: AppState, buffers: list[ChatBuffer]
) -> list[assistant_module.AssistantFile]:
    """The workspace source as the person has it: buffers over disk."""
    texts: dict[str, str] = {}
    for path in [state.current_path, *state.watch_files]:
        if path is None:
            continue
        try:
            content, _ = read_source(path)
            relative = path.relative_to(state.root).as_posix()
        except (OSError, ValueError):
            continue
        texts.setdefault(relative, content)
    for buffer in buffers:
        # Refuses a path outside the root, like every other route.
        target = safe_resolve(state.root, buffer.path)
        texts[target.relative_to(state.root).as_posix()] = buffer.content
    return [
        assistant_module.AssistantFile(
            path,
            content,
            # CALM is editable unless it locks itself (PP-325).
            editable=not locks_itself(state.root / path, content),
        )
        for path, content in texts.items()
    ]


def _conversation(
    state: AppState, conversation_id: str
) -> assistant_module.Conversation:
    conversation = state.chats.get(conversation_id)
    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="That conversation is gone; the server may have restarted.",
        )
    return conversation


@router.post("/api/assistant/chat")
def assistant_chat(
    body: ChatRequest, state: AppState = Depends(require_assistant)
) -> dict[str, Any]:
    """Send one message to the assistant (PP-301). Executes nothing.

    **This is the one route that sends data off the machine.** It ships
    the workspace source — every file on the first message, then only
    what changed, unsaved buffers in place of disk — to an external
    API. That scope is the operator's choice, made when they passed
    ``--assistant``, and the window states it.

    A reply may carry one proposed rewrite of one editable file. Nothing
    here writes a file: applying a proposal puts it in the editor, and
    only the person's own save writes it, with the conflict detection
    and the guards that path already has.
    """
    if body.conversation_id is None:
        conversation = assistant_module.Conversation()
        # One person, a handful of chats at most: keep the newest few.
        while len(state.chats) >= _MAX_CHATS:
            state.chats.pop(next(iter(state.chats)))
        state.chats[conversation.id] = conversation
    else:
        conversation = _conversation(state, body.conversation_id)
    files = _chat_files(state, body.buffers)
    try:
        reply = assistant_module.send(
            conversation,
            body.message,
            files,
            assistant_module.ChatContext(view=body.view, editor_path=body.editor_path),
        )
    except assistant_module.AssistantUnavailableError as exc:
        # 503: the server is willing, the operator has something to fix.
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except assistant_module.ConversationBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except assistant_module.AssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    proposal = reply.proposal
    return {
        "conversationId": conversation.id,
        "text": reply.text,
        "proposal": None
        if proposal is None
        else {
            "id": proposal.id,
            "path": proposal.path,
            "content": proposal.content,
            "summary": proposal.summary,
            "original": proposal.original,
            "findings": list(proposal.findings),
        },
        "note": reply.note,
        "refused": reply.refused,
        "refusalReason": reply.refusal_reason,
        "model": reply.model,
        "usage": {
            "inputTokens": reply.input_tokens,
            "outputTokens": reply.output_tokens,
            "cacheReadTokens": reply.cache_read_tokens,
        },
        # What was actually sent this time, so the window can be
        # specific rather than vague about the disclosure.
        "filesSent": list(reply.files_sent),
    }


@router.post("/api/assistant/chat/{conversation_id}/proposals/{proposal_id}")
def assistant_decision(
    conversation_id: str,
    proposal_id: str,
    body: ProposalDecision,
    state: AppState = Depends(require_assistant),
) -> dict[str, bool]:
    """Record whether a proposal was applied, for the next message."""
    conversation = _conversation(state, conversation_id)
    if not conversation.decide(proposal_id, body.decision):
        raise HTTPException(status_code=404, detail="No such proposal is waiting.")
    return {"ok": True}


@router.delete("/api/assistant/chat/{conversation_id}")
def assistant_clear(
    conversation_id: str, state: AppState = Depends(require_assistant)
) -> dict[str, bool]:
    """Forget a conversation. Clearing one that is gone is not an error."""
    state.chats.pop(conversation_id, None)
    return {"ok": True}
