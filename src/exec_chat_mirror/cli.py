"""CLI entry points for the Exec Chat Mirror tool.

Commands (defined in pyproject.toml [project.scripts]):
  mirror     — run the poll loop (or a single pass with --once)
  bootstrap  — provision the Azure AD app registration interactively
"""

import argparse
import asyncio
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# mirror entry point
# ---------------------------------------------------------------------------

def mirror_entry() -> None:
    parser = argparse.ArgumentParser(
        prog="mirror",
        description="Mirror Teams chat messages from an Executive to their EA.",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single poll cycle and exit (useful for cron / Azure Function).",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO).",
    )
    args = parser.parse_args()

    logging.getLogger().setLevel(args.log_level)

    asyncio.run(_run_mirror(once=args.once))


async def _run_mirror(once: bool) -> None:
    import time
    from .config import load_settings
    from .graph_client import build_graph_client
    from .delivery.email_summary import EmailSummaryChannel
    from .mirror_service import MirrorService

    settings = load_settings()
    client = build_graph_client(settings)
    delivery = EmailSummaryChannel(client, sender_upn=settings.executive_upn)
    service = MirrorService(client, settings, delivery)

    if once:
        logger.info("Running single mirror cycle …")
        await service.run_once()
        return

    logger.info(
        "Starting mirror poll loop (interval: %ds). Press Ctrl-C to stop.",
        settings.poll_interval_seconds,
    )
    while True:
        try:
            await service.run_once()
        except Exception:
            logger.exception("Unhandled error in poll cycle — continuing.")
        logger.info("Sleeping %ds …", settings.poll_interval_seconds)
        await asyncio.sleep(settings.poll_interval_seconds)


# ---------------------------------------------------------------------------
# bootstrap entry point
# ---------------------------------------------------------------------------

def bootstrap_entry() -> None:
    """Delegate to the bootstrap script's main() function."""
    # Import here so the heavy azure-mgmt deps are only needed when bootstrapping.
    try:
        from scripts.bootstrap_app_registration import main as _main  # type: ignore
        asyncio.run(_main())
    except ImportError:
        # Running from an installed wheel — point the user to the script directly.
        print(
            "Bootstrap script not found in package path.\n"
            "Run it directly:  python scripts/bootstrap_app_registration.py",
            file=sys.stderr,
        )
        sys.exit(1)