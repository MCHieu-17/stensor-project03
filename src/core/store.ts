import fs from "node:fs/promises";
import path from "node:path";
import type { ResearchPolicy } from "../research/schema";
import { deriveStage, isPostPending, type Project, type ProjectEvent } from "./types";
import { nowIso, sleep, slugify, shortId } from "./util";

export const ROOT = process.cwd();
export const DATA_DIR = path.join(ROOT, "data");
export const PROJECTS_DIR = path.join(DATA_DIR, "projects");
export const CACHE_DIR = path.join(DATA_DIR, "cache");
export const TTS_CACHE_DIR = path.join(CACHE_DIR, "tts");
export const LOGS_DIR = path.join(DATA_DIR, "logs");
export const LOCKS_DIR = path.join(DATA_DIR, "locks");
export const ACCEPTED_DIR = path.join(ROOT, "output", "accepted");
export const PUBLIC_DIR = path.join(ROOT, "public");

export async function ensureDirs(): Promise<void> {
  await Promise.all(
    [DATA_DIR, PROJECTS_DIR, TTS_CACHE_DIR, LOGS_DIR, LOCKS_DIR, ACCEPTED_DIR].map((dir) =>
      fs.mkdir(dir, { recursive: true }),
    ),
  );
}

export function projectDir(id: string): string {
  return path.join(PROJECTS_DIR, id);
}

export function projectFile(id: string): string {
  return path.join(projectDir(id), "project.json");
}

export async function writeJsonAtomic(file: string, value: unknown): Promise<void> {
  const tmp = `${file}.${shortId(4)}.tmp`;
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(tmp, JSON.stringify(value, null, 2), "utf8");
  await fs.rename(tmp, file);
}

export async function readJson<T>(file: string): Promise<T> {
  const raw = await fs.readFile(file, "utf8");
  return JSON.parse(raw) as T;
}

/* ------------------------------------------------------------------ */
/* Cross-process lock (Next route handlers + worker process)           */
/* ------------------------------------------------------------------ */

async function acquireLock(id: string, timeoutMs = 20_000): Promise<string> {
  const lockDir = path.join(LOCKS_DIR, `${id}.lock`);
  await fs.mkdir(LOCKS_DIR, { recursive: true });
  const started = Date.now();
  for (;;) {
    try {
      await fs.mkdir(lockDir);
      return lockDir;
    } catch (error) {
      const code = (error as NodeJS.ErrnoException).code;
      if (code !== "EEXIST") throw error;
      try {
        const stat = await fs.stat(lockDir);
        if (Date.now() - stat.mtimeMs > 30_000) {
          await fs.rm(lockDir, { recursive: true, force: true });
          continue;
        }
      } catch {
        /* lock vanished — retry */
      }
      if (Date.now() - started > timeoutMs) {
        throw new Error(`Project ${id} đang bị khoá quá lâu.`);
      }
      await sleep(40);
    }
  }
}

async function withLock<T>(id: string, fn: () => Promise<T>): Promise<T> {
  const lockDir = await acquireLock(id);
  try {
    return await fn();
  } finally {
    await fs.rm(lockDir, { recursive: true, force: true }).catch(() => undefined);
  }
}

/** Named lock for non-project stores (formats, samples). */
export function withNamedLock<T>(name: string, fn: () => Promise<T>): Promise<T> {
  return withLock(`store-${name}`, fn);
}

/* ------------------------------------------------------------------ */
/* CRUD                                                                */
/* ------------------------------------------------------------------ */

export async function createProject(
  idea: string,
  options: { researchPolicy?: ResearchPolicy; formatVersion?: string } = {},
): Promise<Project> {
  await ensureDirs();
  const slug = slugify(idea);
  let id = `${slug}-${shortId(2)}`;
  for (let attempt = 0; attempt < 5; attempt += 1) {
    try {
      await fs.access(projectDir(id));
      id = `${slug}-${shortId(3)}`;
    } catch {
      break;
    }
  }
  const at = nowIso();
  const project: Project = {
    id,
    idea: idea.trim(),
    slug,
    createdAt: at,
    updatedAt: at,
    stage: "planning",
    attempts: [
      {
        id: `att-${shortId(3)}`,
        version: 1,
        mode: "initial",
        feedback: "",
        status: "pending",
        createdAt: at,
        updatedAt: at,
        variants: [],
      },
    ],
    activeAttemptId: undefined,
    posts: [],
    events: [{ at, message: "Đã nhận ý tưởng, chờ lên kế hoạch." }],
    research: {
      policy: options.researchPolicy ?? "auto",
      status: "pending",
    },
    formatVersion: options.formatVersion ?? "v1",
  };
  for (const attempt of project.attempts) {
    attempt.formatVersion = project.formatVersion;
  }
  project.activeAttemptId = project.attempts[0].id;
  await fs.mkdir(projectDir(id), { recursive: true });
  await writeJsonAtomic(projectFile(id), project);
  return project;
}

