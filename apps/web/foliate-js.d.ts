declare module "foliate-js/paginator.js";
declare module "foliate-js/fixed-layout.js";
declare module "foliate-js/epub.js" {
  // The package has no types. book.ts names the parts it uses.
  export const EPUB: any;
}
declare module "foliate-js/vendor/zip.js" {
  type Entry = {
    filename: string;
    uncompressedSize: number;
    getData<T>(writer: { type?: T }): Promise<T>;
  };
  export function configure(options: { useWebWorkers: boolean }): void;
  export class BlobReader {
    constructor(file: Blob);
  }
  export class BlobWriter {
    type?: Blob;
    constructor(type?: string);
  }
  export class TextWriter {
    type?: string;
  }
  export class ZipReader {
    constructor(reader: BlobReader);
    getEntries(): Promise<Entry[]>;
  }
}
