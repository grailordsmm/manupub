// Runs inside the frame of one fixed page. The reader cannot look into that
// frame, so this reports taps, swipes, keys and links that leave the page.
const tell = (message: object) => parent.postMessage(message, "*");

// The reader marks the passage that is being read aloud.
let marked: Element | null = null;
let mark = "";
window.addEventListener("message", (e) => {
  if (e.source !== parent || typeof e.data?.mark !== "string") return;
  if (marked) marked.classList.remove(mark);
  mark = e.data.mark;
  marked = e.data.id ? document.getElementById(e.data.id) : null;
  marked?.classList.add(mark);
});

document.addEventListener(
  "click",
  (e) => {
    const link = (e.target as Element).closest?.("[data-link]");
    if (!link) {
      if (getSelection()?.isCollapsed !== false)
        tell({ tap: e.clientX / innerWidth });
      return;
    }
    e.preventDefault();
    const to = link.getAttribute("data-link")!;
    // Comic panels zoom through :target. Replacing keeps Back for the web page.
    if (to.startsWith("#")) location.replace("about:srcdoc" + to);
    else if (to) tell({ link: to });
  },
  true,
);
document.addEventListener("submit", (e) => e.preventDefault(), true);
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.altKey || e.metaKey) return;
  if (!/^(Arrow(Left|Right)|Page(Up|Down)| )$/.test(e.key)) return;
  e.preventDefault();
  tell({ key: e.key, shift: e.shiftKey });
});
let from = { x: 0, y: 0 };
document.addEventListener(
  "touchstart",
  (e) => {
    from = { x: e.touches[0].clientX, y: e.touches[0].clientY };
  },
  { passive: true },
);
document.addEventListener(
  "touchend",
  (e) => {
    const x = e.changedTouches[0].clientX - from.x,
      y = e.changedTouches[0].clientY - from.y;
    if (Math.abs(x) > innerWidth * 0.08 && Math.abs(x) > Math.abs(y))
      tell({ swipe: x < 0 ? 1 : -1 });
  },
  { passive: true },
);
export {};
