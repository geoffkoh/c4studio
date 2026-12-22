// CodeMirror glue for editing FINOS CALM architectures (PP-323): the
// completion source, go-to-definition (F12) and rename (F2). The thinking
// is in `calmEdit.ts`; this file only adapts it to the editor.

import {
  insertCompletionText,
  pickedCompletion,
  snippetCompletion,
  type Completion,
  type CompletionContext,
  type CompletionResult,
} from "@codemirror/autocomplete";
import { StateEffect, StateField, type Extension } from "@codemirror/state";
import { EditorView, showPanel, type Panel } from "@codemirror/view";

import { analyse, definitionOf, idAt, offersAt, renameEdits, type IdKind } from "./calmEdit";

/** Completion for a CALM document; `null` (nothing) for any other JSON. */
export function calmCompletionSource(context: CompletionContext): CompletionResult | null {
  const offers = offersAt(context.state.doc.toString(), context.pos, context.explicit);
  if (!offers || offers.length === 0) return null;
  const options: Completion[] = offers.map((offer) =>
    offer.snippet !== undefined
      ? snippetCompletion(offer.snippet, {
          label: offer.label,
          detail: offer.detail,
          type: "text",
          boost: -1,
        })
      : {
          label: offer.label,
          // Past CodeMirror's `to` (the typed text, which filters), up to
          // and over the closing quote, which the offer writes itself.
          apply: (view, completion, from) => {
            const end = offer.replaceTo > offer.to ? closingQuoteEnd(view) : view.state.selection.main.head;
            view.dispatch({
              ...insertCompletionText(view.state, offer.apply, from, end),
              annotations: pickedCompletion.of(completion),
            });
          },
          detail: offer.detail,
          type: offer.type === "variable" ? "variable" : offer.type === "enum" ? "enum" : "property",
        },
  );
  return { from: offers[0].from, to: offers[0].to, options, validFor: /^[^"\s]*$/ };
}

/** Just past the closing quote of the string the cursor is in, read now:
    the user may have typed on since the offers were made. */
function closingQuoteEnd(view: EditorView): number {
  const head = view.state.selection.main.head;
  const line = view.state.doc.lineAt(head);
  const rest = line.text.slice(head - line.from);
  for (let i = 0; i < rest.length; i++) {
    if (rest[i] === "\\") i++;
    else if (rest[i] === '"') return head + i + 1;
  }
  return head;
}

/**
 * Go to definition. On a reference, select the id where it is defined; on
 * a definition, step to the next place that refers to it, wrapping, so
 * pressing F12 again walks its uses.
 *
 * @returns Whether the cursor was on an id (the key was handled).
 */
export function goToDefinition(view: EditorView): boolean {
  const { state } = view;
  const analysis = analyse(state.doc.toString());
  const at = idAt(analysis, state.selection.main.head);
  if (!at) return false;
  let target = null;
  if (!at.isDefinition) {
    target = definitionOf(analysis, at.kind, at.id)?.token ?? null;
  } else {
    const uses = analysis.references
      .filter((r) => r.kind === at.kind && r.id === at.id)
      .map((r) => r.token)
      .sort((a, b) => a.from - b.from);
    target = uses.find((t) => t.from > at.token.to) ?? uses[0] ?? null;
  }
  if (!target) return true;
  view.dispatch({
    selection: { anchor: target.from + 1, head: Math.max(target.from + 1, target.to - 1) },
    effects: EditorView.scrollIntoView(target.from, { y: "center" }),
  });
  return true;
}

// ---------------------------------------------------------------- rename

interface RenameTarget {
  kind: IdKind;
  id: string;
}

const openRename = StateEffect.define<RenameTarget | null>();

const renameField = StateField.define<RenameTarget | null>({
  create: () => null,
  update(value, transaction) {
    for (const effect of transaction.effects) {
      if (effect.is(openRename)) return effect.value;
    }
    return value;
  },
  provide: (field) => showPanel.from(field, (target) => (target ? renamePanel(target) : null)),
});

function renamePanel(target: RenameTarget) {
  return (view: EditorView): Panel => {
    const dom = document.createElement("form");
    dom.className = "calm-rename";
    dom.setAttribute("aria-label", `Rename ${target.kind}`);
    const label = document.createElement("label");
    label.textContent = `Rename ${target.kind} “${target.id}” to `;
    const input = document.createElement("input");
    input.value = target.id;
    input.name = "id";
    input.spellcheck = false;
    input.setAttribute("aria-label", "New id");
    label.appendChild(input);
    const note = document.createElement("span");
    note.className = "calm-rename__note";
    note.setAttribute("role", "status");
    const uses = analyse(view.state.doc.toString()).references.filter(
      (r) => r.kind === target.kind && r.id === target.id,
    ).length;
    note.textContent = `Changes the id and ${uses} ${uses === 1 ? "reference" : "references"}. Enter to rename, Esc to cancel.`;
    dom.append(label, note);
    const close = () => {
      view.dispatch({ effects: openRename.of(null) });
      view.focus();
    };
    dom.addEventListener("submit", (event) => {
      event.preventDefault();
      const result = renameEdits(analyse(view.state.doc.toString()), target.kind, target.id, input.value);
      if ("error" in result) {
        note.textContent = result.error;
        note.classList.add("calm-rename__note--error");
        return;
      }
      view.dispatch({ changes: result.edits, effects: openRename.of(null), userEvent: "rename" });
      view.focus();
    });
    input.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        close();
      }
    });
    return {
      dom,
      top: true,
      mount() {
        input.focus();
        input.select();
      },
    };
  };
}

/**
 * Open the rename panel for the id under the cursor.
 *
 * @returns Whether the cursor was on an id (the key was handled).
 */
export function startRename(view: EditorView): boolean {
  if (view.state.readOnly) return false;
  const at = idAt(analyse(view.state.doc.toString()), view.state.selection.main.head);
  if (!at) return false;
  view.dispatch({ effects: openRename.of({ kind: at.kind, id: at.id }) });
  return true;
}

/** The rename panel's state; harmless in a document that is not CALM. */
export const calmRename: Extension = renameField;
