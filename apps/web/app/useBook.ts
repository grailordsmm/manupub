import { useEffect, useRef, useState } from "react";
import {
  artifact,
  Failure,
  fileName,
  keepsPackage,
  reading,
  request,
  selectedPages,
  stages,
  upload,
  type Analysis,
  type Caps,
  type Job,
  type Report,
  type Settings,
} from "./api";
import type { Question } from "@/components/confirm";

export function useBook() {
  const [caps, setCaps] = useState<Caps | null>(null),
    [file, setFile] = useState<File | null>(null),
    [job, setJob] = useState<Job | null>(null),
    [info, setInfo] = useState<Analysis | null>(null);
  const [step, go] = useState(1),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [progress, setProgress] = useState<number | null>(null),
    [report, setReport] = useState<Report | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null),
    [cover, setCover] = useState<File | null>(null),
    [gone, setGone] = useState(false),
    [offline, setOffline] = useState(false);
  const [language, setLanguage] = useState(""),
    [adjusting, setAdjusting] = useState(false);
  const [proof, setProof] = useState("");
  const [challenge, setChallenge] = useState(0);
  const [question, setQuestion] = useState<Question | null>(null);
  const [notice, setNotice] = useState("");
  // The picture the server already has, so it is sent only once.
  const stored = useRef<File | null>(null);
  const sending = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const native = !!(info && settings && keepsPackage(info, settings));
  const stageName = (state: string) =>
    native && state === "generating" ? "Preparing the File" : stages[state];
  const active = job && stageName(job.state);
  const [reportError, setReportError] = useState(false);
  const [customFonts, setCustomFonts] = useState<Settings["fonts"]>(null);
  const [coverError, setCoverError] = useState("");
  /* Resolves once the visitor answers. A closed dialog counts as no. */
  function ask(q: Omit<Question, "answer">) {
    if (q.offerDownload) {
      setError("");
      setNotice("");
    }
    return new Promise<boolean>((resolve) =>
      setQuestion({
        ...q,
        answer: (yes) => {
          if (q.offerDownload) {
            setError("");
            setNotice("");
          }
          setQuestion(null);
          resolve(yes);
        },
      }),
    );
  }
  function receive(j: Job) {
    setJob((old) =>
      old && (old.id !== j.id || old.sequence >= j.sequence) ? old : j,
    );
  }
  function clear(missing = false) {
    generation.current++;
    question?.answer(false);
    setJob(null);
    setInfo(null);
    setCustomFonts(null);
    setCoverError("");
    setReportError(false);
    setSettings(null);
    setReport(null);
    setCover(null);
    setFile(null);
    go(1);
    setProgress(null);
    setError("");
    setGone(missing);
    setOffline(false);
    setBusy(false);
    setProof("");
    setLanguage("");
    setAdjusting(false);
  }
  function adopt(a: Analysis) {
    setInfo(a);
    // A repaired EPUB was converted without metadata, which a template needs.
    // Details left empty come back as null, while fields hold text.
    const found = a.lastConfig?.metadata || a.metadata;
    const metadata = {
      title: found.title || "",
      author: found.author || "",
      language: found.language || "en",
      publisher: found.publisher || "",
      isbn: found.isbn || "",
    };
    setSettings((prev) => {
      if (prev) return prev;
      if (a.lastConfig) return { ...a.lastConfig, metadata };
      return {
        // Templates come first, unless the pages themselves are the design.
        mode:
          a.recommendedMode !== "preserve_layout" &&
          a.modes.includes("apply_template")
            ? "apply_template"
            : a.recommendedMode,
        template: a.template || "fiction-hearth",
        metadata,
        toc: a.toc,
        coverId: null,
        removeRunning: !!a.runningMatter,
        chapters: {},
        chapterNames: {},
        pages: [],
        fonts: null,
      };
    });
  }
  function fail(e: unknown) {
    if (e instanceof Failure && e.status === 410) {
      clear(true);
      return;
    }
    setError(
      e instanceof Failure
        ? e.message
        : "We couldn’t complete this request. Check your connection and try again.",
    );
  }
  async function perform(fn: () => Promise<void>) {
    if (busy) return;
    const gen = generation.current;
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      if (gen === generation.current) fail(e);
    } finally {
      if (gen === generation.current) setBusy(false);
    }
  }
  async function restore() {
    const data = await request<Caps>("capabilities");
    setCaps(data);
    if (data.currentJob) receive(data.currentJob);
    else if (!data.browserToken && !data.siteKey)
      setError("Uploads are temporarily unavailable.");
  }
  useEffect(() => {
    void perform(restore);
  }, []);
  useEffect(() => {
    if (!job || !active) return;
    let closed = false,
      timer: ReturnType<typeof setTimeout>;
    const source = new EventSource("/api/jobs/" + job.id + "/events");
    async function poll() {
      try {
        const j = await request<Job>("jobs/" + job!.id);
        if (closed) return;
        receive(j);
        setOffline(false);
        if (!stages[j.state]) return;
      } catch (e) {
        if (closed) return;
        if (e instanceof Failure && [410, 404].includes(e.status)) {
          clear(true);
          return;
        }
        setOffline(true);
      }
      timer = setTimeout(poll, 1200);
    }
    source.addEventListener("job", (e) => {
      const j: Job = JSON.parse(e.data);
      if (!closed && j.sequence > job.sequence) {
        receive(j);
        if (!stages[j.state]) source.close();
      }
    });
    source.onerror = () => {
      source.close();
      if (!closed) void poll();
    };
    return () => {
      closed = true;
      source.close();
      clearTimeout(timer);
    };
  }, [job?.id, job?.revision, !!active]);
  useEffect(() => {
    if (!job) return;
    const j = job;
    let gone = false;
    async function sync() {
      if (j.state === "uploaded") {
        go(1);
        const updated = await request<Job>(
          "analyze",
          { id: j.id, revision: j.revision, language: language || null },
          "POST",
          "analyze-" + j.revision,
        );
        if (!gone) receive(updated);
      } else if (stages[j.state]) {
        go(reading.includes(j.state) ? 1 : 4);
      } else if (["cancelled", "failed"].includes(j.state)) {
        const unread = j.error
          ? reading.includes(j.error.stage)
          : !info && j.revision === 0;
        go(unread ? 1 : 4);
      } else if (j.state === "awaiting_configuration" || j.state === "ready") {
        const a = await request<Analysis>("analysis/" + j.id);
        if (gone) return;
        adopt(a);
        if (j.state === "ready") {
          go(5);
          setReportError(false);
          try {
            const result = await artifact(j, "report");
            const qa = JSON.parse(await result.text());
            if (!gone) setReport(qa);
          } catch {
            if (!gone) setReportError(true);
          }
        } else
          go(a.reviewItems.some((i) => i.issueId === "epub_review") ? 3 : 2);
      }
    }
    sync().catch((e) => {
      if (!gone) fail(e);
    });
    return () => {
      gone = true;
    };
  }, [job?.id, job?.sequence]);
  function select(files: FileList) {
    if (busy || !(caps?.browserToken || caps?.siteKey)) return;
    setGone(false);
    setError("");
    const f = files[0],
      ext = f?.name.toLowerCase().split(".").pop() || "";
    if (!f) return;
    if (files.length > 1) return setError("Choose one file at a time.");
    if (!caps.inputs.includes(ext))
      return setError(
        `Choose a supported file type. We accept ${new Intl.ListFormat("en", { type: "disjunction" }).format(caps.inputs.map((i) => i.toUpperCase()))}.`,
      );
    if (!f.size)
      return setError(
        "This file is empty. Save a new copy with your text or pictures, then select it.",
      );
    if (f.size > caps.maxBytes)
      return setError(
        `This file is over ${caps.maxBytes / 1e6} MB. Compress large pictures or choose a smaller file.`,
      );
    setNotice("");
    setFile(f);
    // Only a PDF or a verification leaves something to decide first.
    if (ext !== "pdf" && !caps.siteKey) start(f);
  }
  function start(chosen = file) {
    if (!caps || !chosen) return;
    const stop = (sending.current = new AbortController());
    void perform(async () => {
      setProgress(0);
      try {
        const live = await request<Caps>("capabilities");
        receive(
          live.currentJob ||
            (await upload(
              chosen,
              {
                ...live,
                browserToken: live.siteKey ? proof : live.browserToken,
              },
              setProgress,
              stop.signal,
            )),
        );
      } finally {
        if (caps.siteKey) {
          setProof("");
          setChallenge((x) => x + 1);
        }
        setProgress(null);
      }
    });
  }
  function change(patch: Partial<Settings>) {
    setSettings((prev) => (prev ? { ...prev, ...patch } : null));
    setError("");
  }
  function convert() {
    if (!settings || !job || !info) return;
    void perform(async () => {
      const editable =
        !keepsPackage(info, settings) && settings.mode !== "preserve_layout";
      let coverId = editable ? settings.coverId : null;
      if (editable && cover && !(cover === stored.current && coverId)) {
        const form = new FormData();
        form.append("file", cover);
        form.append("revision", String(job.revision));
        try {
          coverId = (
            await request<{ coverId: string }>("cover/" + job.id, form)
          ).coverId;
        } catch (e) {
          if (e instanceof Failure && e.status === 422) {
            setCoverError(e.message);
            document.querySelector<HTMLInputElement>(".cover input")?.focus();
            return;
          }
          throw e;
        }
        stored.current = cover;
        change({ coverId });
      }
      const meta = keepsPackage(info, settings) ? null : settings.metadata;
      const cfg = {
        id: job.id,
        revision: job.revision,
        mode: settings.mode,
        template: settings.mode === "apply_template" ? settings.template : null,
        metadata: meta
          ? {
              ...meta,
              publisher: meta.publisher || null,
              isbn: meta.isbn || null,
            }
          : null,
        fonts:
          settings.mode === "apply_template" ? settings.fonts || null : null,
        outputs: ["epub"],
        decisions: info.reviewItems
          .filter((i) => i.issueId === "epub_review")
          .map((i) => ({ issueId: i.issueId, optionId: "recheck" })),
        toc: settings.toc,
        coverId,
        ...selectedPages(settings, info),
        removeRunning:
          !!info.runningMatter &&
          settings.mode !== "preserve_layout" &&
          (settings.removeRunning ?? true),
        chapters: Object.fromEntries(
          (info.chapters?.[settings.mode] || [])
            .filter(
              (r) =>
                (r.detected || r.reviewReason) &&
                (settings.chapters?.[r.id] ?? r.detected) !== r.detected,
            )
            .map((r) => [r.id, !r.detected]),
        ),
        chapterNames: Object.fromEntries(
          (info.chapters?.[settings.mode] || [])
            .filter((r) => {
              const name = settings.chapterNames?.[r.id]?.trim();
              return (
                (r.detected || r.reviewReason) &&
                (settings.chapters?.[r.id] ?? r.detected) &&
                name &&
                name !== r.label
              );
            })
            .map((r) => [r.id, settings.chapterNames![r.id].trim()]),
        ),
      };
      const payload = new TextEncoder().encode(JSON.stringify(cfg));
      if (payload.length > 65536)
        throw new Failure(
          413,
          "These edits are too large to submit together. Save a copy of your new text, then shorten your added pages or chapter names.",
        );
      const bytes = await crypto.subtle.digest("SHA-256", payload);
      const key = Array.from(new Uint8Array(bytes), (b) =>
        b.toString(16).padStart(2, "0"),
      ).join("");
      const updated = await request<Job>("convert", cfg, "POST", key);
      setReport(null);
      setAdjusting(false);
      receive(updated);
    });
  }
  /* Ends an upload that is still on its way. Nothing was stored yet. */
  function stopUpload() {
    sending.current?.abort();
    clear();
    setNotice("Upload canceled. Choose a file when you’re ready.");
  }
  function control(action: "cancel" | "retry") {
    if (!job) return;
    void perform(async () =>
      receive(
        await request<Job>(
          `jobs/${job.id}/${action}`,
          { revision: job.revision },
          "POST",
          action + "-" + job.revision,
        ),
      ),
    );
  }
  function adjust() {
    if (!job) return;
    void perform(async () => {
      adopt(await request<Analysis>("analysis/" + job.id));
      setAdjusting(true);
      go(2);
    });
  }
  function reset(done = "") {
    void perform(async () => {
      if (job) await request("session/" + job.id, undefined, "DELETE");
      clear();
      setNotice(done);
    });
  }
  function download() {
    if (!job) return;
    void perform(async () => {
      const blob = await artifact(job, "epub").catch((e) => {
        throw e instanceof Failure
          ? e
          : new Failure(
              503,
              "We couldn’t start the download. Choose Download EPUB to try again.",
            );
      });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = fileName(
        info?.lastConfig?.metadata?.title || info?.metadata.title,
      );
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      setNotice(
        `Download requested for ${link.download}. Check your browser’s downloads.`,
      );
    });
  }
  return {
    caps,
    proof,
    setProof,
    language,
    setLanguage,
    adjusting,
    adjust,
    challenge,
    file,
    job,
    step,
    go: (next: number) => {
      setNotice("");
      go(next);
    },
    info,
    settings,
    report,
    busy,
    progress,
    active,
    gone,
    offline,
    error,
    setError,
    question,
    ask,
    notice,
    setNotice,
    stopUpload,
    native,
    stageName,
    reportError,
    customFonts,
    setCustomFonts,
    coverError,
    setCoverError,
    retryConnection: () => perform(restore),
    dismiss: () => {
      setError("");
      setGone(false);
    },
    select,
    start,
    reset,
    change,
    convert,
    control,
    download,
    cover,
    setCover,
  };
}
export type Workspace = ReturnType<typeof useBook>;
