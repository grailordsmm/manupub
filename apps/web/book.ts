// Opens a finished EPUB for the reader. foliate-js reads the package. This file
// removes whatever could run or leave the reader before a page is shown.
import { EPUB } from "foliate-js/epub.js";
import {
  configure,
  BlobReader,
  BlobWriter,
  TextWriter,
  ZipReader,
} from "foliate-js/vendor/zip.js";
import {
  forgetFiles,
  readFile,
  resetFaces,
  scopeSheet,
  sheetText,
  withImports,
} from "./book-files";

type Section = {
  load(): Promise<string | null>;
  unload(): void;
  createDocument(): Promise<Document>;
  resolveHref(href: string): string;
  linear?: string;
  pageSpread?: string;
  mediaOverlay?: object | null;
};
/* Plays a narrated book and names each passage as it is read. */
export type Narrator = EventTarget & {
  start(
    index: number,
    from?: (item: { text: string }) => boolean,
  ): Promise<void>;
  pause(): void;
  resume(): void;
  stop(): void;
};
/* One fixed page, as the patched fixed layout view of foliate-js expects it. */
export type FixedPage = {
  src: true;
  html: string;
  width: number;
  height: number;
  frame?: HTMLIFrameElement;
};
type Toc = { label?: string; href?: string; type?: string[]; subitems?: Toc[] };

const sounds: Record<string, string> = {
  mp3: "audio/mpeg",
  m4a: "audio/mp4",
  mp4: "audio/mp4",
  aac: "audio/aac",
  ogg: "audio/ogg",
  opus: "audio/ogg",
  wav: "audio/wav",
};
async function unzip(file: Blob) {
  configure({ useWebWorkers: false });
  const entries = await new ZipReader(new BlobReader(file)).getEntries();
  const map = new Map(entries.map((entry) => [entry.filename, entry]));
  return {
    loadText: (name: string) =>
      map.get(name)?.getData(new TextWriter()) ?? null,
    loadBlob: (name: string, type?: string) =>
      map
        .get(name)
        ?.getData(
          new BlobWriter(type || sounds[name.split(".").pop()!.toLowerCase()]),
        ) ?? null,
    getSize: (name: string) => map.get(name)?.uncompressedSize ?? 0,
  };
}

const external = (href: string) => /^(\w[\w+.-]*:|\/\/)/.test(href);

function clean(doc: Document, section: Section) {
  for (const link of doc.querySelectorAll("link")) {
    const rel = (link.getAttribute("rel") || "").toLowerCase().split(/\s+/);
    const key = link.getAttribute("href") || "";
    if (rel.includes("stylesheet") && !rel.includes("alternate")) {
      const style = doc.createElementNS(
        "http://www.w3.org/1999/xhtml",
        "style",
      );
      const media = link.getAttribute("media");
      if (media) style.setAttribute("media", media);
      style.textContent = sheetText(key);
      link.replaceWith(style);
    } else link.remove();
  }
  for (const node of doc.querySelectorAll(
    "script, iframe, frame, frameset, embed, base, meta, template, portal",
  ))
    node.remove();
  // An object keeps the fallback that its author wrote.
  for (const node of doc.querySelectorAll("object"))
    node.replaceWith(...node.childNodes);
  for (const style of doc.querySelectorAll("style"))
    style.textContent = withImports(style.textContent || "");
  for (const node of doc.querySelectorAll("*")) {
    for (const { name } of [...node.attributes])
      if (
        /^on|^(autoplay|srcdoc|ping|target|formaction|data-link)$/i.test(name)
      )
        node.removeAttribute(name);
    if (!/^(a|area)$/i.test(node.localName)) continue;
    // No address stays on the page. Links inside the book go by data-link.
    const href =
      node.getAttribute("href") ??
      node.getAttributeNS("http://www.w3.org/1999/xlink", "href");
    if (href === null) continue;
    node.removeAttributeNS("http://www.w3.org/1999/xlink", "href");
    node.setAttribute("href", "#");
    node.setAttribute(
      "data-link",
      external(href)
        ? ""
        : href.startsWith("#")
          ? href
          : section.resolveHref(href),
    );
  }
}

function sizeOf(text?: string | null) {
  const found = Object.fromEntries(
    (text || "")
      .split(/[,;\s]+/)
      .map((pair) => pair.split("=").map((part) => part.trim())),
  );
  const width = parseFloat(found.width),
    height = parseFloat(found.height);
  return width > 0 && height > 0 ? { width, height } : undefined;
}
async function pictureSize(src?: string | null) {
  const image = new Image();
  image.src = src || "";
  await image.decode().catch(() => undefined);
  return image.naturalWidth && image.naturalHeight
    ? { width: image.naturalWidth, height: image.naturalHeight }
    : undefined;
}

