"""
main.py
────────
Entry point. Run with:  python main.py
Opens the dashboard at http://127.0.0.1:8050
"""

from __future__ import annotations
import logging
import sys
from pathlib import Path

# ── ensure project root is on path ────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import settings
from dashboard.app import create_app

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger("pharma_quant")


def main() -> None:
    logger.info("=" * 60)
    logger.info("  PharmaQuant — Starting up")
    logger.info("  Dashboard → http://%s:%d", settings.dash_host, settings.dash_port)
    logger.info("=" * 60)

    app = create_app()
    app.run(
        host=settings.dash_host,
        port=settings.dash_port,
        debug=settings.debug,
    )


if __name__ == "__main__":
    main()
