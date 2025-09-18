import sys
import logging
from pathlib import Path

# Ensure project root is on sys.path before importing project packages
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.core.translate import translate_markdown
from src.utils.common.exceptions import (
    ConfigError,
    WorkspaceInitError,
    MarkdownIOError,
    ResultBlockWriteError,
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


try:
    input_file = str(project_root / "test" / "testmarkdwon"/"15_small.md")
    output_dir = str(project_root / "test" / "dir")

    translate_markdown(input_file, output_dir)
except (ConfigError, WorkspaceInitError, MarkdownIOError, ResultBlockWriteError) as e:
    logger.error("Fatal: %s", e)
except Exception:
    logger.exception("Unexpected fatal error")