// This opaque-origin frame only receives the server's allowlisted rendition.
import "foliate-js/paginator.js";
import {
  pageLabels,
  markTags,
  pageLines,
  hasText,
  type PageBody,
} from "./app/api";
import type { Edition } from "./app/reader";

type Place = { index: number; fraction: number; size: number };
type Paginator = HTMLElement & {
  open(book: {
    sections: { load(): Promise<HTMLElement>; linear?: string }[];
  }): void;
  goTo(target: { index: number }): Promise<void>;
  next(): Promise<void>;
  prev(): Promise<void>;
  render(): void;
};
const view = document.createElement("foliate-paginator") as Paginator;
view.setAttribute("max-column-count", "1");
if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
  view.setAttribute("animated", "");

// Book rules load with each title, so layout properties here must win.
const layout = document.createElement("style");
layout.textContent = `
html, body { height: 100%; overflow: hidden; }
body { margin: 0 !important; padding: 0 !important; max-width: none !important; }
foliate-paginator { position: fixed; inset: 0; touch-action: pan-y pinch-zoom; }
.page { box-sizing: border-box; column-fill: auto; }
.page img { max-width: 100% !important; max-height: var(--page) !important; object-fit: contain; }
.page img, .page figure, .page tr { break-inside: avoid; }
.page .picture * { margin: 0 !important; padding: 0 !important; }
.page .picture img { display: block; margin: auto !important; }
.page .cover-art img { width: 100% !important; height: var(--page) !important; }
`;

