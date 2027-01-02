import { useEffect, useRef, useState } from "react";
import {
  collect,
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
    [result, setResult] = useState<Awaited<ReturnType<typeof collect>> | null>(
      null,
    );
  // False until the first answer about uploads, or its failure.
  const [asked, setAsked] = useState(false);
  const [transferFailed, setTransferFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const resume = useRef<number | null>(null);
  const delivery = useRef<{
    id: string;
    promise: ReturnType<typeof collect>;
  } | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null),
    [cover, setCover] = useState<File | null>(null),
    [gone, setGone] = useState(false),
    [offline, setOffline] = useState(false);
  const [language, setLanguage] = useState("");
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
    setTransferFailed(false);
    resume.current = null;
    delivery.current = null;
    stored.current = null;
    setSettings(null);
    setResult(null);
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
        // The author's own design comes first, unless the pages are the design.
        mode:
          a.recommendedMode !== "preserve_layout" &&
          a.modes.includes("preserve_formatting")
            ? "preserve_formatting"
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
    const data = await request<Caps>("capabilities").finally(() =>
      setAsked(true),
    );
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
        if (j.state === "ready") {
          go(4);
          setTransferFailed(false);
          try {
            const a = await request<Analysis>(
              "analysis/" + j.id + "?compact=true",
            );
            if (gone) return;
            adopt(a);
            // Duplicate events must not start a second consuming request.
            if (delivery.current?.id !== j.id)
              delivery.current = { id: j.id, promise: collect(j) };
            const received = await delivery.current.promise;
            if (gone) return;
            setResult(received);
            go(5);
          } catch {
            if (!gone) {
              delivery.current = null;
              setTransferFailed(true);
            }
          }
        } else {
          const a = await request<Analysis>(
            "analysis/" + j.id + "?compact=true",
          );
          if (gone) return;
          adopt(a);
          const target = resume.current;
          if (target !== 4) resume.current = null;
          go(
            a.reviewItems.some((i) => i.issueId === "epub_review") ||
              target === 3 ||
              target === 4
              ? 3
              : 2,
          );
        }
      }
    }
    sync().catch((e) => {
      if (!gone) fail(e);
    });
    return () => {
      gone = true;
    };
  }, [job?.id, job?.sequence, attempt]);
  // Only activity in an unfinished draft can renew its editing window.
  useEffect(() => {
    if (job?.state !== "awaiting_configuration") return;
    let changed = false;
    const touch = () => {
      changed = true;
    };
    const events = ["input", "pointerdown", "keydown", "scroll"];
    for (const name of events) window.addEventListener(name, touch, true);
    const interval = setInterval(() => {
      if (!changed) return;
      changed = false;
      void request<Caps>("capabilities").catch(() => {
        changed = true;
      });
    }, 30000);
    return () => {
      for (const name of events) window.removeEventListener(name, touch, true);
      clearInterval(interval);
    };
  }, [job?.id, job?.state]);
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
        if (resume.current && live.currentJob)
          throw new Error(
            "Another book is open in this browser. Finish it before uploading again.",
          );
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
        pageView:
          settings.mode === "preserve_layout" &&
          info.fixedPlan?.spreadPages?.length
            ? settings.pageView || "single"
            : "single",
        chapters: Object.fromEntries(
          (info.chapters?.[settings.mode] || [])
            .filter(
              (r) => (settings.chapters?.[r.id] ?? r.detected) !== r.detected,
            )
            .map((r) => [r.id, !r.detected]),
        ),
        chapterNames: Object.fromEntries(
          (info.chapters?.[settings.mode] || [])
            .filter((r) => {
              const name = settings.chapterNames?.[r.id]?.trim();
              return (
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
      setResult(null);
      delivery.current = null;

      receive(updated);
    });
  }
  /* Ends an upload that is still on its way. Nothing was stored yet. */
  function stopUpload() {
    sending.current?.abort();
    clear();
    setNotice("Upload canceled. Choose a file when you’re ready.");
  }
  function cancel() {
    if (!job) return;
    void perform(async () =>
      receive(
        await request<Job>(
          `jobs/${job.id}/cancel`,
          { revision: job.revision },
          "POST",
        ),
      ),
    );
  }
  // Changes and retries start over from the File in this tab. If required,
  // verification runs again in the upload step.
  function reupload(target: number) {
    if (!file || busy) return;
    resume.current = target;
    setJob(null);
    setInfo(null);
    stored.current = null;
    change({ coverId: null });
    go(1);
    if (!caps?.siteKey) start(file);
  }
  useEffect(() => {
    if (
      resume.current === 4 &&
      job?.state === "awaiting_configuration" &&
      step === 3 &&
      info &&
      settings &&
      !busy
    ) {
      resume.current = null;
      convert();
    }
  }, [job?.state, step, info, settings, busy]);
  function reset(done = "") {
    void perform(async () => {
      if (
        job &&
        (job.state !== "ready" || !result) &&
        !["failed", "cancelled"].includes(job.state)
      ) {
        try {
          await request("session/" + job.id, undefined, "DELETE");
        } catch (e) {
          if (!(e instanceof Failure && [404, 410].includes(e.status))) throw e;
        }
      }
      clear();
      setNotice(done);
    });
  }
  function download() {
    if (!result) return;
    const blob = result.epub;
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
  }
  return {
    caps,
    proof,
    setProof,
    language,
    setLanguage,
    reupload,
    result,
    transferFailed,
    retryTransfer: () => setAttempt((n) => n + 1),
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
    report: result?.report,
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

    customFonts,
    setCustomFonts,
    coverError,
    setCoverError,
    asked,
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
    cancel,
    download,
    cover,
    setCover,
  };
}
export type Workspace = ReturnType<typeof useBook>;
