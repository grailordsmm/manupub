export type Job = {
  id: string;
  revision: number;
  sequence: number;
  state: string;
  artifacts: { kind: string; sizeBytes: number }[];
  warnings: WarningItem[];
  error?: { message: string; stage: string; retryable: boolean };
};
type WarningItem = { code: string; message: string; sourceRef?: string };
export type Caps = {
  inputs: string[];
  maxBytes: number;
  draftIdleSeconds: number;
  csrfToken: string;
  browserToken?: string | null;
  siteKey?: string | null;
  testing?: boolean;
  currentJob: Job | null;
};
/* What the public service accepts. The landing page describes it until the API
   answers, so the text is also in the page that search engines read. Keep it the
   same as FORMATS, LIMIT and TTL in the backend. */
export type Offer = Pick<Caps, "inputs" | "maxBytes" | "draftIdleSeconds">;
export const offer: Offer = {
  inputs: ["docx", "doc", "epub", "pdf"],
  maxBytes: 50_000_000,
  draftIdleSeconds: 600,
};
export type Meta = {
  title: string;
  author: string;
  language: string;
  publisher: string;
  isbn: string;
};
export const markTags = {
  bold: "strong",
  italic: "em",
  underline: "u",
  strike: "s",
};
export type PageMark = keyof typeof markTags;
export type PageLine = {
  kind: "paragraph" | "bullet" | "ordered" | "quote" | "rule";
  align: "left" | "center" | "right" | null;
  runs: { text: string; marks: PageMark[]; href?: string | null }[];
};
export type PageBody = string | PageLine[];
export function pageLines(body: PageBody): PageLine[] {
  return typeof body === "string"
    ? body.split(/\r\n|[\r\n\u0085\u2028\u2029]/).map((text) => ({
        kind: "paragraph",
        align: null,
        runs: text ? [{ text, marks: [] }] : [],
      }))
    : body;
}
export function hasText(body: PageBody) {
  return typeof body === "string"
    ? !!body.trim()
    : body.some((line) => line.runs.some((run) => run.text.trim()));
}
export type Settings = {
  mode: string;
  template: string | null;
  metadata: Meta | null;
  toc: string;
  coverId: string | null;
  removeRunning?: boolean;
  /* How double pages of a fixed PDF are shown. */
  pageView?: "single" | "spreads";
  chapters?: Record<string, boolean>;
  chapterNames?: Record<string, string>;
  /* Pages a template adds because the file has none. */
  pages?: string[];
  pageText?: Record<string, PageBody>;
  /* Null keeps the template's own fonts. */
  fonts?: Fonts | null;
};
export type Fonts = Partial<
  Record<"title" | "subtitle" | "author" | "headings" | "body", string | null>