// The shape of each cover, so the sheet around the frame can match it.
const covers = new WeakMap<Element, number>();
async function prepare(source: Element) {
  const content = document.importNode(source, true) as HTMLElement;
  // Pictures need their size before pages can be counted.
  await Promise.all(
    Array.from(content.querySelectorAll("img"), (i) =>
      i.decode().catch(() => undefined),
    ),
  );
  // Covers and fixed pages fill the screen without a text margin.
  const picture =
    !content.textContent?.trim() && !!content.querySelector("img");
  content.classList.toggle("picture", picture);
  // Finished books do not mark their cover, but it is the picture in front.
  const images = content.querySelectorAll("img");
  const [{ naturalWidth = 0, naturalHeight = 0 } = {}] = images;
  const cover =
    picture &&
    images.length === 1 &&
    naturalWidth > 0 &&
    naturalHeight > 0 &&
    (source === shown[0] || source.getAttribute("data-part") === "cover");
  content.classList.toggle("cover-art", cover);
  if (cover) covers.set(source, naturalWidth / naturalHeight);
  for (const [name, value] of [
    ["gap", picture ? "0%" : "11%"],
    ["margin", picture ? "0px" : "40px"],
  ])
    if (view.getAttribute(name) !== value) view.setAttribute(name, value);
  return content;
}
// A draft carries the rules of every design. Only the chosen one applies.
const bookStyle = document.createElement("style");
let baseRules = "";
const designs = new Map<string, string>();
let worn: string | undefined;
function dress(design?: string) {
  worn = design;
  bookStyle.textContent = baseRules + (designs.get(design || "") || "");
}
let source: Element[] = [];
let shown: Element[] = [];
let place = 0;
// The paginator never reloads the page it is on. An empty entry in front, which
// it skips, gives the next page a new number when the two would be the same.
let shift = 0;
let opened = -1;
const blank = { load: async () => part("", ""), linear: "no" };
function paragraph(role: string, text: string) {
  const p = document.createElement("p");
  p.className = role;
  p.textContent = text;
  return p;
}
function paragraphs(role: string, body: PageBody) {
  const result: HTMLElement[] = [];
  for (const { kind, align, runs } of pageLines(body)) {
    if (kind === "rule") {
      result.push(document.createElement("hr"));
      continue;
    }
    if (!runs.some((run) => run.text.trim())) continue;
    const p =
      kind === "quote"
        ? document.createElement("blockquote")
        : paragraph(role, "");
    if (align) p.style.setProperty("text-align", align, "important");
    for (const { text, marks, href } of runs) {
      let node: Node = document.createTextNode(text);
      for (const mark of marks) {
        const tag = document.createElement(markTags[mark]);
        tag.append(node);
        node = tag;
      }
      if (href) {
        // The preview never navigates to user-supplied addresses.
        const link = document.createElement("u");
        link.append(node);
        node = link;
      }
      p.append(node);
    }
    if (kind === "bullet" || kind === "ordered") {
      const tag = kind === "bullet" ? "ul" : "ol";
      if (result.at(-1)?.localName !== tag)
        result.push(document.createElement(tag));
      const li = document.createElement("li");
      li.append(p);
      result.at(-1)!.append(li);
    } else result.push(p);
  }
  return result;
}
function part(name: string, label: string, ...content: Element[]) {
  const s = document.createElement("section");
  s.dataset.part = name;
  s.dataset.spine = label;
  s.append(...content);
  return s;
}
/* Older saved drafts only have slots for a title and copyright. */
function completeSlots(sections: Element[], offered: string[]) {
  const slots = new Set(sections.map((s) => s.getAttribute("data-part")));
  let at = 0;
  for (const [i, section] of sections.entries()) {
    if (
      section.matches(
        '[data-part="cover"], [data-part="added-title"], [data-part="added-copyright"]',
      ) ||
      section.querySelector(".book-title, .copyright, .dedication")
    )
      at = i + 1;
    else break;
  }
  for (const key of offered) {
    const name = "added-" + key;
    if (key === "title" || key === "copyright" || slots.has(name)) continue;
    const page = part(name, pageLabels[key]);
    if (key !== "dedication") {
      const heading = document.createElement("h1");
      heading.textContent = pageLabels[key];
      page.append(heading);
    }
    page.append(paragraph(key === "dedication" ? key : "body-paragraph", ""));
    if (key === "dedication" || key === "preface")
      sections.splice(at++, 0, page);
    else sections.push(page);
  }
}
/* The draft with the visitor's choices, built the way the server builds them. */
function edit(e: Edition) {
  const pages: Element[] = [];
  let index = 0;
  const edits = Object.entries(e.existing || {}).sort(
    (a, b) => b[1].start - a[1].start,
  );
  for (const original of source) {
    const name = original.getAttribute("data-part");
    if (name === "cover" && e.cover) continue;
    if (name === "added-title") {
      if (e.pages.includes("title"))
        pages.push(
          part(
            name,
            e.title,
            paragraph("book-title", e.title),
            paragraph("author-name", e.author),
            ...(e.publisher ? [paragraph("publisher", e.publisher)] : []),
          ),
        );
    } else if (name?.startsWith("added-")) {
      const key = name.slice("added-".length);
      if (e.existing?.[key]) continue;
      const text = e.pageText[key];
      if (!text || !hasText(text)) continue;
      const page = original.cloneNode(true) as Element;
      // Keep the server's heading and paragraph styling, replacing only the slot.
      const slots = page.querySelectorAll("p");
      const role = slots[0].className;
      // Older copyright slots contain a complete generated notice.
      for (const slot of slots) slot.remove();
      page.append(...paragraphs(role, text));
      pages.push(page);
    } else {
      const copy = original.cloneNode(true) as Element;
      if (name !== "cover") {
        for (const [key, span] of edits) {
          if (span.section !== index || !e.pages.includes(key)) continue;
          if (e.show === key) copy.setAttribute("data-part", "added-" + key);
          const text = e.pageText[key];
          if (
            !text ||
            !hasText(text) ||
            text === span.text ||
            text === span.rich
          )
            continue;
          const blocks = Array.from(copy.children).slice(
            span.start,
            span.start + span.count,
          );
          const role = ["copyright", "dedication"].includes(key)
            ? key
            : "body-paragraph";
          blocks[0]?.before(...paragraphs(role, text));
          for (const block of blocks) block.remove();
        }
        index++;
      }
      const blocks = Array.from(copy.children);
      let segment = copy;
      let merge = false;
      for (const [i, node] of blocks.entries()) {
        const id = node.getAttribute("data-block");
        if (!id) continue;
        const selected = e.chapters?.[id];
        const label = e.names?.[id]?.trim();
        if (i === 0 && label) copy.setAttribute("data-spine", label);
        if (selected === undefined) continue;
        if (selected && i > 0) {
          if (!merge) pages.push(segment);
          segment = part(
            "chapter-" + id,
            label || node.textContent || "Chapter",
            ...blocks.slice(i),
          );
          merge = false;
        } else if (!selected && i === 0) {
          const previous = pages.at(-1);
          if (
            previous &&
            !previous.getAttribute("data-part")?.startsWith("added-") &&
            previous.getAttribute("data-part") !== "cover"
          ) {
            previous.append(...blocks);
            merge = true;
          } else copy.setAttribute("data-spine", "Front matter");
        }
        if (e.template) {
          const changed = document.createElement(selected ? "h1" : "p");
          changed.className = selected ? "chapter-title" : "body-paragraph";
          changed.append(...Array.from(node.childNodes));
          node.replaceWith(changed);
        }
      }
      if (!merge) pages.push(segment);
    }
  }
  if (e.cover) {
    const image = document.createElement("img");
    image.src = e.cover;
    image.alt = e.title;
    pages.unshift(part("cover", "Cover", image));
  }
  return pages;
}
function labelsOf(sections: Element[]) {
  const used = new Set<string>();
  return sections.map((s, i) => {
    let label = (s.getAttribute("data-spine") || "").trim();
    // Pages without a title of their own are known by how they begin.
    if (!label || label === "Front matter" || used.has(label)) {
      const text = (s.querySelector("h1,h2") || s).textContent || "";
      const words = text.replace(/\s+/g, " ").trim();
      label = words.length > 48 ? words.slice(0, 47).trim() + "…" : words;
    }
    used.add(label);
    return label || (s.querySelector("img") ? "Picture" : "Page " + (i + 1));
  });
}
async function show(sections: Element[], at: number) {
  shown = sections;
  parent.postMessage({ labels: labelsOf(sections) }, "*");
  shift = at === opened ? 1 : 0;
  view.open({
    sections: [
      ...(shift ? [blank] : []),
      ...sections.map((s) => ({ load: () => prepare(s) })),
    ],
  });
  opened = at + shift;
  await view.goTo({ index: opened });
}
/* Keeps the open page in place unless the change belongs to another one. */
async function revise(e: Edition) {
  if (e.rules) bookStyle.textContent = baseRules + e.rules;
  else dress(worn);
  const before = shown[place]?.getAttribute("data-spine");
  const nth = shown
    .slice(0, place)
    .filter((s) => s.getAttribute("data-spine") === before).length;
  const next = edit(e);
  const wanted = e.show === "cover" ? "cover" : "added-" + e.show;
  let at = e.show
    ? next.findIndex((s) => s.getAttribute("data-part") === wanted)
    : -1;
  if (at < 0)
    at = next
      .map((s, i) => (s.getAttribute("data-spine") === before ? i : -1))
      .filter((i) => i >= 0)[nth];
  await show(next, Math.max(0, at ?? 0));
}
async function openPreview(
  html: string,
  start: number | "chapter" = 0,
  design?: string,
  edition?: Edition,
) {
  const doc = new DOMParser().parseFromString(html, "text/html");
  source = Array.from(doc.querySelectorAll("section[data-spine]"));
  if (!source.length) throw Error("No preview sections");
  if (edition?.offered?.length) completeSlots(source, edition.offered);
  const sections = edition ? edit(edition) : source;
  baseRules = doc.querySelector("style")?.textContent || "";
  designs.clear();
  for (const s of doc.querySelectorAll<HTMLElement>("style[data-design]"))
    designs.set(s.dataset.design!, s.textContent || "");
  dress(design);
  if (edition?.rules) bookStyle.textContent = baseRules + edition.rules;
  document.head.append(bookStyle, layout);
  document.documentElement.lang = doc.documentElement.lang;
  document.body.replaceChildren(view);
  const chapter = [".chapter-title, .chapter-number", "h1"]
    .map((q) => sections.findIndex((s) => s.querySelector(q)))
    .find((i) => i >= 0);
  await show(sections, start === "chapter" ? (chapter ?? 0) : start);
  document.body.dataset.reader = "foliate";
}
view.addEventListener("relocate", (e) => {
  const { index, fraction, size } = (e as CustomEvent<Place>).detail;
  // A resize can report pages before they are laid out for the new size.
  if (!(size > 0 && size <= 1 && fraction >= 0)) return;
  opened = index;
  place = index - shift;
  parent.postMessage(
    {
      index: place,
      page: Math.round(fraction / size),
      pages: Math.round(1 / size),
      cover: covers.get(shown[place]),
    },
    "*",
  );
});

