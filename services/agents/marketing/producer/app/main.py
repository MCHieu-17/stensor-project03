from stensor_agent_kit import Agent
from stensor_contracts.marketing import (
    FormatDraftInput,
    FormatDraftOutput,
    ProduceInput,
    ProduceOutput,
    SampleAnalyzeInput,
    SampleAnalyzeOutput,
)

from .deps import get_deps
from .formats.analyze import analyze_sample
from .formats.editor import draft_format
from .pipeline import produce_video

agent = Agent(name="marketing-producer", department="marketing")


@agent.capability(
    "marketing.produce_video",
    input_model=ProduceInput,
    output_model=ProduceOutput,
    description="Approved plan variant → spec → voice → rendered video (also quick-fix via `feedback`).",
    max_concurrency=2,
)
async def produce(ctx, data: ProduceInput) -> ProduceOutput:
    return await produce_video(ctx, data, get_deps())


@agent.capability(
    "marketing.format.analyze_sample",
    input_model=SampleAnalyzeInput,
    output_model=SampleAnalyzeOutput,
    description="Measure a sample video: probe, frames, palette, transcript, visual notes.",
    max_concurrency=1,
)
async def analyze(ctx, data: SampleAnalyzeInput) -> SampleAnalyzeOutput:
    return await analyze_sample(ctx, data, get_deps())


@agent.capability(
    "marketing.format.draft",
    input_model=FormatDraftInput,
    output_model=FormatDraftOutput,
    description="Propose a new versioned FormatProfile from the current rules, samples and a request.",
    max_concurrency=1,
)
async def draft(ctx, data: FormatDraftInput) -> FormatDraftOutput:
    deps = get_deps()
    return await draft_format(deps.llm, data, mock=deps.settings.mock_agents)


app = agent.build_app()
