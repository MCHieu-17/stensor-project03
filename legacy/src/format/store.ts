import fs from "node:fs/promises";
import path from "node:path";
import { DATA_DIR, ROOT, readJson, writeJsonAtomic, withNamedLock } from "../core/store";
import { sha256, nowIso } from "../core/util";
import { DEFAULT_PROFILE, DEFAULT_PROFILE_ID } from "./defaults";
import {
  formatDraftSchema,
  formatIndexSchema,
  formatProfileSchema,
  type FormatDraft,
  type FormatIndex,
  type FormatProfile,
} from "./schema";

export const FORMATS_DIR = path.join(ROOT, "content", "formats");
export const DRAFTS_DIR = path.join(DATA_DIR, "formats", "drafts");

export async function ensureFormatDirs(): Promise<void> {
  await Promise.all([
    fs.mkdir(FORMATS_DIR, { recursive: true }),
    fs.mkdir(DRAFTS_DIR, { recursive: true }),
  ]);
}

export function profilePath(id: string): string {
  if (!/^v\d+$/.test(id)) throw new Error("Mã phiên bản format không hợp lệ.");
  return path.join(FORMATS_DIR, `${id}.json`);
}

export function profileMarkdownPath(id: string): string {
  return path.join(FORMATS_DIR, `${id}.md`);
}

export function draftPath(id: string): string {
  if (!/^draft-[A-Za-z0-9_-]+$/.test(id)) throw new Error("Mã bản nháp không hợp lệ.");
  return path.join(DRAFTS_DIR, `${id}.json`);
}

export function profileChecksum(profile: FormatProfile): string {
  return sha256(JSON.stringify(profile));
}

export async function readIndex(): Promise<FormatIndex> {
  await ensureFormatDirs();
  try {
    const raw = await readJson<unknown>(path.join(FORMATS_DIR, "index.json"));
    return formatIndexSchema.parse(raw);
  } catch {
    return {
      schemaVersion: 1,
      active: DEFAULT_PROFILE_ID,
      versions: [
        {
          id: DEFAULT_PROFILE_ID,
          status: "active",
          createdAt: DEFAULT_PROFILE.createdAt,
          publishedAt: DEFAULT_PROFILE.publishedAt,
          checksum: profileChecksum(DEFAULT_PROFILE),
          sampleHashes: DEFAULT_PROFILE.sampleHashes,
          summary: DEFAULT_PROFILE.summary,
        },
      ],
    };
  }
}

export async function readProfile(id: string): Promise<FormatProfile> {
  const raw = await readJson<unknown>(profilePath(id));
  return formatProfileSchema.parse(raw);
}

export async function activeProfile(): Promise<FormatProfile> {
  const index = await readIndex();
  try {
    return await readProfile(index.active);
  } catch (error) {
    console.warn(`[format] không đọc được ${index.active}, dùng v1:`, error);
    return DEFAULT_PROFILE;
  }
}

export async function resolveProfile(version?: string | null): Promise<FormatProfile> {
  if (!version) return activeProfile();
  try {
    return await readProfile(version);
  } catch (error) {
    console.warn(`[format] không đọc được ${version}, dùng v1:`, error);
    return DEFAULT_PROFILE;
  }
}

export async function listVersions(): Promise<FormatProfile[]> {
  const index = await readIndex();
  const profiles: FormatProfile[] = [];
  for (const entry of index.versions) {
    try {
      profiles.push(await readProfile(entry.id));
    } catch {
      /* skip a broken archived version */
    }
  }
  return profiles.sort((a, b) => versionNumber(b.id) - versionNumber(a.id));
}

function versionNumber(id: string): number {
  return Number(id.replace(/^v/, "")) || 0;
}

export function nextVersionId(index: FormatIndex): string {
  const max = index.versions.reduce((best, entry) => Math.max(best, versionNumber(entry.id)), 0);
  return `v${max + 1}`;
}

export async function publishProfile(
  proposed: FormatProfile,
  draftId?: string,
): Promise<{ id: string; checksum: string; profile: FormatProfile }> {
  return withNamedLock("formats", async () => {
    await ensureFormatDirs();
    const index = await readIndex();
    const id = nextVersionId(index);
    const at = nowIso();
    const profile: FormatProfile = {
      ...proposed,
      id,
      status: "active",
      publishedAt: at,
      metadata: {
        ...proposed.metadata,
        changeNotes: draftId
          ? [...proposed.metadata.changeNotes, `Xuất bản từ bản nháp ${draftId}.`]
          : proposed.metadata.changeNotes,
      },
    };
    const parsed = formatProfileSchema.parse(profile);
    const target = profilePath(id);
    try {
      await fs.access(target);
      throw new Error(`${id} đã tồn tại; không ghi đè phiên bản cũ.`);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
    }
    await writeJsonAtomic(target, parsed);
    await fs.writeFile(profileMarkdownPath(id), renderProfileMarkdown(parsed), "utf8");

    const versions: FormatIndex["versions"] = index.versions.map((entry) => ({
      ...entry,
      status: "archived" as const,
    }));
    const checksum = profileChecksum(parsed);
    versions.push({
      id,
      status: "active",
      createdAt: parsed.createdAt,
      publishedAt: at,
      checksum,
      sampleHashes: parsed.sampleHashes,
      summary: parsed.summary,
    });
    const nextIndex: FormatIndex = {
      schemaVersion: 1,
      active: id,
      versions,
    };
    await writeJsonAtomic(path.join(FORMATS_DIR, "index.json"), formatIndexSchema.parse(nextIndex));
    return { id, checksum, profile: parsed };
  });
}

