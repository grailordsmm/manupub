// Bundle the sandboxed reader with foliate-js, adapted to an opaque frame.
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { build } from "esbuild";

const folder = "node_modules/foliate-js/";
function swap(source, start, end, text) {
  const from = source.indexOf(start);
  const to = source.indexOf(end, from);
  if (from < 0 || to < 0 || source.indexOf(start, from + 1) >= 0)
    throw Error("foliate-js changed. Review page-view.ts. Missing: " + start);
  return source.slice(0, from) + text + source.slice(to);
}
await build({
  entryPoints: ["reader.ts"],
  outfile: "public/reader.js",
  bundle: true,
  minify: true,
  // The MIT license asks for its notice in every copy.
  banner: {
    js:
      "/*!\nfoliate-js\n" + (await readFile(folder + "LICENSE", "utf8")) + "*/",
  },
  plugins: [
    {
      name: "page-view",
      setup(b) {
        b.onLoad({ filter: /foliate-js[\\/]paginator\.js$/ }, async (args) => {
          let source = await readFile(args.path, "utf8");
          source = swap(
            source,
            "class View {",
            "// NOTE: everything here assumes",
            `import { View } from ${JSON.stringify(resolve("page-view.ts"))}\n`,
          );
          // Rectangles start at the reader's edge instead of a frame's.
          source = swap(
            source,
            ": f => f\n",
            "\n",
            `: (x => ({ left, right }) => ({ left: left - x, right: right - x }))(
              this.#view.document.documentElement.getBoundingClientRect().left)`,
          );
          return { contents: source, loader: "js" };
        });
        b.onLoad({ filter: /foliate-js[\\/]epub\.js$/ }, async (args) => {
          // Blob addresses do not reach the frames of fixed pages.
          let source = swap(
            await readFile(args.path, "utf8"),
            "const url = URL.createObjectURL(new Blob([newData]",
            "\n",
            "const url = await bookURL(newData, newType)",
          );
          // Say when the narration of a book is over.
          source = swap(
            source,
            "const href = section?.id\n        if (!href) return",
            "\n\n",
            "const href = section?.id\n        if (!href) return this.dispatchEvent(new Event('end'))",
          );
          const files = JSON.stringify(resolve("book-files.ts"));
          return {
            contents: `import { bookURL } from ${files}\n` + source,
            loader: "js",
          };
        });
        b.onLoad(
          { filter: /foliate-js[\\/]fixed-layout\.js$/ },
          async (args) => {
            let source = await readFile(args.path, "utf8");
            source = swap(
              source,
              "'allow-same-origin allow-scripts'",
              ")",
              "'allow-scripts'",
            );
            // The reader has measured the page, because it cannot look inside.
            source = swap(
              source,
              "return new Promise(resolve => {",
              "    #render(side = this.#side) {",
              `srcOption.frame = iframe
        return new Promise(resolve => {
            iframe.addEventListener('load', () => resolve({
                element, iframe,
                width: srcOption.width, height: srcOption.height,
            }), { once: true })
            iframe.srcdoc = srcOption.html
        })
    }
`,
            );
            // The reader decides when facing pages fit. A page without a
            // partner is shown alone.
            source = swap(
              source,
              "const portrait = this.spread",
              "this.#portrait = portrait",
              "const portrait = this.single || !!left.blank || !!right.blank\n        ",
            );
            source = swap(
              source,
              "this.side === 'left'",
              "\n",
              "this.#side === 'left'",
            );
            return { contents: source, loader: "js" };
          },
        );
      },
    },
  ],
});
await build({
  entryPoints: ["page-frame.ts"],
  outfile: "public/page-frame.js",
  bundle: true,
  minify: true,
});