export async function openBook(file: Blob) {
  resetFaces();
  forgetFiles();
  const epub = await new EPUB(await unzip(file)).init();
  const sections: Section[] = epub.sections;
  if (!sections.length) throw Error("No sections");
  const spine: { properties?: string[] }[] = epub.resources.spine;
  const fixed =
    epub.rendition?.layout === "pre-paginated" ||
    /^true$/i.test(
      epub.resources.opf
        .querySelector('meta[name="fixed-layout"]')
        ?.getAttribute("content") || "",
    ) ||
    spine.filter((s) =>
      s.properties?.includes("rendition:layout-pre-paginated"),
    ).length >
      spine.length / 2;

  // Two pages can be asked for at once, but they share the files map.
  let busy: Promise<unknown> = Promise.resolve();
  function load(index: number) {
    const section = sections[index];
    const result = busy.then(async () => {
      try {
        const key = (await section.load()) || "";
        const file = readFile(key);
        // A picture may stand in the reading order without a page around it.
        const doc = new DOMParser().parseFromString(
          file?.data || "<!DOCTYPE html><body><img alt=''></body>",
          (file?.type || "text/html") as DOMParserSupportedType,
        );
        if (!file) doc.querySelector("img")!.src = key;
        const viewport = sizeOf(
          doc.querySelector('meta[name="viewport"]')?.getAttribute("content"),
        );
        clean(doc, section);
        return { doc, viewport };
      } finally {
        section.unload();
        forgetFiles();
      }
    });
    busy = result.catch(() => undefined);
    return result;
  }

  /* A section for the paginator. */
  async function flow(index: number) {
    const { doc } = await load(index);
    const copy = (from: Element | null, name: string) => {
      const to = document.createElement(name);
      for (const { name, value } of from?.attributes || [])
        if (/^(id|class|style|lang|dir|title|role)$/.test(name))
          to.setAttribute(name, value);
      return to;
    };
    const html = copy(doc.documentElement, "book-html");
    html.lang ||=
      doc.documentElement.getAttribute("xml:lang") ||
      [epub.metadata?.language].flat()[0] ||
      "";
    const body = copy(doc.body, "book-body");
    let rootSize = "";
    for (const old of [...doc.querySelectorAll("style")]) {
      const style = document.createElement("style");
      const media = old.getAttribute("media");
      if (media) style.media = media;
      const scoped = scopeSheet(old.textContent || "");
      style.textContent = scoped.css;
      rootSize = scoped.rootSize || rootSize;
      html.append(style);
      old.remove();
    }
    document.documentElement.style.fontSize = rootSize;
    body.append(
      ...[...(doc.body?.childNodes || [])].map((n) =>
        document.importNode(n, true),
      ),
    );
    html.append(body);
    return html;
  }

  /* A fixed page for a frame of its own. page-frame.ts reports its taps. */
  async function page(index: number): Promise<FixedPage> {
    const { doc, viewport } = await load(index);
    const box = doc.querySelector("svg")?.getAttribute("viewBox");
    const [, , w, h] = (box || "")
      .trim()
      .split(/[\s,]+/)
      .map(Number);
    const size = viewport ||
      sizeOf(epub.rendition?.viewport) ||
      (w > 0 && h > 0 ? { width: w, height: h } : undefined) ||
      (await pictureSize(doc.querySelector("img")?.getAttribute("src"))) || {
        width: 1000,
        height: 1400,
      };
    for (const style of doc.querySelectorAll("style"))
      style.textContent = (style.textContent || "")
        .replace(/(?<=[{\s;])-epub-/gi, "")
        // The page is read as HTML, where this would end the rules early.
        .replace(/<\//g, "<\\/");
    const root = document.importNode(doc.documentElement, true);
    const head = root.querySelector("head");
    const base = document.createElement("style");
    base.textContent =
      "html{background:#fff;overflow:hidden}.manupub-reading{background-color:#ffe58a;fill:#b45309}";
    const script = document.createElement("script");
    script.src = "/page-frame.js";
    if (head) {
      head.prepend(base);
      head.append(script);
    } else root.prepend(base, script);
    return { src: true, html: "<!DOCTYPE html>" + root.outerHTML, ...size };
  }

  async function labels() {
    const names = new Map<number, string>();
    const add = (items?: Toc[] | null) => {
      for (const item of items || []) {
        const at = item.href ? epub.resolveHref(item.href)?.index : undefined;
        const label = item.label?.trim();
        if (
          at !== undefined &&
          label &&
          !names.has(at) &&
          !item.type?.includes("bodymatter")
        )
          names.set(at, label);
        add(item.subitems);
      }
    };
    add(epub.toc);
    if (!fixed) add(epub.landmarks);
    return Promise.all(
      sections.map(async (section, i) => {
        if (names.has(i)) return names.get(i)!;
        if (fixed) return "Page " + (i + 1);
        // Pages without a title of their own are known by how they begin.
        const doc = await section.createDocument().catch(() => null);
        const text =
          doc?.querySelector("h1,h2")?.textContent?.trim() ||
          doc?.querySelector("body")?.textContent ||
          "";
        const words = text.replace(/\s+/g, " ").trim();
        if (words)
          return words.length > 48 ? words.slice(0, 47).trim() + "…" : words;
        return i ? "Picture" : "Cover";
      }),
    );
  }

  return {
    fixed,
    rtl: epub.dir === "rtl",
    spread: epub.rendition?.spread as string | undefined,
    sections,
    flow,
    page,
    labels,
    narrator: sections.some((s) => s.mediaOverlay)
      ? (epub.getMediaOverlay() as Narrator)
      : undefined,
    /* The class that the book gives to the passage being read. */
    reading: (epub.media?.activeClass as string | undefined)
      ?.trim()
      .split(/\s+/)[0],
    /* Where a data-link leads, or nothing when it is not in the book. */
    find(link: string): { index: number; id?: string } | undefined {
      const index = epub.resolveHref(link)?.index;
      const id = link.split("#")[1];
      return index >= 0 ? { index, id } : undefined;
    },
  };
}
export type OpenBook = Awaited<ReturnType<typeof openBook>>;