>;
export type Layout = {
  kind: "text" | "pictures" | "cookbook" | "designed";
  fixed: boolean;
  pages: number;
  picturePages: number;
};
export type Chapter = {
  id: string;
  label: string;
  detected: boolean;
  reviewReason?: string;
};
export type Analysis = {
  existingPages?: Record<
    string,
    {
      section: number;
      start: number;
      count: number;
      text: string;
      rich?: PageBody;
    }
  >;
  format: string;
  counts: Record<string, number>;
  toc: string;
  ocrReview?: {
    count: number;
    locations: { page: number; confidence: number; xPt: number; yPt: number }[];
    words?: { page: number; text: string; confidence: number; image: string }[];
  };
  ocrPages?: number[];
  runningMatter?: { pages: number; example: string | null } | null;
  /* The double pages of a PDF that can become single pages. */
  fixedPlan?: { spreadPages?: number[] } | null;
  chapters?: Record<string, Chapter[]>;
  modelVersion?: number;
  cover: boolean;
  /* The file already shows a cover, which a new one replaces. */
  hasCover?: boolean;
  /* The usual pages this file lacks. */
  pages?: string[];
  metadata: Partial<Meta>;
  modes: string[];
  recommendedMode: string;
  reason: string;
  layout?: Layout | null;
  templates: string[];
  template?: string;
  reviewItems: { issueId: string; options: string[]; message: string }[];
  warnings: WarningItem[];
  lastConfig: Settings | null;
};
export type Report = {
  advancedLayout?: {
    liveTextPages: number;
    embeddedFonts: number;
    panelCount: number;
    spread: "single" | "ltr" | "rtl";
    fallbackPages: { page: number; reason: string }[];
    paintedTextPages: number[];
    imageOnlyPages: number[];
    standardFontPages: number[];
  };
  layout?: "fixed" | "reflowable";
  epubcheck: string;
  checks: { messages: { severity: string; message?: string; ID?: string }[] }[];
  repairs: string[];
  sections?: number;
  assets?: number;
  pages?: number;
  hasCover?: boolean;
};
function problem(code: string, path: string, status: number) {
  const messages: Record<string, string> = {
    csrf: "We couldn’t verify this session. Copy any unsaved text, then reload the page.",
    conflict:
      "This book has changed. Copy any unsaved edits, then reload to open the latest version.",
    checkpoint:
      "We can’t use the stored copy. Upload your original file again.",
    challenge: "We couldn’t verify the upload. Complete verification again.",
    rate: "You’ve made several requests. Wait a minute, then try again.",
    attempts:
      "This book has reached its attempt limit. Save any available EPUB before starting over.",
    tickets: "Too many downloads are pending. Wait a minute and try again.",
    capacity: "We’re busy. Try again in a moment.",
    unavailable: "We couldn’t connect. Try again in a moment.",
  };
  if (path === "contact") {
    if (code === "rate") return messages.rate;
    if (code === "challenge")
      return "We couldn’t verify you. Complete verification again.";
    if (code === "invalid_request")
      return "We couldn’t accept this message. Check your details and try again.";
    return "We couldn’t send your message. Try again, or email contact@manupub.com.";
  }
  if (path.startsWith("session/") && status !== 410)
    return "We couldn’t confirm deletion. Check your connection and try again.";
  if (Object.hasOwn(messages, code)) return messages[code];
  if (status === 429 || status === 503)
    return "We’re busy. Try again in a moment.";
  if (path === "capabilities")
    return "We couldn’t connect. Try again in a moment.";
  if (path === "upload")
    return code === "signature"
      ? "The file contents don’t match its extension. Export a new copy in a supported format."
      : "We couldn’t upload this file. Check its format and size, then try again.";
  if (path.startsWith("cover/"))
    return "We couldn’t open this cover. Choose a still JPG or PNG up to 10 MB and 60 megapixels.";
  if (path === "convert")
    return "We couldn’t apply these settings. Review your details and selected pages, then try again.";
  if (path.endsWith("/ticket"))
    return "We couldn’t start the download. Choose Download EPUB to try again.";
  if (path.endsWith("/cancel"))
    return "We couldn’t stop this task. Check its progress and try again.";
  return "We couldn’t restart this task. Try again in a moment.";
  return "We couldn’t open this book. Reload the page to try again.";
}
export class Failure extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
let csrf = "";
export async function request<T>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
  idempotency?: string,
  signal?: AbortSignal,
): Promise<T> {
  const headers: Record<string, string> = { "X-CSRF-Token": csrf };
  if (idempotency) headers["Idempotency-Key"] = idempotency;
  if (body && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const unavailable = () =>
    new Failure(
      503,
      path.startsWith("session/")
        ? problem("", path, 0)
        : "We couldn’t connect. Check your connection and try again.",
    );
  const r = await fetch("/api/" + path, {
    method,
    signal,
    headers,
    body: body instanceof FormData ? body : JSON.stringify(body),
    cache: "no-store",
  }).catch(() => {
    throw unavailable();
  });
  if (r.status === 204) return undefined as T;
  const result = await r.json().catch(() => {
    throw unavailable();
  });
  if (!r.ok)
    throw new Failure(r.status, problem(result.error?.code, path, r.status));
  if (path === "capabilities") {
    if (!result.draftIdleSeconds)
      throw new Failure(
        503,
        "The file service needs an update. Try again after it restarts.",
      );
  }
  if (result.csrfToken) csrf = result.csrfToken;
  return result;
}
export function upload(
  file: File,
  caps: Caps,
  progress: (n: number) => void,
  signal: AbortSignal,
) {
  const form = new FormData();
  form.append("file", file);
  form.append("turnstileToken", caps.browserToken || "");
  form.append("allowExternalAi", "false");
  return new Promise<Job>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload");
    xhr.responseType = "json";
    xhr.setRequestHeader("X-CSRF-Token", csrf);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) progress(Math.round((100 * e.loaded) / e.total));
    };
    xhr.onload = () =>
      xhr.status === 201
        ? resolve(xhr.response)
        : reject(
            new Failure(
              xhr.status,
              problem(xhr.response?.error?.code, "upload", xhr.status),
            ),
          );
    xhr.onerror = () =>
      reject(
        new Error(
          "The upload stopped. Check your connection and choose Retry Upload.",
        ),
      );
    signal.addEventListener("abort", () => {
      xhr.abort();
      reject(signal.reason);
    });
    xhr.send(form);
  });
}
async function artifact(
  job: Job,
  kind: "epub" | "report",
  signal?: AbortSignal,
) {
  const { token } = await request<{ token: string }>(
    `jobs/${job.id}/ticket`,
    {
      kind,
      revision: job.revision,
    },
    "POST",
    undefined,
    signal,
  );
  const r = await fetch(`/api/download/${job.id}?kind=${kind}`, {
    signal,
    cache: "no-store",
    headers: { Authorization: "Bearer " + token },
  });
  if (!r.ok)
    throw new Failure(
      r.status,
      "We couldn’t start the download. Choose Download EPUB to try again.",
    );
  return r.blob();
}
// The EPUB request consumes the server copy. Collect the optional material
// first, without making the book depend on a successful report.
export async function collect(job: Job) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  try {
    const report = await artifact(job, "report", controller.signal)
      .then(async (blob) => JSON.parse(await blob.text()) as Report)
      .catch(() => null);
    clearTimeout(timeout);
    const epub = await artifact(job, "epub");
    if (
      !epub.size ||
      epub.size !== job.artifacts.find((a) => a.kind === "epub")?.sizeBytes
    )
      throw Error("Incomplete transfer");
    return { epub, report };
  } finally {
    clearTimeout(timeout);
  }
}

