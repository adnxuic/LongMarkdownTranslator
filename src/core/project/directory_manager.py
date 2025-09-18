from pathlib import Path
import logging

from src.utils.common.file_utils import (
    init_translation_workspace,
    get_and_save_original_markdown
)
from src.utils.llm.markdown_utils import split_content_blocks_by_h1

logger = logging.getLogger(__name__)


class DirectoryManager:
    """
    Manages directory structure and file cleanup for translation project.
    """

    def __init__(
        self,
        root_dir: Path,
        translations_dir: Path,
    ):
        """Initialize directory manager with project configuration.

        Args:
            root_dir: Root directory containing original files
            translations_dir: Directory for translated files
        """
        self.root_dir = root_dir
        self.translations_dir = translations_dir

    def init_translation_dir(self, markdown_file: Path, language_code: str):
        """Initialize translation directory with project configuration.

        Args:
            markdown_file: Path to the markdown file
            language_code: Target language code 
            output_dir: Output directory for the translation
        """

        # get the name of the markdown file
        md_name = markdown_file.stem

        return init_translation_workspace(self.translations_dir, md_name, language_code)

    def save_and_split_original_markdown(self, md_path: Path, md_name: str, copy_md_path: str | Path) -> list[tuple[str, str]]:

        """Save original markdown and pre-split it into content blocks by H1.

        Stage 2, Step 2: Pre-chunk markdown between first-level headings. Each
        content block is named by its H1 title; if no H1 exists, the whole
        document becomes one block named by md_name. 

        Note: Intelligent sub-splitting (by tokens/structure) is handled in a
        later step.
    
        Args:
            md_path: Path to the original markdown file
            md_name: Markdown file stem, used for filenames and fallback title
            copy_md_path: Path to the source markdown file

        Returns:
            list[tuple[str, str]]: List of (title, block_content). Each block_content
            includes its H1 heading line(s) when applicable.
        """

        # 1) Save original content into `md_path`
        markdown_content = get_and_save_original_markdown(
            md_path, copy_md_path
        )

        # 2) Split content by H1 into content blocks (list of tuples)
        content_blocks = split_content_blocks_by_h1(markdown_content, md_name)

        return content_blocks
