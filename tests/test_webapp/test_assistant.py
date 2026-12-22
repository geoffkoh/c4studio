"""The assistant's chat routes (PP-140, a chat window since PP-301).

The one feature that sends data off the machine, so what is pinned here is
the shape of that: it is off unless asked for, the key is never stored or
echoed, what gets sent is exactly what was disclosed, a proposal is only
ever shown and never written, and the conversation's history is append-only.

No test in this file reaches the network: the SDK client is replaced by a
fake that records each request and answers from a queue.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from c4studio.webapp import assistant as assistant_module
from c4studio.webapp.server import create_app

FIXTURES = Path(__file__).parent.parent / "fixtures"
SAMPLES = Path(__file__).parent.parent.parent / "samples"


# --- a fake SDK client -----------------------------------------------------


def _text(text: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=text)


def _edit(
    path: str, content: str, summary: str = "s", id: str = "tu_1"
) -> SimpleNamespace:
    return SimpleNamespace(
        type="tool_use",
        id=id,
        name=assistant_module.EDIT_TOOL,
        input={"path": path, "content": content, "summary": summary},
    )


def _response(
    *content: Any, stop_reason: str = "end_turn", **extra: Any
) -> SimpleNamespace:
    return SimpleNamespace(
        content=list(content),
        stop_reason=stop_reason,
        model="claude-opus-5-5",
        usage=SimpleNamespace(
            input_tokens=100, output_tokens=20, cache_read_input_tokens=80
        ),
        **extra,
    )


class FakeClient:
    """Answers `beta.messages.stream` from a queue, recording each request."""

    def __init__(self) -> None:
        self.replies: list[Any] = []
        self.requests: list[dict[str, Any]] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream))

    @contextmanager
    def _stream(self, **kwargs: Any) -> Iterator[Any]:
        # A copy of the list: the conversation must not change what was sent.
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        yield SimpleNamespace(get_final_message=lambda: reply)


@pytest.fixture()
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeClient:
    client = FakeClient()
    monkeypatch.setattr(assistant_module, "_make_client", lambda: client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-SHOULD-NEVER-APPEAR")
    return client


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    shutil.copytree(FIXTURES / "split_workspace", tmp_path / "split")
    return tmp_path


def _client(root: Path, path: str = "split/workspace.dsl", **kwargs: Any) -> TestClient:
    client = TestClient(create_app(root=root, **kwargs))
    client.post("/api/load", json={"path": path})
    return client


def _chat(client: TestClient, message: str = "what is here?", **body: Any) -> Any:
    return client.post("/api/assistant/chat", json={"message": message, **body})


def _last_user_text(fake: FakeClient, request: int = -1) -> str:
    content = fake.requests[request]["messages"][-1]["content"]
    return "\n".join(block["text"] for block in content if block["type"] == "text")


# --- the gate --------------------------------------------------------------


def test_off_by_default(root: Path) -> None:
    """Not a hidden button: the routes themselves refuse."""
    client = _client(root)
    assert _chat(client).status_code == 403
    assert "--assistant" in _chat(client).json()["detail"]
    assert client.delete("/api/assistant/chat/x").status_code == 403


def test_the_old_single_shot_route_is_gone(root: Path) -> None:
    response = _client(root, assistant=True).post(
        "/api/assistant",
        json={"instruction": "x", "path": "split/workspace.dsl", "content": ""},
    )
    assert response.status_code in (404, 405)


def test_capabilities_report_it_off(root: Path) -> None:
    features = _client(root).get("/api/capabilities").json()["features"]
    assert features["assistant"] is False


def test_capabilities_report_it_on(root: Path) -> None:
    features = _client(root, assistant=True).get("/api/capabilities").json()["features"]
    assert features["assistant"] is True


def test_viewer_never_gets_it(root: Path) -> None:
    """Nothing to apply a proposal to, so it is not offered."""
    client = _client(root, assistant=True, read_only=True)
    assert client.get("/api/capabilities").json()["features"]["assistant"] is False


# --- the key ---------------------------------------------------------------


def test_the_key_is_never_in_a_response(root: Path, fake: FakeClient) -> None:
    fake.replies.append(_response(_text("Hello.")))
    response = _chat(_client(root, assistant=True))
    assert response.status_code == 200
    assert "SHOULD-NEVER-APPEAR" not in response.text


def test_a_missing_key_is_a_503_naming_the_variable(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """503, not 500: the server works, the operator has something to set."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    response = _chat(_client(root, assistant=True))
    assert response.status_code == 503
    assert "ANTHROPIC_API_KEY" in response.json()["detail"]


