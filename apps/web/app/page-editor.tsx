import { useLayoutEffect, useRef, useState } from "react";
import {
  Bold,
  Italic,
  Underline,
  List,
  ListOrdered,
  Quote,
  Minus,
  AlignLeft,
  AlignCenter,
  AlignRight,
  Link2,
  Check,
  X,
  Unlink,
  Undo2,
  Redo2,
} from "lucide-react";
import { Schema } from "prosemirror-model";
import { TextSelection, EditorState, type Command } from "prosemirror-state";
import { EditorView } from "prosemirror-view";
import { baseKeymap, toggleMark } from "prosemirror-commands";
import { history, redo, undo } from "prosemirror-history";
import { keymap } from "prosemirror-keymap";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  markTags,
  pageLines,
  type PageBody,
  type PageLine,
  type PageMark,
} from "./api";

const schema = new Schema({
  nodes: {
    doc: { content: "(paragraph | rule)+" },
    paragraph: {
      content: "text*",
      attrs: { kind: { default: "paragraph" }, align: { default: null } },
      parseDOM: [{ tag: "p" }, { tag: "blockquote", attrs: { kind: "quote" } }],
      toDOM(node) {
        const { kind, align } = node.attrs;
        return [
          kind === "quote" ? "blockquote" : "p",
          { "data-kind": kind, style: align ? "text-align:" + align : null },
          0,
        ];
      },
    },
    rule: { parseDOM: [{ tag: "hr" }], toDOM: () => ["hr"] },
    text: { inline: true },
  },
  marks: {
    link: {
      attrs: { href: {} },
      inclusive: false,
      toDOM: () => ["span", { class: "underline" }, 0],
    },
    ...Object.fromEntries(
      Object.entries(markTags).map(([name, tag]) => [
        name,
        {
          parseDOM: [
            { tag },
            ...(name === "bold"
              ? [{ tag: "b" }]
              : name === "italic"
                ? [{ tag: "i" }]
                : []),
          ],
          toDOM: () => [tag, 0] as const,
        },
      ]),
    ),
  },
});

const tools = [
  ["bold", "Bold", Bold, "Mod-b"],
  ["italic", "Italic", Italic, "Mod-i"],
  ["underline", "Underline", Underline, "Mod-u"],
] as const;

function initial(value: PageBody) {
  return EditorState.create({
    doc: schema.node(
      "doc",
      null,
      pageLines(value).map(({ kind, align, runs }) =>
        kind === "rule"
          ? schema.node("rule")
          : schema.node(
              "paragraph",
              { kind, align },
              runs.map(({ text, marks, href }) =>
                schema.text(text, [
                  ...marks.map((name) => schema.mark(name)),
                  ...(href ? [schema.mark("link", { href })] : []),
                ]),
              ),
            ),
      ),
    ),
    plugins: [
      history(),
      keymap({
        ...Object.fromEntries(
          tools.map(([mark, , , key]) => [key, toggleMark(schema.marks[mark])]),
        ),
        "Mod-z": undo,
        "Mod-Shift-z": redo,
        "Mod-y": redo,
        Enter: (state, dispatch) => {
          const { $from, empty } = state.selection;
          if (!empty || !$from.parent.isTextblock) return false;
          if (
            !$from.parent.content.size &&
            $from.parent.attrs.kind !== "paragraph"
          )
            return format("kind", "paragraph")(state, dispatch);
          dispatch?.(
            state.tr
              .split($from.pos, 1, [
                { type: schema.nodes.paragraph, attrs: $from.parent.attrs },
              ])
              .scrollIntoView(),
          );
          return true;
        },
        "Shift-Enter": baseKeymap.Enter,
      }),
      keymap(baseKeymap),
    ],
  });
}

function serialize(state: EditorState): PageLine[] {
  return state.doc.content.content.map((p) => ({
    kind: p.type === schema.nodes.rule ? "rule" : p.attrs.kind,
    align: p.attrs.align ?? null,
    runs: p.content.content.map((node) => ({
      text: node.text!,
      marks: node.marks
        .filter((m) => m.type !== schema.marks.link)
        .map((m) => m.type.name as PageMark),
      href: schema.marks.link.isInSet(node.marks)?.attrs.href ?? null,
    })),
  }));
}

