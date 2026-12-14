import { SiteHeader } from "@/components/SiteHeader";
import { FormatsView } from "@/components/formats/FormatsView";
import { listSamples } from "@/format/samples";
import { activeProfile, listDrafts, readIndex } from "@/format/store";

export const dynamic = "force-dynamic";

export default async function FormatsPage() {
  const [active, index, samples, drafts] = await Promise.all([
    activeProfile(),
    readIndex(),
    listSamples(),
    listDrafts(),
  ]);

  return (
    <div className="shell">
      <SiteHeader />
      <FormatsView
        initialActive={active}
        initialVersions={index.versions}
        initialSamples={samples}
        initialDrafts={drafts}
      />
    </div>
  );
}
