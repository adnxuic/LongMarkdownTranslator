from pathlib import Path
import logging
import re
import asyncio
import time
from collections import deque

from src.utils.llm.markdown_utils import split_super_long_paragraph

from src.utils.common.file_utils import (
    copy_or_download_image
)

from src.core.llm.markdown_translator import MarkdownTranslator
from src.core.project.interrupts import is_interrupted

logger = logging.getLogger(__name__)


class TranslationManager:
    """Manages translation of markdown.

    Coordinates file discovery, translation tasks, and maintains translation metadata
    to efficiently track and update translations.
    """

    def __init__(
        self,
        root_dir: Path
    ):
        """Initialize translation manager with required components and settings.

        Sets up paths, translators, and configurations needed for managing translations.

        Args:
            root_dir: Root directory containing original files
            translations_dir: Directory for translated files
            image_dir: Directory for translated images
            language_codes: List of target language codes
            excluded_dirs: List of directories to exclude
            supported_image_extensions: List of supported image extensions
            supported_notebook_extensions: List of supported notebook extensions
            markdown_translator: Translator instance for markdown files
            image_translator: Translator instance for image files
            notebook_translator: Translator instance for notebook files
            translation_types: List of file types to translate (e.g., ["markdown", "images", "notebook"])
        """
        self.root_dir = root_dir
        self.markdown_translator = MarkdownTranslator.create(root_dir)
        # Keep in sync with default in recombine_paragraphs_into_translation_chunks
        self.CHUNK_MAX_TOKENS: int = 1536
        
    def translate_chunks(self, translation_chunks_name: str, 
    translation_chunks: list[tuple[int, str]],
    images_dir: Path
    ) -> list[str]:
        """

        Args:
            translation_chunks_name: Name of the translation chunks
            translation_chunks: List of (token_count, paragraph_text) tuples
            images_dir: Directory for translated images

        Returns:
            List of translated texts
        """
        translated_chunks: list = []
        translation_chunks_name = translation_chunks_name.replace(" ", "_")

        # Try to locate the copied original markdown file within the translation workspace
        # so that relative image paths can be resolved correctly.
        md_file_path: Path | None = None
        try:
            translation_dir = Path(images_dir).parent
            candidates = list(translation_dir.glob("*_original.md"))
            if candidates:
                md_file_path = candidates[0]
        except Exception as e:
            logger.warning("Failed to locate original markdown in translation dir: %s", e)

        async def _run_async() -> list[str]:
            images_num: int = 0
            image_lock = asyncio.Lock()

            # Rate limiter: sliding window, at most 60 translation calls per 60 seconds
            max_requests_per_minute = 60
            window_seconds = 60.0
            request_times = deque()  
            rate_lock = asyncio.Lock()

            # Concurrency guard for translation calls (network-bound)
            translate_semaphore = asyncio.Semaphore(10)

            async def acquire_rate_token():
                # Ensure we don't exceed 60 starts in any rolling 60s window
                while True:
                    async with rate_lock:
                        now = time.monotonic()
                        while request_times and (now - request_times[0]) >= window_seconds:
                            request_times.popleft()
                        if len(request_times) < max_requests_per_minute:
                            request_times.append(now)
                            return
                        # Need to wait until the earliest entry falls out of the window
                        wait_for = window_seconds - (now - request_times[0])
                    await asyncio.sleep(max(0.01, wait_for))

            async def process_one(idx: int, token_count: int, text: str) -> str:
                # Early interrupt check per task
                if is_interrupted():
                    return ""
                # Case: special blocks (token_count == -1)
                if token_count == -1:
                    # Only handle pure image paragraphs; otherwise return text as-is
                    stripped = text.strip()
                    m = re.fullmatch(r"!\[[^\]]*\]\([^)]+\)", stripped)
                    if not m:
                        return f"\n{text}\n"

                    alt_text = re.match(r"!\[([^\]]*)\]", stripped).group(1) if re.match(r"!\[([^\]]*)\]", stripped) else ""
                    img_link_match = re.match(r"!\[[^\]]*\]\(([^)]+)\)", stripped)
                    img_link = img_link_match.group(1).strip() if img_link_match else ""

                    # Compute figure index in a thread-safe manner
                    nonlocal images_num
                    async with image_lock:
                        images_num += 1
                        images_num_local = images_num

                    saved_path: Path | None = None
                    try:
                        saved_path = copy_or_download_image(
                            image_link=img_link,
                            md_file_path=md_file_path if md_file_path else Path("."),
                            root_dir=self.root_dir,
                            destination_dir=images_dir,
                            title=translation_chunks_name,
                            fig_index=images_num_local,
                        )
                    except Exception as e:
                        logger.error("Failed to handle image '%s': %s", img_link, e)

                    if saved_path is not None:
                        try:
                            rel = saved_path.relative_to(Path(images_dir).parent).as_posix()
                        except Exception:
                            rel = (Path("images") / saved_path.name).as_posix()
                        new_text = f"![{alt_text}]({rel})"
                    else:
                        new_text = stripped

                    return f"\n{new_text}\n"

                # Case: normal text → translate
                # Subcase: extremely long paragraph (token_count > max_tokens) → split into sentence chunks

                logger.info(f"Processing paragraph with token count: {token_count}")

                if token_count > self.CHUNK_MAX_TOKENS:
                    try:
                        sentence_chunks = split_super_long_paragraph(text, self.CHUNK_MAX_TOKENS)
                    except Exception as e:
                        logger.error("Failed to split super long paragraph: %s", e)
                        sentence_chunks = [text]

                    translated_parts: list[str] = []
                    for sent in sentence_chunks:
                        if is_interrupted():
                            break
                        async with translate_semaphore:
                            await acquire_rate_token()
                            try:
                                translated = await asyncio.wait_for(
                                    self.markdown_translator.translate_text(sent),
                                    timeout=self.markdown_translator.TRANSLATION_TIMEOUT_SECONDS,
                                )
                            except Exception as e:
                                logger.error("Translation error for subdivided sentence: %s", e)
                                translated = str(e)
                        translated_parts.append(translated)
                    # Combine back into a single translated paragraph
                    return "".join(translated_parts)
                else:
                    if is_interrupted():
                        return ""
                    async with translate_semaphore:
                        await acquire_rate_token()
                        try:
                            translated = await asyncio.wait_for(
                                self.markdown_translator.translate_text(text),
                                timeout=self.markdown_translator.TRANSLATION_TIMEOUT_SECONDS,
                            )
                            return translated
                        except Exception as e:
                            logger.error("Translation error: %s", e)
                            return str(e)

            tasks: list[asyncio.Task] = []
            for idx, (tok, paragraph) in enumerate(translation_chunks):
                tasks.append(asyncio.create_task(process_one(idx, tok, paragraph)))

            # If interrupted before dispatch, return empty list of same length
            if is_interrupted():
                # Cancel not-yet-finished tasks gracefully
                for t in tasks:
                    if not t.done():
                        t.cancel()
                try:
                    results = await asyncio.gather(*tasks, return_exceptions=True)
                except Exception:
                    results = []
            else:
                results = await asyncio.gather(*tasks)
            return list(results)

        # Run async pipeline from sync method
        translated_chunks = asyncio.run(_run_async())

        return translated_chunks
