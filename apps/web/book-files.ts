// What foliate-js reads from an EPUB, in a form the opaque reader can show.
// Pages and style sheets stay text, so they can be checked before they render.
// Everything else becomes a data address, which the inner page frames may load.
type File = { data: string; type: string };
const files = new Map<string, File>();
let count = 0;

/* build-reader.mjs puts this where foliate-js would create a blob address. */
export async function bookURL(data: BlobPart, type: string) {
  if (/xhtml|text\/html|text\/css/.test(type)) {
    const key = "text:" + ++count;
    files.set(key, { data: String(data), type });
    return key;
  }
  return new Promise<string>((done, fail) => {
    const reader = new FileReader();
    reader.onload = () => done(reader.result as string);
    reader.onerror = () => fail(reader.error);
    reader.readAsDataURL(new Blob([data], { type }));
  });
}
export const readFile = (key: string) => files.get(key);
export const forgetFiles = () => files.clear();

/* One style sheet with the sheets it imports written into it. */
export function sheetText(key: string, seen: string[] = []): string {
  if (seen.includes(key)) return "";
  return withImports(files.get(key)?.data || "", [...seen, key]);
}
export function withImports(css: string, seen: string[] = []) {
  return css.replace(
    /@import\s+(?:url\()?\s*["']?(text:\d+)["']?\s*\)?([^;]*);/gi,
    (_, key, media) => {
      const text = sheetText(key, seen);
      return media.trim() ? `@media ${media}{${text}}` : text;
    },
  );
}

// Fonts only load from the document itself, and once is enough.
const faces = new Set<string>();
const faceStyle = document.createElement("style");
export function resetFaces() {
  faces.clear();
  faceStyle.textContent = "";
  document.head.append(faceStyle);
}

/* The rules of a flowing book share a document with the reader, so its html
   and body rules move to elements that stand in for them. */
export function scopeSheet(css: string) {
  const fit = (size: number) => (_: string, n: string) =>
    (parseFloat(n) * size) / 100 + "px";
  const text = css
    .split(/(url\("[^"]*"\))/)
    .map((part, i) =>
      i % 2
        ? part
        : part
            .replace(/(?<=[{\s;])-epub-/gi, "")
            .replace(/(\d*\.?\d+)vw\b/gi, fit(innerWidth))
            .replace(/(\d*\.?\d+)vh\b/gi, fit(innerHeight)),
    )
    .join("");
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(text);
  let rootSize = "";
  const walk = (rules: CSSRuleList) => {
    for (const rule of rules) {
      if (rule instanceof CSSStyleRule) {
        const selector = rule.selectorText;
        if (/^(html|:root)$/i.test(selector) && rule.style.fontSize) {
          // The real root takes this size, which is what rem measures.
          rootSize = rule.style.fontSize;
          rule.style.fontSize = "";
        }
        rule.selectorText = selector
          .replace(/(^|[\s>+~,(|])(html|body)(?![\w-])/gi, "$1book-$2")
          .replace(/:root\b/gi, "book-html");
      } else if ("cssRules" in rule) walk(rule.cssRules as CSSRuleList);
    }
  };
  walk(sheet.cssRules);
  const kept: string[] = [];
  for (const rule of sheet.cssRules) {
    if (rule instanceof CSSFontFaceRule) {
      if (!faces.has(rule.cssText)) {
        faces.add(rule.cssText);
        faceStyle.append(rule.cssText + "\n");
      }
    } else if (!(rule instanceof CSSPageRule)) kept.push(rule.cssText);
  }
  return { css: kept.join("\n"), rootSize };
}
