#!/usr/bin/env python
"""Export pydantic contracts as JSON Schema, then (via npm) as TypeScript types.

    make contracts

Outputs (committed, so Docker builds of web/renderer don't need Python):
    packages/contracts/generated/schemas.json
    packages/contracts/generated/types.ts
    packages/contracts/generated/motion.json   (timing + effect names the renderer must implement)
"""

import json
import subprocess
from pathlib import Path

from pydantic import BaseModel
from stensor_contracts import AgentManifest, TaskEnvelope, TaskEvent, TaskState
from stensor_contracts.marketing import (
    FormatDraftInput,
    FormatDraftOutput,
    PlanInput,
    PlanOutput,
    ProduceInput,
    ProduceOutput,
    ResearchInput,
    ResearchOutput,
    SampleAnalyzeInput,
    SampleAnalyzeOutput,
    VoiceSnapshot,
)  # fmt: skip
from stensor_contracts.marketing.format import FormatDraft, FormatProfile, SampleRecord
from stensor_contracts.marketing.research import ResearchBundle, ResearchMeta
from stensor_contracts.marketing.video import Agent02Output, ExplainerProps, PlanBundle, VideoSpec
from stensor_contracts.tools import (
    InspectMediaInput,
    InspectMediaOutput,
    RenderStillInput,
    RenderStillOutput,
    RenderVideoInput,
    RenderVideoOutput,
    TranscribeInput,
    TranscribeOutput,
    TtsSynthesizeInput,
    TtsSynthesizeOutput,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "packages" / "contracts" / "generated"

MODELS: list[type[BaseModel]] = [
    TaskEnvelope, TaskEvent, TaskState, AgentManifest,
    PlanBundle, VideoSpec, Agent02Output, ExplainerProps,
    ResearchBundle, ResearchMeta, FormatProfile, FormatDraft, SampleRecord,
    VoiceSnapshot, ResearchInput, ResearchOutput, PlanInput, PlanOutput, ProduceInput,
    ProduceOutput, SampleAnalyzeInput, SampleAnalyzeOutput, FormatDraftInput, FormatDraftOutput,
    RenderVideoInput, RenderVideoOutput, RenderStillInput, RenderStillOutput,
    InspectMediaInput, InspectMediaOutput,
    TtsSynthesizeInput, TtsSynthesizeOutput, TranscribeInput, TranscribeOutput,
]  # fmt: skip


def _strip_titles(node: object, *, is_property_map: bool = False) -> None:
    """Pydantic titles every property ("Title6" noise in TS); keep only the named definitions."""
    if isinstance(node, dict):
        if not is_property_map:
            node.pop("title", None)
        for key, value in node.items():
            _strip_titles(value, is_property_map=(key == "properties" and not is_property_map))
    elif isinstance(node, list):
        for value in node:
            _strip_titles(value)


def build_schema() -> dict:
    defs: dict[str, dict] = {}
    for model in MODELS:
        schema = model.model_json_schema(by_alias=True, ref_template="#/$defs/{model}")
        defs.update(schema.pop("$defs", {}))
        defs[model.__name__] = schema
    for name, definition in defs.items():
        _strip_titles(definition)
        definition["title"] = name
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "Contracts",
        "type": "object",
        "additionalProperties": False,
        "properties": {name: {"$ref": f"#/$defs/{name}"} for name in (m.__name__ for m in MODELS)},
        "$defs": dict(sorted(defs.items())),
    }


def build_motion() -> dict:
    """What the renderer needs from the motion vocabulary: timing and the names it must implement."""
    from stensor_contracts.marketing.motion import FAMILIES, FPS, TIMING

    return {"fps": FPS, **TIMING, "effects": {family: list(names) for family, (_, names) in FAMILIES.items()}}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    schema_file = OUT / "schemas.json"
    schema_file.write_text(json.dumps(build_schema(), indent=2, ensure_ascii=False) + "\n", "utf-8")
    (OUT / "motion.json").write_text(json.dumps(build_motion(), indent=2, ensure_ascii=False) + "\n", "utf-8")
    subprocess.run(
        [
            "npx", "--no-install", "json2ts", "-i", str(schema_file), "-o", str(OUT / "types.ts"),
            "--additionalProperties", "false", "--no-style.semi=false",
        ],
        cwd=ROOT,
        check=True,
    )  # fmt: skip
    print(f"wrote {schema_file.relative_to(ROOT)} and types.ts")


if __name__ == "__main__":
    main()
