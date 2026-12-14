import fs from "node:fs/promises";
import path from "node:path";

/** Safe access to the shared storage volume: no path may escape the root. */
export class Storage {
  readonly root: string;

  constructor(root: string) {
    this.root = path.resolve(root);
  }

  resolve(relative: string): string {
    const clean = relative.replace(/\\/g, "/").replace(/^\/+/, "");
    if (clean.split("/").includes("..")) throw new Error(`path escapes storage: ${relative}`);
    const file = path.resolve(this.root, clean);
    if (file !== this.root && !file.startsWith(this.root + path.sep)) {
      throw new Error(`path escapes storage: ${relative}`);
    }
    return file;
  }

  /** Absolute path for an output file; its folder is created. */
  async output(relative: string): Promise<string> {
    const file = this.resolve(relative);
    await fs.mkdir(path.dirname(file), { recursive: true });
    return file;
  }

  relative(file: string): string {
    return path.relative(this.root, file).split(path.sep).join("/");
  }
}