// The paginator ignores requests during a turn, so jumps wait for it.
let queue = Promise.resolve();
let waiting = 0;
function jump(index: number) {
  queue = queue
    .then(() => view.goTo({ index: index + shift }))
    .catch(() => undefined);
}
function turn(step: number) {
  // Keep quick repeat presses without letting them pile up.
  if (waiting > 2) return;
  waiting++;
  queue = queue
    .then(() => (step > 0 ? view.next() : view.prev()))
    .catch(() => undefined)
    .finally(() => {
      waiting--;
    });
}
// Book fonts load once text needs them and change the length of its lines.
document.fonts.addEventListener("loadingdone", () => {
  queue = queue.then(() => view.render()).catch(() => undefined);
});
window.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.altKey || e.metaKey) return;
  const step = ["ArrowRight", "PageDown", " "].includes(e.key)
    ? 1
    : ["ArrowLeft", "PageUp"].includes(e.key)
      ? -1
      : 0;
  if (!step) return;
  e.preventDefault();
  turn(e.key === " " && e.shiftKey ? -1 : step);
});
let startX = 0;
let startY = 0;
view.addEventListener("pointerdown", (e) => {
  startX = e.clientX;
  startY = e.clientY;
});
view.addEventListener("pointerup", (e) => {
  if (e.button || !e.isPrimary) return;
  if (
    Math.hypot(e.clientX - startX, e.clientY - startY) < 8 &&
    getSelection()?.isCollapsed !== false
  )
    turn(e.clientX < innerWidth * 0.3 ? -1 : 1);
});