function format(attr: "align" | "kind", value: string): Command {
  return (state, dispatch) => {
    const { from, to } = state.selection;
    const tr = state.tr;
    state.doc.nodesBetween(from, to, (node, pos) => {
      if (node.isTextblock)
        tr.setNodeMarkup(pos, undefined, { ...node.attrs, [attr]: value });
    });
    if (!tr.docChanged) return false;
    dispatch?.(tr);
    return true;
  };
}

const divider: Command = (state, dispatch) => {
  if (dispatch) {
    const { $to } = state.selection;
    const pos = $to.depth ? $to.after() : $to.pos;
    const tr = state.tr.insert(pos, [
      schema.node("rule"),
      schema.node("paragraph"),
    ]);
    dispatch(
      tr.setSelection(TextSelection.create(tr.doc, pos + 2)).scrollIntoView(),
    );
  }
  return true;
};

type Props = {
  id: string;
  label: string;
  value: PageBody;
  invalid: boolean;
  onChange: (value: PageBody) => void;
};

export function PageEditor({ id, label, value, invalid, onChange }: Props) {
  const mount = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const notify = useRef(onChange);
  const [state, setState] = useState(() => initial(value));
  useLayoutEffect(() => {
    notify.current = onChange;
  }, [onChange]);
  // The mounted view owns the selection and history until this page is closed.
  useLayoutEffect(() => {
    const editor = new EditorView(
      { mount: mount.current! },
      {
        state,
        dispatchTransaction(tr) {
          const next = editor.state.apply(tr);
          editor.updateState(next);
          setState(next);
          if (tr.docChanged) notify.current(serialize(next));
        },
      },
    );
    view.current = editor;
    return () => {
      editor.destroy();
      view.current = null;
    };
  }, []);

  const { from, to, empty, $from } = state.selection;
  const { kind, align } = ($from.depth ? $from.parent : state.doc.firstChild!)
    .attrs;
  const [address, setAddress] = useState<string | null>(null);
  const [error, setError] = useState(false);
  const link = schema.marks.link;
  const activeLink =
    link.isInSet($from.nodeAfter?.marks || []) ||
    link.isInSet($from.nodeBefore?.marks || []);
  function closeLink() {
    setAddress(null);
    setError(false);
    view.current!.focus();
  }
  function saveLink(remove = false) {
    let href = address!.trim();
    if (!remove) {
      try {
        const url = new URL(href);
        if (
          !["https:", "http:", "mailto:"].includes(url.protocol) ||
          (url.protocol === "mailto:" && !url.pathname.includes("@")) ||
          href.split("#").length > 2
        )
          throw Error();
        href = url.href;
      } catch {
        setError(true);
        return;
      }
    }
    let start = from,
      end = to;
    const tr = state.tr;
    if (empty && activeLink) {
      while (
        start > $from.start() &&
        activeLink.isInSet(state.doc.resolve(start).nodeBefore?.marks || [])
      )
        start -= state.doc.resolve(start).nodeBefore!.nodeSize;
      while (
        end < $from.end() &&
        activeLink.isInSet(state.doc.resolve(end).nodeAfter?.marks || [])
      )
        end += state.doc.resolve(end).nodeAfter!.nodeSize;
    }
    if (start === end && !remove) {
      tr.insertText(href, start);
      end = start + href.length;
    }
    tr.removeMark(start, end, link);
    if (!remove) tr.addMark(start, end, link.create({ href }));
    view.current!.dispatch(tr);
    closeLink();
  }
  const linked = empty ? !!activeLink : state.doc.rangeHasMark(from, to, link);
  const openLink: Command = (_, dispatch) => {
    if (dispatch) {
      const first = $from.parent.isTextblock
        ? $from.nodeAfter
        : state.doc.firstChild?.firstChild;
      setAddress(
        link.isInSet(first?.marks || [])?.attrs.href ||
          (empty && activeLink?.attrs.href) ||
          "",
      );
      setError(false);
    }
    return true;
  };
  function control(
    name: string,
    Icon: typeof Bold,
    command: Command,
    pressed?: boolean,
  ) {
    return (
      <Button
        key={name}
        type="button"
        size="icon-sm"
        variant={pressed ? "default" : "ghost"}
        title={name}
        aria-label={name}
        aria-pressed={pressed}
        disabled={!command(state)}
        onMouseDown={(e) => e.preventDefault()}
        onClick={() => {
          const editor = view.current!;
          command(editor.state, editor.dispatch, editor);
          if (command !== openLink) {
            setAddress(null);
            editor.focus();
          }
        }}
      >
        <Icon size={16} aria-hidden />
      </Button>
    );
  }

  return (
    <div
      role="group"
      aria-label={label + " editor"}
      aria-invalid={invalid}
      className="rounded-md border border-border bg-background text-foreground transition-[border-color,box-shadow] has-[.page-editor:focus]:border-selected-border aria-invalid:border-destructive aria-invalid:shadow-field-error"
    >
      <div className="flex flex-wrap items-center gap-0.5 border-b border-border p-1">
        {tools.map(([name, title, Icon]) => {
          const mark = schema.marks[name];
          const active = empty
            ? !!mark.isInSet(state.storedMarks || $from.marks())
            : state.doc.rangeHasMark(from, to, mark);
          return control(title, Icon, toggleMark(mark), active);
        })}
        {control(
          "Bulleted List",
          List,
          format("kind", kind === "bullet" ? "paragraph" : "bullet"),
          kind === "bullet",
        )}
        {control(
          "Numbered List",
          ListOrdered,
          format("kind", kind === "ordered" ? "paragraph" : "ordered"),
          kind === "ordered",
        )}
        {control(
          "Block Quote",
          Quote,
          format("kind", kind === "quote" ? "paragraph" : "quote"),
          kind === "quote",
        )}
        {control("Insert Divider", Minus, divider)}
        {control(
          "Align Left",
          AlignLeft,
          format("align", "left"),
          align === "left",
        )}
        {control(
          "Center",
          AlignCenter,
          format("align", "center"),
          align === "center",
        )}
        {control(
          "Align Right",
          AlignRight,
          format("align", "right"),
          align === "right",
        )}
        {control(linked ? "Edit Link" : "Insert Link", Link2, openLink, linked)}
        {control("Undo", Undo2, undo)}
        {control("Redo", Redo2, redo)}
      </div>
      {address !== null && (
        <div className="border-b border-border p-2">
          <label
            htmlFor={id + "Link"}
            className="pointer-events-none text-sm"
          >
            Link Address
          </label>
          <div className="flex items-center gap-1">
            <Input
              autoFocus
              id={id + "Link"}
              placeholder="https://"
              className="flex-1"
              value={address}
              aria-invalid={error}
              onChange={(e) => {
                setAddress(e.target.value);
                setError(false);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  saveLink();
                }
                if (e.key === "Escape") {
                  e.preventDefault();
                  closeLink();
                }
              }}
            />
            <Button
              type="button"
              size="icon-sm"
              title="Apply Link"
              aria-label="Apply Link"
              onClick={() => saveLink()}
            >
              <Check size={16} />
            </Button>
            {linked && (
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                title="Remove Link"
                aria-label="Remove Link"
                onClick={() => saveLink(true)}
              >
                <Unlink size={16} />
              </Button>
            )}
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              title="Cancel Link"
              aria-label="Cancel Link"
              onClick={closeLink}
            >
              <X size={16} />
            </Button>
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              Use a full web or email link, such as https://example.com or
              mailto:author@example.com.
            </p>
          )}
        </div>
      )}
      <div
        ref={mount}
        id={id}
        role="textbox"
        aria-label={label + " text"}
        aria-required
        aria-multiline
        aria-invalid={invalid}
        aria-describedby={invalid ? id + "Error" : undefined}
        onFocus={() => setAddress(null)}
        className="page-editor rounded-b-[5px] transition-colors focus:bg-selected h-32 min-h-24 resize-y overflow-auto px-3 py-2.5 text-base font-normal whitespace-pre-wrap outline-none [overflow-wrap:anywhere] sm:text-sm"
      />
    </div>
  );
}