def test_key_present_reads_only_the_presence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert assistant_module.key_present() is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-x")
    assert assistant_module.key_present() is True


# --- what leaves the machine ----------------------------------------------


def test_the_first_message_sends_the_whole_workspace_and_says_so(
    root: Path, fake: FakeClient
) -> None:
    """The disclosure has to be accurate, so it is derived, not written."""
    fake.replies.append(_response(_text("It has a person.")))
    body = _chat(_client(root, assistant=True)).json()

    sent = set(body["filesSent"])
    assert "split/workspace.dsl" in sent
    assert any("model/" in path for path in sent), "fragments must be included"
    text = _last_user_text(fake)
    for path in sent:
        assert f"--- {path} (editable) ---" in text
    assert text.rstrip().endswith("what is here?")


def test_an_unsaved_buffer_is_sent_in_place_of_disk(
    root: Path, fake: FakeClient
) -> None:
    fake.replies.append(_response(_text("ok")))
    _chat(
        _client(root, assistant=True),
        buffers=[{"path": "split/workspace.dsl", "content": "// UNSAVED EDIT\n"}],
    )
    text = _last_user_text(fake)
    assert "// UNSAVED EDIT" in text
    assert text.count("--- split/workspace.dsl ") == 1


def test_a_buffer_outside_the_root_is_refused(root: Path, fake: FakeClient) -> None:
    response = _chat(
        _client(root, assistant=True),
        buffers=[{"path": "../escape.dsl", "content": "x"}],
    )
    assert response.status_code == 400
    assert fake.requests == []


def test_later_messages_send_only_what_changed(root: Path, fake: FakeClient) -> None:
    fake.replies += [
        _response(_text("one")),
        _response(_text("two")),
        _response(_text("3")),
    ]
    client = _client(root, assistant=True)
    first = _chat(client).json()
    conversation = first["conversationId"]

    second = _chat(client, "and now?", conversation_id=conversation).json()
    assert second["filesSent"] == []
    assert "No workspace file has changed" in _last_user_text(fake)

    third = _chat(
        client,
        "after my edit?",
        conversation_id=conversation,
        buffers=[{"path": "split/workspace.dsl", "content": "// changed\n"}],
    ).json()
    assert third["filesSent"] == ["split/workspace.dsl"]
    assert "--- split/workspace.dsl (editable) ---\n// changed" in _last_user_text(fake)


def test_where_the_person_is_goes_with_each_message(
    root: Path, fake: FakeClient
) -> None:
    fake.replies.append(_response(_text("ok")))
    _chat(
        _client(root, assistant=True),
        view="Containers (containers)",
        editor_path="split/workspace.dsl",
    )
    text = _last_user_text(fake)
    assert "The view on screen: Containers (containers)" in text
    assert "The file open in the editor: split/workspace.dsl" in text


# --- the request itself ------------------------------------------------------


