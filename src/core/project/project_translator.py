import logging
from pathlib import Path

from config.llm_config.aiconfig import AIConfig

from src.core.project.directory_manager import DirectoryManager
from src.core.project.translation_manager import TranslationManager

from src.utils.llm.markdown_utils import (
    split_content_block_to_paragraphs,
    recombine_paragraphs_into_translation_chunks,
)

from src.utils.common.file_utils import (
    write_result_block_json,
    save_translated_markdown, 
)
from src.core.project.interrupts import is_interrupted

logger = logging.getLogger(__name__)


class ProjectTranslator:
    """Manages translation of project content across multiple languages.

    Coordinates translation of markdown documents and images, directory management,
    and tracking of translation status across the project.
    """

    def __init__(self, root_dir: Path = Path("."), output_dir: Path = Path(".")):
        """Initialize project translation.

        Sets up translators and managers needed for project translation operations.

        Args:
            root_dir: Root directory of the project or markdown file to translate
            output_dir: Output directory of the project to translate
        """
        self.root_dir = root_dir.resolve()
        self.output_dir = output_dir.resolve()

        self.directory_manager = DirectoryManager(self.root_dir, self.output_dir)
        self.translation_manager = TranslationManager(self.root_dir)

    def translate_project(
        self,
    ):
        """Start the project translation process synchronously.

        Serves as a public entry point that delegates to the async translation manager.
        Translation types are determined by the translation_types list set during initialization.

        Args:
            update: Whether to update existing translations
            fast_mode: Whether to use faster translation method
        """
        
        # check if root_dir is a markdown file or a directory
        if self.root_dir.is_file():
            # check if root_dir is a markdown file
            if self.root_dir.suffix.lower() in ['.md', '.markdown']:
                logger.info(f"Translating {self.root_dir}")
                self.translate_markdown(self.root_dir, AIConfig.get_source_target_language()[1])
            else:
                logger.warning(f"{self.root_dir} does not support this file type")
        elif self.root_dir.is_dir():
            # if root_dir is a directory, translate all markdown files in the directory
            found_md: bool = False
            for markdown_file in self.root_dir.glob('*.md'):
                found_md = True
                logger.info(f"Translating {markdown_file}")
                self.translate_markdown(markdown_file, AIConfig.get_source_target_language()[1])
            if not found_md:
                logger.warning("No markdown files found in directory: %s", self.root_dir)
        else:
            logger.error("Path not found or not accessible: %s", self.root_dir)

    def translate_markdown(self, markdown_file: Path, language_code: str):
        # step1: init translation workspace
        translation_dict = self.directory_manager.init_translation_dir(markdown_file, 
                language_code)
        
        # step2A: Splitting markdown files into content block dictionaries
        content_blocks = self.directory_manager.save_and_split_original_markdown(
            translation_dict["original_md"], markdown_file.stem, markdown_file
            )

        translated_markdown_text = ''
        
        # step2B: split content block into translation chunks
        for content_block in content_blocks:
            # Check interrupt before processing each content block
            if is_interrupted():
                logger.info("Translation interrupted by user before content block processing")
                break
            # split content block into paragraphs
            paragraphs = split_content_block_to_paragraphs(content_block[1])
            
            # recombining paragraphs into translation chunks
            translation_chunks = recombine_paragraphs_into_translation_chunks(paragraphs)

            # step3: translate translation chunks
            translated_chunks = self.translation_manager.translate_chunks(
            content_block[0], 
            translation_chunks, 
            translation_dict["images_dir"]
            )

            # step4: recombine translated chunks into translated markdown
            # If a chunk contains an error indicator, fallback to original content
            error_keywords = [
                "error",
                "exception",
                "failed",
                "timeout"
            ]

            for idx, (chunk_tuple) in enumerate(translation_chunks):
                # Ensure safe indexing in case of rare length mismatches
                translated_text = translated_chunks[idx] if idx < len(translated_chunks) else ""
                original_text = chunk_tuple[1]

                # Fallback to original when:
                # - translated_text contains error keywords, or
                # - translated_text is empty/whitespace (e.g., interrupted tasks)
                if (translated_text and any(k in translated_text.lower() for k in error_keywords)) or (not translated_text or translated_text.strip() == ""):
                    translated_markdown_text += original_text + "\n"
                else:
                    translated_markdown_text += translated_text + "\n"

            translated_markdown_text += "\n\n"

            # step5: save result block json for each content block
            write_result_block_json(translation_dict["blocks_dir"], content_block[0], translation_chunks, translated_chunks)

        # step6: save translated markdown (partial allowed on interrupt)
        save_translated_markdown(translation_dict["translation_md"], translated_markdown_text)

        if is_interrupted():
            logger.info(f"Translation of {markdown_file} interrupted by user; partial results saved")
        else:
            logger.info(f"Translation of {markdown_file} completed")