export async function readDraft(id: string): Promise<FormatDraft> {
  return formatDraftSchema.parse(await readJson<unknown>(draftPath(id)));
}

export async function writeDraft(draft: FormatDraft): Promise<void> {
  await ensureFormatDirs();
  const parsed = formatDraftSchema.parse(draft);
  await writeJsonAtomic(draftPath(parsed.id), parsed);
}

export async function createDraft(input: {
  id: string;
  instruction: string;
  baseVersion: string;
  sampleHashes: string[];
}): Promise<FormatDraft> {
  return withNamedLock("format-drafts", async () => {
    const at = nowIso();
    const draft: FormatDraft = {
      schemaVersion: 1,
      id: input.id,
      status: "queued",
      instruction: input.instruction,
      baseVersion: input.baseVersion,
      sampleHashes: input.sampleHashes,
      createdAt: at,
      updatedAt: at,
      warnings: [],
      changeNotes: [],
    };
    await writeDraft(draft);
    return draft;
  });
}

export async function listDrafts(): Promise<FormatDraft[]> {
  await ensureFormatDirs();
  const entries = await fs.readdir(DRAFTS_DIR, { withFileTypes: true });
  const drafts: FormatDraft[] = [];
  for (const entry of entries) {
    if (!entry.isFile() || !entry.name.endsWith(".json")) continue;
    try {
      drafts.push(await readDraft(entry.name.replace(/\.json$/, "")));
    } catch {
      /* skip broken draft */
    }
  }
  return drafts.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
}

export async function deleteDraft(id: string): Promise<void> {
  await fs.rm(draftPath(id), { force: true });
}

export async function recoverStaleDrafts(): Promise<void> {
  const drafts = await listDrafts();
  for (const draft of drafts) {
    if (draft.status !== "running") continue;
    await writeDraft({
      ...draft,
      status: "queued",
      updatedAt: nowIso(),
      error: undefined,
    });
  }
}

export function renderProfileMarkdown(profile: FormatProfile): string {
  const l = profile.limits;
  return [
    `# Format ${profile.id} — ${profile.label}`,
    "",
    profile.summary,
    "",
    "## Giới hạn nội dung",
    "",
    `- Số chương: **${l.chapters}**`,
    `- Mỗi chương: **${l.narrationWordsMin}–${l.narrationWordsMax} từ**, tối đa **${l.captionCharsMax} ký tự**`,
    `- Tổng từ: **${l.narrationWordsTotalMin}–${l.narrationWordsTotalMax}**`,
    `- Thời lượng: **${l.durationSecMin}–${l.durationSecMax} giây**`,
    `- Caption đăng bài: tối đa **${l.postCaptionWordsMax} từ / ${l.postCaptionCharsMax} ký tự**`,
    "",
    "## Cấu trúc kể chuyện",
    "",
    ...profile.structure.map(
      (beat, index) => `${index + 1}. **${beat.label}** — ${beat.goal}`,
    ),
    "",
    "## Ngôn ngữ",
    "",
    profile.language.tone,
    "",
    ...profile.language.rules.map((rule) => `- ${rule}`),
    "",
    "## Hình ảnh",
    "",
    profile.visual.brief,
    "",
    `- Layout cho phép: ${profile.visual.layoutPolicy.allowed.join(", ")}`,
    `- Mở bài: ${profile.visual.layoutPolicy.first.join(", ")}`,
    `- Kết bài: ${profile.visual.layoutPolicy.last.join(", ")}`,
    "",
    "## Giọng đọc",
    "",
    `- Tốc độ mục tiêu: ${profile.voiceStyle.pace}`,
    `- Cách đọc: ${profile.voiceStyle.delivery}`,
    "",
    "## Nguồn",
    "",
    `- Tối đa ${profile.sourcePolicy.maxCreditedChapters} chương có credit nguồn mỗi video.`,
    "",
    `- Tạo lúc: ${profile.createdAt}`,
    profile.publishedAt ? `- Xuất bản: ${profile.publishedAt}` : "",
    profile.basedOn ? `- Dựa trên: ${profile.basedOn}` : "",
    "",
    "## Ghi chú thay đổi",
    "",
    ...profile.metadata.changeNotes.map((note) => `- ${note}`),
    "",
  ].join("\n");
}