def test_the_request_is_built_as_it_should_be(root: Path, fake: FakeClient) -> None:
    fake.replies.append(_response(_text("ok")))
    _chat(_client(root, assistant=True))
    request = fake.requests[0]

    assert request["model"] == "claude-opus-5-5"
    assert request["output_config"] == {"effort": "medium"}
    assert request["cache_control"] == {"type": "ephemeral"}
    assert request["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in request["betas"]
    # Forced tool use is refused by this model; one edit per reply at most.
    assert request["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}
    [tool] = request["tools"]
    assert tool["name"] == "propose_file_edit"
    assert tool["strict"] is True
    assert tool["input_schema"]["additionalProperties"] is False
    assert "thinking" not in request
    assert "c4studio" in request["system"]


def test_history_is_append_only(root: Path, fake: FakeClient) -> None:
    """Each reply's content goes back exactly as it came: the same object."""
    first_reply = _response(_text("one"))
    fake.replies += [first_reply, _response(_text("two"))]
    client = _client(root, assistant=True)
    conversation = _chat(client).json()["conversationId"]
    _chat(client, "more", conversation_id=conversation)

    before, after = fake.requests
    assert after["messages"][: len(before["messages"])] == before["messages"]
    assert after["messages"][1] == {"role": "assistant", "content": first_reply.content}
    assert after["messages"][1]["content"] is first_reply.content
    assert [m["role"] for m in after["messages"]] == ["user", "assistant", "user"]


# --- proposals ---------------------------------------------------------------


def test_a_proposal_is_returned_with_what_it_was_proposed_against(
    root: Path, fake: FakeClient
) -> None:
    fake.replies.append(
        _response(
            _text("I'll add an auditor."),
            _edit("split/workspace.dsl", "workspace {}", "Adds an auditor"),
            stop_reason="tool_use",
        )
    )
    body = _chat(
        _client(root, assistant=True),
        "add an auditor",
        buffers=[{"path": "split/workspace.dsl", "content": "BEFORE\n"}],
    ).json()
    assert body["text"] == "I'll add an auditor."
    assert body["proposal"] == {
        "id": "tu_1",
        "path": "split/workspace.dsl",
        "content": "workspace {}\n",
        "summary": "Adds an auditor",
        "original": "BEFORE\n",
        # DSL is checked when saved, as a hand edit is.
        "findings": [],
    }
    # Shown, never written.
    assert "workspace {}" not in (root / "split" / "workspace.dsl").read_text()


@pytest.mark.parametrize(
    ("decision", "said"),
    [
        ("applied", "They applied it"),
        ("rejected", "They rejected it"),
        (None, "not applied"),
    ],
)
def test_the_decision_is_told_to_the_model_next_time(
    root: Path, fake: FakeClient, decision: str | None, said: str
) -> None:
    fake.replies += [
        _response(_edit("split/workspace.dsl", "x\n"), stop_reason="tool_use"),
        _response(_text("noted")),
    ]
    client = _client(root, assistant=True)
    conversation = _chat(client, "change it").json()["conversationId"]
    if decision:
        response = client.post(
            f"/api/assistant/chat/{conversation}/proposals/tu_1",
            json={"decision": decision},
        )
        assert response.status_code == 200
    _chat(client, "next", conversation_id=conversation)

    result = fake.requests[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result"
    assert result["tool_use_id"] == "tu_1"
    assert said in result["content"]
    assert "is_error" not in result


def test_an_unknown_proposal_cannot_be_decided(root: Path, fake: FakeClient) -> None:
    fake.replies.append(_response(_text("hi")))
    client = _client(root, assistant=True)
    conversation = _chat(client).json()["conversationId"]
    response = client.post(
        f"/api/assistant/chat/{conversation}/proposals/nope",
        json={"decision": "applied"},
    )
    assert response.status_code == 404


def test_a_calm_edit_is_offered_with_what_the_checks_found(
    tmp_path: Path, fake: FakeClient
) -> None:
    """CALM is editable (PP-325): a proposal comes with the reader's findings."""
    sample = SAMPLES / "calm/finos/calm-architecture/calm-3.json"
    shutil.copy(sample, tmp_path / "calm-3.json")
    broken = sample.read_text().replace('"actor": "calm-user"', '"actor": "nobody"', 1)
    fake.replies += [
        _response(
            _text("Here it is."), _edit("calm-3.json", broken), stop_reason="tool_use"
        ),
        _response(_text("I will fix that.")),
    ]
    client = _client(tmp_path, "calm-3.json", assistant=True)
    body = _chat(client, "change the actor").json()
    assert "Files you may propose edits to: calm-3.json" in _last_user_text(fake)
    proposal = body["proposal"]
    assert proposal["path"] == "calm-3.json"
    assert any("nobody" in finding for finding in proposal["findings"])

    # The model hears the findings with the decision, to put them right.
    client.post(
        f"/api/assistant/chat/{body['conversationId']}/proposals/tu_1",
        json={"decision": "rejected"},
    )
    _chat(client, "fix it", conversation_id=body["conversationId"])
    result = fake.requests[1]["messages"][-1]["content"][0]
    assert "problems in the proposed file" in result["content"]
    assert "nobody" in result["content"]
    assert "is_error" not in result


def test_a_clean_calm_edit_has_no_findings(tmp_path: Path, fake: FakeClient) -> None:
    sample = SAMPLES / "calm/finos/calm-architecture/calm-3.json"
    shutil.copy(sample, tmp_path / "calm-3.json")
    renamed = sample.read_text().replace('"CALM CLI"', '"The CALM CLI"')
    fake.replies.append(
        _response(_edit("calm-3.json", renamed), stop_reason="tool_use"),
    )
    client = _client(tmp_path, "calm-3.json", assistant=True)
    assert _chat(client, "rename").json()["proposal"]["findings"] == []


def test_an_edit_to_a_locked_calm_file_is_not_offered(
    tmp_path: Path, fake: FakeClient
) -> None:
    data = json.loads(
        (SAMPLES / "calm/finos/calm-architecture/calm-3.json").read_text()
    )
    data["metadata"] = {"c4studio.calm.readOnly": True}
    (tmp_path / "calm-3.json").write_text(json.dumps(data, indent=2))
    fake.replies += [
        _response(
            _text("Here it is."), _edit("calm-3.json", "{}"), stop_reason="tool_use"
        ),
        _response(_text("Sorry.")),
    ]
    client = _client(tmp_path, "calm-3.json", assistant=True)
    body = _chat(client, "rename a node").json()
    assert "--- calm-3.json (read-only) ---" in _last_user_text(fake)
    assert "Files you may propose edits to: none" in _last_user_text(fake)
    assert body["proposal"] is None
    assert "read-only" in body["note"]

    _chat(client, "ok", conversation_id=body["conversationId"])
    result = fake.requests[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and result["is_error"] is True


def test_an_incomplete_edit_is_not_offered(root: Path, fake: FakeClient) -> None:
    broken = SimpleNamespace(
        type="tool_use", id="tu_9", name="propose_file_edit", input={}
    )
    fake.replies.append(_response(_text("Partial."), broken, stop_reason="tool_use"))
    body = _chat(_client(root, assistant=True)).json()
    assert body["proposal"] is None
    assert body["note"]


# --- failures leave the conversation as it was -------------------------------


def test_a_refusal_is_reported_and_does_not_advance_the_conversation(
    root: Path, fake: FakeClient
) -> None:
    fake.replies += [
        _response(_text("hi")),
        _response(
            stop_reason="refusal",
            stop_details=SimpleNamespace(explanation="Not that."),
        ),
        _response(_text("fine")),
    ]
    client = _client(root, assistant=True)
    conversation = _chat(client).json()["conversationId"]
    refused = _chat(client, "something else", conversation_id=conversation).json()
    assert refused["refused"] is True
    assert refused["refusalReason"] == "Not that."

    _chat(client, "rephrased", conversation_id=conversation)
    # The refused message is not in the history; the rephrased one replaces it.
    roles = [m["role"] for m in fake.requests[2]["messages"]]
    assert roles == ["user", "assistant", "user"]
    assert "rephrased" in _last_user_text(fake)


def test_a_cut_off_reply_is_an_error(root: Path, fake: FakeClient) -> None:
    fake.replies.append(_response(_text("half"), stop_reason="max_tokens"))
    response = _chat(_client(root, assistant=True))
    assert response.status_code == 502
    assert "cut off" in response.json()["detail"]


def test_an_api_error_reports_its_message_only(root: Path, fake: FakeClient) -> None:
    import anthropic
    import httpx2

    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.APIStatusError(
        "overloaded", response=httpx2.Response(529, request=request), body=None
    )
    fake.replies.append(error)
    response = _chat(_client(root, assistant=True))
    assert response.status_code == 502
    assert response.json()["detail"] == "The API rejected the request: overloaded"


def test_a_busy_conversation_answers_409(root: Path, fake: FakeClient) -> None:
    fake.replies.append(_response(_text("hi")))
    client = _client(root, assistant=True)
    conversation = _chat(client).json()["conversationId"]
    state = client.app.state.app_state  # type: ignore[attr-defined]
    held = state.chats[conversation].lock
    held.acquire()
    try:
        assert _chat(client, "again", conversation_id=conversation).status_code == 409
    finally:
        held.release()


# --- conversations -------------------------------------------------------------


def test_an_unknown_conversation_is_404(root: Path, fake: FakeClient) -> None:
    response = _chat(_client(root, assistant=True), conversation_id="gone")
    assert response.status_code == 404
    assert fake.requests == []


def test_clearing_forgets_the_conversation(root: Path, fake: FakeClient) -> None:
    fake.replies.append(_response(_text("hi")))
    client = _client(root, assistant=True)
    conversation = _chat(client).json()["conversationId"]
    assert client.delete(f"/api/assistant/chat/{conversation}").status_code == 200
    assert _chat(client, conversation_id=conversation).status_code == 404
    # Clearing twice is not an error.
    assert client.delete(f"/api/assistant/chat/{conversation}").status_code == 200