export function bytes(n: number) {
  return n >= 1000000
    ? (n / 1000000).toFixed(2) + " MB"
    : Math.max(1, Math.ceil(n / 1000)) + " KB";
}
export const labels: Record<string, string> = {
  preserve_formatting: "Keep My Formatting",
  apply_template: "Apply a Template",
  preserve_layout: "Keep the Page Layout",
};
// An EPUB that keeps its own package has no book settings to change.
export function keepsPackage(info: Analysis, settings: Settings) {
  return info.format === "epub" && settings.mode !== "apply_template";
}
export const reading = ["validating", "extracting", "analyzing"];
export const stages: Record<string, string> = {
  validating: "Checking the File",
  extracting: "Reading Text and Images",
  analyzing: "Checking the Book’s Structure",
  formatting: "Applying Your Choices",
  generating: "Building the EPUB",
  validating_epub: "Checking the EPUB",
  repairing: "Fixing EPUB Errors",
  quality_checking: "Verifying the Contents",
};
// A repair happens only when the test finds something, so it is not announced.
export const converting = [
  "formatting",
  "generating",
  "validating_epub",
  "quality_checking",
];
export function plural(n: number, one: string, many = one + "s") {
  return `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
}
export function validIsbn(value: string) {
  const s = value.replace(/^\s*(urn:)?isbn[:\s]*/i, "").replace(/[\s-]/g, "");
  if (/^\d{9}[\dX]$/i.test(s))
    return (
      Array.from(s).reduce(
        (sum, c, i) => sum + (10 - i) * (/x/i.test(c) ? 10 : Number(c)),
        0,
      ) %
        11 ===
      0
    );
  return (
    /^97[89]\d{10}$/.test(s) &&
    Array.from(s).reduce((sum, c, i) => sum + Number(c) * (i % 2 ? 3 : 1), 0) %
      10 ===
      0
  );
}
const names = new Intl.DisplayNames(["en"], { type: "language" });
export function languageName(code: string) {
  try {
    return names.of(code) || code;
  } catch {
    return code;
  }
}
export const languages = (
  "af ar bg bn ca cs cy da de el en en-GB en-US es et eu fa fi fr ga gl gu he hi hr hu hy id is it ja ka ko " +
  "lt lv mk ml mr ms mt nb nl nn pa pl pt pt-BR ro ru sk sl sq sr sv sw ta te th tl tr uk ur vi zh"
)
  .split(" ")
  .map((code) => [code, languageName(code)] as const)
  .sort((a, b) => a[1].localeCompare(b[1]));
// Changes to the book itself. Other warnings are advice and stay in the report.
function material(code: string) {
  return (
    code.startsWith("changed_") ||
    [
      "image_link",
      "link_removed",
      "extra_details",
      "page_list",
      "contents_page",
      "image_review",
      "image_pages",
      "region_picture",
      "source_missing",
      "lines_joined",
      "typed_table",
      "links_removed",
      "rules_omitted",
      "ocr_review",
      "columns",
      "layout_review",
    ].includes(code)
  );
}
export function notices(items: WarningItem[]) {
  return Array.from(
    new Set(
      items
        .filter((v) => material(v.code))
        .map((v) => {
          const page = /^page(\d+)$/.exec(v.sourceRef || "")?.[1];
          const msg = v.message.replace(
            /^(?:To keep all your content, )?Manupub /,
            "We ",
          );
          if (v.code === "layout_review" || v.code === "columns")
            return page
              ? "Check the reading order of the columns on PDF page " +
                  page +
                  "."
              : "Check the reading order of pages with columns.";
          if (v.code === "ocr_review" && page)
            return (
              "We read text from a scan. Check names, numbers and accents against PDF page " +
              page +
              "."
            );
          return msg;
        }),
    ),
  );
}
export const pageLabels: Record<string, string> = {
  title: "Title Page",
  copyright: "Copyright",
  dedication: "Dedication",
  preface: "Preface",
  acknowledgments: "Acknowledgements",
  "about-the-author": "About the Author",
};

export function pageValue(s: Settings, key: string, a: Analysis) {
  const value =
    s.pageText?.[key] ??
    a.existingPages?.[key]?.rich ??
    a.existingPages?.[key]?.text;
  if (value !== undefined) return value;
  if (key !== "copyright") return "";
  const author = s.metadata?.author.trim();
  const notice = `© ${new Date().getUTCFullYear()}${author ? " " + author : ""}`;
  return /^en\b/i.test(s.metadata?.language || "")
    ? notice + ". All rights reserved."
    : notice;
}

/* Keep disabled drafts in the form only. */
export function selectedPages(s: Settings, a: Analysis) {
  const pages =
    s.mode === "apply_template"
      ? (s.pages || []).filter((id) => a.pages?.includes(id))
      : [];
  const pageText: Record<string, PageBody> = Object.fromEntries(
    pages.filter((id) => id !== "title").map((id) => [id, pageValue(s, id, a)]),
  );
  return { pages, pageText };
}
export function fileName(title?: string | null) {
  const clean = (title || "")
    .replace(/[<>:"/\\|?*\u0000-\u001f\u007f]+/g, " ")
    .replace(/\s+/g, " ")
    .slice(0, 100)
    .replace(/^[. ]+|[. ]+$/g, "");
  if (!clean) return "book.epub";
  return (
    clean +
    (/^(con|prn|aux|nul|com\d|lpt\d)$/i.test(clean) ? " book" : "") +
    ".epub"
  );
}
