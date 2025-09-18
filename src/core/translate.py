import logging
from pathlib import Path
from typing import Optional
import time

from src.core.project.project_translator import ProjectTranslator
from src.core.project.interrupts import clear_interrupt
from src.utils.common.exceptions import (
    ConfigError,
    WorkspaceInitError,
    MarkdownIOError,
    ResultBlockWriteError,
)

logger = logging.getLogger(__name__)


def translate_markdown(input_file_path: str, output_file_path: Optional[str] = None) -> None:
    """Translate a markdown file or all markdown files in a directory.

    Raises exceptions to the caller for centralized handling at the entry layer.
    """
    try:
        start_time = time.time()
        # Ensure clean interrupt state for each run
        clear_interrupt()
        # Determine default output directory: project root / "history"
        if output_file_path is None or str(output_file_path).strip() == "":
            # src/core/translate.py -> parents[2] == project root
            project_root = Path(__file__).resolve().parents[2]
            output_dir = project_root / "history"
        else:
            output_dir = Path(output_file_path)

        project_translator = ProjectTranslator(
            root_dir=Path(input_file_path), output_dir=output_dir
        )

        project_translator.translate_project()
        end_time = time.time()
        logger.info("Translation completed in %s seconds", end_time - start_time)
    except (ConfigError, WorkspaceInitError, MarkdownIOError, ResultBlockWriteError) as e:
        logger.error("Fatal error during translation: %s", e)
        raise
    except Exception as e:
        # Keep unexpected exceptions visible to the caller as well
        logger.exception("Unexpected error during translation")
        raise


