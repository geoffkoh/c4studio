// The editable diagram on the "Diagrams in a web page" guide.
(() => {
  const source = document.getElementById("live-source");
  const out = document.getElementById("live-diagram");
  if (typeof c4studio === "undefined") {
    out.textContent = "The library could not be loaded from jsDelivr, so there is no diagram here.";
    return;
  }
  const tabs = (box) => [...(box.firstChild?.shadowRoot?.querySelectorAll("[role=tab]") ?? [])];
  let turn = 0;
  const draw = async () => {
    const mine = ++turn;
    // Drawn aside and then swapped in, so typing does not make the page jump.
    const next = document.createElement("div");
    await c4studio.mount(next, source.value);
    if (mine !== turn) return;
    const open = tabs(out.firstChild ?? out).findIndex((tab) => tab.getAttribute("aria-selected") === "true");
    out.replaceChildren(next);
    if (open > 0) tabs(next)[open]?.click();
  };
  let wait;
  source.addEventListener("input", () => {
    clearTimeout(wait);
    wait = setTimeout(draw, 250);
  });
  void draw();
})();
