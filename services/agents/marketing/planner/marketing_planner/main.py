from stensor_agent_kit import Agent
from stensor_contracts.marketing import PlanInput, PlanOutput, ResearchInput, ResearchOutput

from .deps import get_llm, get_researcher
from .planning.generate import generate_plans
from .settings import get_planner_settings

agent = Agent(name="marketing-planner", department="marketing")


@agent.capability(
    "marketing.research",
    input_model=ResearchInput,
    output_model=ResearchOutput,
    description="Decide whether the idea needs fresh web data; search and summarise it.",
    max_concurrency=2,
)
async def research(ctx, data: ResearchInput) -> ResearchOutput:
    settings = get_planner_settings()
    await ctx.progress(0.1, "Đang kiểm tra nhu cầu tìm thông tin")
    out = await get_researcher().collect(data.idea, data.feedback, data.policy)
    if settings.research_mode == "required" and out.meta.status != "done":
        from stensor_agent_kit import AgentTaskError

        raise AgentTaskError(
            "research_required",
            out.meta.reason or "Không tìm được thông tin web theo yêu cầu.",
        )
    return out


@agent.capability(
    "marketing.plan",
    input_model=PlanInput,
    output_model=PlanOutput,
    description="Write three plan variants, each with TikTok / Reels / Shorts captions, that satisfy the format limits.",
    max_concurrency=2,
)
async def plan(ctx, data: PlanInput) -> PlanOutput:
    settings = get_planner_settings()
    mock = settings.mock_agents
    return await generate_plans(
        None if mock else get_llm(),
        idea=data.idea,
        profile=data.format_profile,
        feedback=data.feedback,
        previous=data.previous,
        research=data.research,
        mock=mock,
        progress=ctx.progress,
    )


app = agent.build_app()
