"use client";

import { useState } from "react";
import { CopyButton } from "@/components/app/CopyButton";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PLATFORM_LABEL, PLATFORM_ORDER, PLATFORM_SHORT } from "@/lib/labels";
import type { PlanVariant } from "@contracts/types";
import { cn } from "@/lib/utils";
import { hashtagText } from "./useProject";

type Caption = NonNullable<PlanVariant["captions"]>[number];

export function captionText(item: Caption): string {
  return `${item.caption}\n\n${hashtagText(item.hashtags).join(" ")}`;
}

/** Caption + hashtag cho từng nền tảng. Video chỉ có một bản, mỗi nền tảng chỉ khác phần chữ đi kèm. */
export function CaptionTabs({
  captions,
  onCopy,
  clamp = false,
}: {
  captions: readonly Caption[];
  onCopy: (text: string) => void;
  /** Rút gọn caption dài (thẻ phương án); màn duyệt video hiện đủ. */
  clamp?: boolean;
}) {
  const items = PLATFORM_ORDER.map((p) => captions.find((c) => c.platform === p)).filter((c): c is Caption => Boolean(c));
  const [value, setValue] = useState<string>(items[0]?.platform ?? "tiktok");
  const [expanded, setExpanded] = useState(false);
  if (!items.length) return null;

  return (
    <Tabs value={items.some((c) => c.platform === value) ? value : items[0].platform} onValueChange={setValue}>
      <TabsList aria-label="Caption theo nền tảng">
        {items.map((c) => (
          <TabsTrigger key={c.platform} value={c.platform} title={PLATFORM_LABEL[c.platform]} className="px-2.5">
            {PLATFORM_SHORT[c.platform]}
          </TabsTrigger>
        ))}
      </TabsList>
      {items.map((c) => (
        <TabsContent key={c.platform} value={c.platform} className="grid gap-2 pt-3">
          <p className={cn("whitespace-pre-wrap text-content", clamp && !expanded && "line-clamp-4")}>{c.caption}</p>
          {clamp && c.caption.length > 200 ? (
            <div>
              <Button variant="link" size="sm" aria-expanded={expanded} onClick={() => setExpanded((v) => !v)}>
                {expanded ? "Thu gọn" : "Xem thêm"}
              </Button>
            </div>
          ) : null}
          <p className="flex flex-wrap gap-x-2 break-all text-meta font-medium text-primary">
            {hashtagText(c.hashtags).map((tag) => (
              <span key={tag}>{tag}</span>
            ))}
          </p>
          <div>
            <CopyButton text={captionText(c)} onCopy={onCopy} className="-ml-3">
              Copy caption {PLATFORM_SHORT[c.platform]}
            </CopyButton>
          </div>
        </TabsContent>
      ))}
    </Tabs>
  );
}
