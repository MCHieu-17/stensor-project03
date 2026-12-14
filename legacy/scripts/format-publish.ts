import { deleteDraft, publishProfile, readDraft } from "../src/format/store";

async function main() {
  const id = process.argv[2];
  if (!id) {
    console.error("Cách dùng: npm run format:publish -- <draftId>");
    process.exit(1);
  }
  const draft = await readDraft(id);
  if (draft.status !== "ready" || !draft.proposed) {
    throw new Error("Bản nháp chưa sẵn sàng để áp dụng.");
  }
  const published = await publishProfile(draft.proposed, draft.id);
  await deleteDraft(draft.id);
  console.log(`Đã áp dụng ${published.id} · checksum ${published.checksum}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