// The paginator claims every touch. Pass on sideways swipes only, so taps
// reach the handler above and vertical swipes still scroll the web page.
let touch = { x: 0, y: 0 };
let swipe: boolean | undefined;
window.addEventListener(
  "touchstart",
  (e) => {
    touch = { x: e.touches[0].clientX, y: e.touches[0].clientY };
    swipe = undefined;
  },
  { capture: true, passive: true },
);
window.addEventListener(
  "touchmove",
  (e) => {
    const x = Math.abs(e.touches[0].clientX - touch.x),
      y = Math.abs(e.touches[0].clientY - touch.y);
    if (swipe === undefined && Math.hypot(x, y) >= 8) swipe = x > y;
    if (!swipe) e.stopPropagation();
  },
  { capture: true, passive: true },
);
window.addEventListener(
  "touchend",
  (e) => {
    if (!swipe) e.stopPropagation();
  },
  { capture: true },
);
window.onmessage = (e) => {
  if (e.source !== parent || e.origin !== new URL(location.href).origin) return;
  // Later jumps and turns wait until the book has opened.
  if (e.data.html)
    queue = openPreview(
      e.data.html,
      e.data.start,
      e.data.design,
      e.data.edition,
    ).catch(() => parent.postMessage({ failed: true }, "*"));
  else if (e.data.edition || typeof e.data.design === "string") {
    const { edition, design, revision } = e.data;
    queue = queue
      .then(() => {
        if (edition) return revise(edition);
        // Laying out the open section again keeps the reader's place.
        dress(design);
        return view.render();
      })
      .then(() => parent.postMessage({ revision }, "*"))
      .catch(() => parent.postMessage({ failed: true, revision }, "*"));
  } else if (Number.isInteger(e.data.index)) jump(e.data.index);
  else if (e.data.turn === 1 || e.data.turn === -1) turn(e.data.turn);
};
