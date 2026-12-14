"""Agent registry: bootstrap services from settings and mirror their manifests."""

import logging
import secrets

import httpx
from django.conf import settings
from django.utils import timezone
from stensor_contracts import PROTOCOL_VERSION

from .models import AgentService, Capability, Department
from .permissions import ensure_groups

log = logging.getLogger(__name__)


def agent_token(slug: str) -> str:
    """Bearer token of an agent service (from settings; secrets never live in the database)."""
    return settings.AGENT_SERVICES.get(slug, {}).get("token", "")


def agent_for_token(token: str) -> str | None:
    """Slug of the agent that owns ``token``, compared in constant time; ``None`` if unknown."""
    found = None
    for slug, config in settings.AGENT_SERVICES.items():
        expected = config.get("token", "")
        if expected and secrets.compare_digest(token.encode(), expected.encode()):
            found = slug
    return found


def ensure_configured_agents() -> list[AgentService]:
    """Create/refresh the services declared in ``settings.AGENT_SERVICES``."""
    agents = []
    for slug, config in settings.AGENT_SERVICES.items():
        department = config["department"]
        dept, created = Department.objects.get_or_create(
            slug=department, defaults={"name": department.title()}
        )
        if created:
            ensure_groups(department)
        agent, _ = AgentService.objects.update_or_create(
            slug=slug, defaults={"department": dept, "base_url": config["url"].rstrip("/")}
        )
        agents.append(agent)
    return agents


def sync_agent(agent: AgentService, client: httpx.Client | None = None) -> str | None:
    """Fetch ``/manifest`` and mirror capabilities. Returns an error message or ``None``."""
    own = client is None
    client = client or httpx.Client(timeout=10)
    try:
        manifest = client.get(f"{agent.base_url}/manifest").raise_for_status().json()
    except (httpx.HTTPError, ValueError) as exc:
        agent.last_error = str(exc)[:500]
        agent.save(update_fields=["last_error"])
        return agent.last_error
    finally:
        if own:
            client.close()

    protocol = str(manifest.get("protocol_version", "1"))
    if protocol != PROTOCOL_VERSION:
        # Speaking another contract version: take its capabilities offline so nothing is
        # dispatched to it (queued tasks wait) until one side is upgraded.
        agent.capabilities.all().delete()
        agent.last_error = (
            f"Agent Contract v{protocol}, backend v{PROTOCOL_VERSION}: không giao task cho agent này."
        )
        agent.save(update_fields=["last_error"])
        log.warning("%s: %s", agent.slug, agent.last_error)
        return agent.last_error

    names = []
    for cap in manifest.get("capabilities", []):
        names.append(cap["name"])
        Capability.objects.update_or_create(
            name=cap["name"],
            defaults={
                "agent": agent,
                "description": cap.get("description", ""),
                "manifest_concurrency": cap.get("max_concurrency", 1),
                "input_schema": cap.get("input_schema", {}),
                "output_schema": cap.get("output_schema", {}),
            },
        )
    agent.capabilities.exclude(name__in=names).delete()
    agent.version = manifest.get("version", "")
    agent.last_synced_at = timezone.now()
    agent.last_error = ""
    agent.save(update_fields=["version", "last_synced_at", "last_error"])
    return None


def sync_all() -> dict[str, str | None]:
    ensure_configured_agents()
    with httpx.Client(timeout=10) as client:
        return {a.slug: sync_agent(a, client) for a in AgentService.objects.filter(enabled=True)}
