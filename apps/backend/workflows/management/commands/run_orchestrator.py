import logging
import signal
import time

from django.conf import settings
from django.core.management.base import BaseCommand
from org import registry

from workflows.agent_client import AgentClient
from workflows.orchestrator import Orchestrator

log = logging.getLogger("orchestrator")


class Command(BaseCommand):
    help = "Dispatch queued tasks to agent services (run as its own process)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run a single tick and exit.")

    def handle(self, *args, **options):
        stop = False

        def request_stop(*_):
            nonlocal stop
            stop = True

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)

        orchestrator = Orchestrator(AgentClient())
        last_sync = 0.0
        self.stdout.write("orchestrator started")
        while not stop:
            if time.monotonic() - last_sync > 60:  # keep the registry fresh (agents may restart)
                for slug, error in registry.sync_all().items():
                    if error:
                        log.warning("sync %s failed: %s", slug, error)
                last_sync = time.monotonic()
            stats = orchestrator.tick()
            if any(stats.values()):
                log.info("tick %s", stats)
            if options["once"]:
                break
            time.sleep(settings.ORCHESTRATOR_TICK_SECONDS)
        orchestrator.client.close()