export async function listProjects(): Promise<Project[]> {
  await ensureDirs();
  const entries = await fs.readdir(PROJECTS_DIR, { withFileTypes: true });
  const projects: Project[] = [];
  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    try {
      const project = await readJson<Project>(path.join(PROJECTS_DIR, entry.name, "project.json"));
      projects.push(project);
    } catch {
      /* ignore broken folders */
    }
  }
  projects.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  return projects;
}

export async function getProject(id: string): Promise<Project | null> {
  try {
    return await readJson<Project>(projectFile(id));
  } catch {
    return null;
  }
}

/** Remove one `<output/accepted>` folder, refusing paths outside the root. */
async function removeAcceptedDir(dirName: string): Promise<boolean> {
  if (!dirName) return false;
  const root = path.resolve(ACCEPTED_DIR);
  const target = path.resolve(root, path.basename(dirName));
  if (!target.startsWith(root + path.sep)) return false;
  try {
    await fs.rm(target, { recursive: true, force: true });
    return true;
  } catch {
    return false;
  }
}

/**
 * Delete a project and every accepted video it produced.
 *
 * Active work is rejected so a running worker cannot recreate the folder after
 * it has been removed. Shared TTS cache entries are intentionally kept because
 * they are content-addressed and may be reused by other projects.
 */
export async function deleteProject(id: string): Promise<{ acceptedDirs: string[] }> {
  if (!/^[a-zA-Z0-9._-]+$/.test(id) || id.includes("..")) {
    throw new Error("Mã dự án không hợp lệ.");
  }

  return withLock(id, async () => {
    const project = await getProject(id);
    if (!project) throw new Error(`Không tìm thấy project ${id}.`);

    const activeAttempt = project.attempts.some(
      (attempt) => attempt.status === "pending" || attempt.status === "running",
    );
    const activePost = project.posts.some(isPostPending);
    if (activeAttempt || activePost) {
      throw new Error("Dự án đang chạy. Hãy đợi hoặc huỷ video trước khi xoá.");
    }

    const acceptedDirs = new Set<string>();
    for (const post of project.posts) {
      if (post.acceptedDir) acceptedDirs.add(post.acceptedDir);
    }

    // Some older projects only recorded the output folder in metadata.json.
    try {
      const entries = await fs.readdir(ACCEPTED_DIR, { withFileTypes: true });
      for (const entry of entries) {
        if (!entry.isDirectory()) continue;
        try {
          const meta = await readJson<{ projectId?: string }>(
            path.join(ACCEPTED_DIR, entry.name, "metadata.json"),
          );
          if (meta.projectId === project.id) acceptedDirs.add(entry.name);
        } catch {
          /* not an accepted-post folder */
        }
      }
    } catch {
      /* output/accepted may not exist yet */
    }

    await fs.rm(projectDir(id), { recursive: true, force: true });

    const removed: string[] = [];
    for (const dirName of acceptedDirs) {
      if (await removeAcceptedDir(dirName)) removed.push(dirName);
    }
    return { acceptedDirs: removed };
  });
}

export async function saveProject(project: Project): Promise<void> {
  project.updatedAt = nowIso();
  project.stage = deriveStage(project);
  await writeJsonAtomic(projectFile(project.id), project);
}

/** Read-modify-write a project under a cross-process lock. */
export async function mutateProject<T>(
  id: string,
  fn: (project: Project) => T | Promise<T>,
): Promise<T> {
  return withLock(id, async () => {
    const project = await getProject(id);
    if (!project) throw new Error(`Không tìm thấy project ${id}.`);
    const result = await fn(project);
    await saveProject(project);
    return result;
  });
}

export function addEvent(project: Project, message: string): void {
  const event: ProjectEvent = { at: nowIso(), message };
  project.events.push(event);
  if (project.events.length > 200) project.events = project.events.slice(-200);
}

export async function ensureProjectSubdirs(id: string): Promise<void> {
  await Promise.all(
    ["renders", "assets", "logs"].map((dir) =>
      fs.mkdir(path.join(projectDir(id), dir), { recursive: true }),
    ),
  );
}

export async function appendLog(file: string, data: unknown): Promise<void> {
  try {
    await fs.mkdir(path.dirname(file), { recursive: true });
    await fs.appendFile(file, `${JSON.stringify(data)}\n`, "utf8");
  } catch {
    /* logging must never break the pipeline */
  }
}
