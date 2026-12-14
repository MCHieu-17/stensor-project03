import { completeJson, isMockAgents } from "../llm/client";
import { nowIso } from "../core/util";
import { DEFAULT_PROFILE } from "./defaults";
import { buildFormatEditorSystem, buildFormatEditorUser } from "./prompt";
import {
  formatProposalSchema,
  formatProfileSchema,
  type FormatDraft,
  type FormatProfile,
  type FormatProposal,
} from "./schema";
import { ensureSampleAnalysis } from "./analyze";
import { listSamples } from "./samples";
import { readDraft, readProfile, writeDraft } from "./store";

function mockProposal(base: FormatProfile): FormatProposal {
  return {
    summary: `Giữ nguyên luật ${base.id} và cập nhật nhẹ theo mẫu (chế độ thử nghiệm).`,
    rationale:
      "Đây là bản nháp giả lập khi MOCK_AGENTS=1. Bật agent thật để phân tích mẫu và đề xuất luật mới.",
    changeNotes: ["Bản nháp giả lập, không thay đổi hành vi."],
    warnings: ["Chế độ MOCK_AGENTS đang bật."],
    profile: {
      label: base.label,
      brand: base.brand,
      palette: base.palette,
      timing: base.timing,
      limits: base.limits,
      structure: base.structure,
      language: base.language,
      visual: base.visual,
      sourcePolicy: base.sourcePolicy,
      voiceStyle: base.voiceStyle,
    },
  };
}

async function loadSamplesForDraft(draft: FormatDraft) {
  const all = await listSamples();
  const selected = all.filter((sample) => draft.sampleHashes.includes(sample.hash));
  const ready = [];
  for (const sample of selected) {
    ready.push(await ensureSampleAnalysis(sample.id));
  }
  return ready;
}

function mergeProfile(input: {
  base: FormatProfile;
  draft: FormatDraft;
  proposal: FormatProposal;
}): FormatProfile {
  const profile: FormatProfile = {
    schemaVersion: 1,
    id: "v0",
    status: "draft",
    createdAt: nowIso(),
    basedOn: input.base.id,
    renderSpecVersion: 1,
    instruction: input.draft.instruction,
    summary: input.proposal.summary,
    sampleHashes: input.draft.sampleHashes,
    ...input.proposal.profile,
    metadata: {
      changeNotes: input.proposal.changeNotes,
      warnings: input.proposal.warnings,
    },
  };
  return formatProfileSchema.parse(profile);
}

/**
 * Runs Agent 03 for one draft. Cross-field validation is repeated with feedback
 * because the JSON schema alone cannot express word/char/duration consistency.
 */
export async function processFormatDraft(draftId: string): Promise<void> {
  const draft = await readDraft(draftId);
  if (draft.status !== "queued") return;
  await writeDraft({ ...draft, status: "running", updatedAt: nowIso(), error: undefined });

  try {
    const base = await readProfile(draft.baseVersion).catch(() => DEFAULT_PROFILE);
    const samples = await loadSamplesForDraft(draft);
    const system = buildFormatEditorSystem();
    let feedback = "";
    let proposal: FormatProposal | null = null;
    let profile: FormatProfile | null = null;
    let lastError: Error | null = null;

    for (let attempt = 0; attempt < 2; attempt += 1) {
      const candidate = isMockAgents()
        ? mockProposal(base)
        : await completeJson({
            label: `agent03-format-${draft.id}`,
            system,
            user: `${buildFormatEditorUser({
              base,
              samples,
              instruction: draft.instruction,
            })}${feedback}`,
            schema: formatProposalSchema,
            temperature: 0.35,
            maxTokens: 14_000,
          });
      try {
        profile = mergeProfile({ base, draft, proposal: candidate });
        proposal = candidate;
        break;
      } catch (error) {
        lastError = error instanceof Error ? error : new Error(String(error));
        feedback = `\n\nLẦN TRƯỚC SAI RÀNG BUỘC:\n${lastError.message}\nHãy sửa lại toàn bộ profile cho nhất quán.`;
        if (isMockAgents()) break;
      }
    }

    if (!profile || !proposal) {
      throw lastError ?? new Error("Agent 03 không trả về profile hợp lệ.");
    }

    await writeDraft({
      ...draft,
      status: "ready",
      updatedAt: nowIso(),
      proposed: profile,
      rationale: proposal.rationale,
      warnings: proposal.warnings,
      changeNotes: proposal.changeNotes,
      error: undefined,
    });
  } catch (error) {
    await writeDraft({
      ...draft,
      status: "failed",
      updatedAt: nowIso(),
      error: error instanceof Error ? error.message.slice(0, 1800) : String(error).slice(0, 1800),
    });
    throw error;
  }
}
