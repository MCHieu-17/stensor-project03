import fs from "node:fs/promises";
import path from "node:path";
import { ACCEPTED_DIR, projectDir, ensureDirs } from "../core/store";
import type { Post, Project } from "../core/types";
import { PLATFORM_LABEL } from "../core/labels";
import { normalizeHashtags } from "../video/lint";
import { nowIso, slugify } from "../core/util";
import { profileChecksum, resolveProfile } from "../format/store";

/**
 * Copies an approved post into output/accepted/<date>_<slug>-<suffix>/
 * with everything needed to publish and to reproduce the video later.
 */
export async function publishPost(project: Project, post: Post): Promise<string> {
  await ensureDirs();
  if (!post.videoFile) throw new Error("Post chưa có video để duyệt.");

  const now = new Date();
  const date = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(
    now.getDate(),
  ).padStart(2, "0")}`;
  const base = `${date}_${slugify(post.variant.title)}-${post.id.slice(-4)}`;
  let dirName = base;
  for (let i = 2; i < 20; i += 1) {
    try {
      await fs.access(path.join(ACCEPTED_DIR, dirName));
      dirName = `${base}-${i}`;
    } catch {
      break;
    }
  }

  const target = path.join(ACCEPTED_DIR, dirName);
  await fs.mkdir(target, { recursive: true });

  const formatProfile = await resolveProfile(post.formatVersion ?? project.formatVersion);
  const srcDir = projectDir(project.id);
  const copy = async (relative: string | undefined, name: string) => {
    if (!relative) return;
    const from = path.join(srcDir, relative);
    try {
      await fs.copyFile(from, path.join(target, name));
    } catch {
      /* optional asset */
    }
  };

  await copy(post.videoFile, "video.mp4");
  await copy(post.posterFile, "thumbnail.jpg");
  await copy(post.srtFile, "subtitles.srt");

  const hashtags = normalizeHashtags(post.variant.hashtags);
  const captionBlock = `${post.variant.caption}\n\n${hashtags.join(" ")}`;

  await fs.writeFile(
    path.join(target, "description.txt"),
    `${captionBlock}\n`,
    "utf8",
  );

  await fs.writeFile(
    path.join(target, "caption.md"),
    [
      `# ${post.variant.title}`,
      "",
      `**Nền tảng:** ${PLATFORM_LABEL[post.variant.platform]}`,
      `**Hook:** ${post.variant.hook}`,
      `**Góc tiếp cận:** ${post.variant.angle}`,
      `**Thời lượng:** ${Math.round(post.durationSec ?? 0)} giây`,
      "",
      "## Caption",
      "",
      post.variant.caption,
      "",
      hashtags.join(" "),
      "",
      "## Dàn ý",
      "",
      ...post.variant.outline.map(
        (chapter, i) => `${i + 1}. **${chapter.label}** — ${chapter.narration}`,
      ),
      "",
      "---",
      `Được duyệt lúc ${nowIso()} · project: ${project.id} · post: ${post.id}`,
      "",
    ].join("\n"),
    "utf8",
  );

  await fs.writeFile(
    path.join(target, "metadata.json"),
    JSON.stringify(
      {
        publishedAt: nowIso(),
        projectId: project.id,
        postId: post.id,
        idea: project.idea,
        platform: post.variant.platform,
        title: post.variant.title,
        hook: post.variant.hook,
        caption: post.variant.caption,
        hashtags,
        durationSec: post.durationSec,
        variant: post.variant,
        spec: post.spec,
        voice: post.voice
          ? {
              provider: post.voice.provider,
              engine: post.voice.engine,
              voice: post.voice.voice,
              speed: post.voice.speed,
            }
          : {
              provider: "elevenlabs",
              engine: "elevenlabs",
              voice: process.env.ELEVENLABS_VOICE_ID ?? null,
              model: process.env.ELEVENLABS_MODEL ?? "eleven_v3",
              settings: {
                stability: process.env.ELEVENLABS_STABILITY,
                similarity: process.env.ELEVENLABS_SIMILARITY,
                style: process.env.ELEVENLABS_STYLE,
                speed: process.env.ELEVENLABS_SPEED,
              },
            },
        audio: post.audio,
        assets: {
          video: "video.mp4",
          thumbnail: "thumbnail.jpg",
          subtitles: "subtitles.srt",
          description: "description.txt",
        },
        review: post.review,
        format: {
          version: formatProfile.id,
          checksum: profileChecksum(formatProfile),
          profile: formatProfile,
        },
      },
      null,
      2,
    ),
    "utf8",
  );

  return dirName;
}
