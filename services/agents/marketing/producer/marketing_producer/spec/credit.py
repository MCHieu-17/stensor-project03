"""The credit line shown bottom-left in every chapter."""

from __future__ import annotations

from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import PlanVariant


def credit_line(variant: PlanVariant, profile: FormatProfile) -> str:
    """Video-wide credit: the publishers the plan used, else the format's own default text."""
    policy = profile.source_policy
    names = list(dict.fromkeys(n.strip() for n in variant.sources if n.strip()))[: policy.general_sources_max]
    return ", ".join(names) if names else policy.default_text
