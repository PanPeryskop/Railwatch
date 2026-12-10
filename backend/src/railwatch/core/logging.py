import logging

from railwatch.core.config import get_settings


def setup_logging() -> None:
    settings = get_settings()
    log_dir = settings.data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_dir / "railwatch.log", encoding="utf-8")],
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
