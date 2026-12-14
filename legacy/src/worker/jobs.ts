import { listProjects } from "../core/store";
import { processFormatDraft } from "../format/agent";
import { analyzeSample } from "../format/analyze";
import { listSamples } from "../format/samples";
import { listDrafts } from "../format/store";
import {
  listJobs,
  processPlanning,
  processPost,
  type QueuedJob,
} from "../pipeline/producer";

export type WorkerJob =
  | QueuedJob
  | { kind: "sample"; id: string; createdAt: string; sampleId: string }
  | { kind: "format"; id: string; createdAt: string; draftId: string };

export async function listWorkerJobs(): Promise<WorkerJob[]> {
  const [projects, samples, drafts] = await Promise.all([
    listProjects(),
    listSamples(),
    listDrafts(),
  ]);
  const jobs: WorkerJob[] = [
    ...samples
      .filter((sample) => sample.status === "queued")
      .map((sample) => ({
        kind: "sample" as const,
        id: `sample:${sample.id}`,
        createdAt: sample.uploadedAt,
        sampleId: sample.id,
      })),
    ...drafts
      .filter((draft) => draft.status === "queued")
      .map((draft) => ({
        kind: "format" as const,
        id: `format:${draft.id}`,
        createdAt: draft.createdAt,
        draftId: draft.id,
      })),
    ...listJobs(projects),
  ];
  return jobs.sort((a, b) => a.createdAt.localeCompare(b.createdAt));
}

export async function runWorkerJob(
  job: WorkerJob,
  mediaBase: string,
  renderConcurrency: number,
): Promise<void> {
  console.log(`[worker] job ${job.kind} · ${job.id}`);
  switch (job.kind) {
    case "sample":
      await analyzeSample(job.sampleId);
      return;
    case "format":
      await processFormatDraft(job.draftId);
      return;
    case "plan":
      await processPlanning(job.projectId, job.attemptId);
      return;
    case "post":
      await processPost(job.projectId, job.postId, mediaBase, { renderConcurrency });
      return;
  }
}
