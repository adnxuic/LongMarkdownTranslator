"""
This module contains utility functions for handling file operations.
Functions include reading from files, writing to files, and handling empty document scenarios.
"""

from pathlib import Path
import shutil
import os
import logging
import re
import json
import mimetypes
from urllib.parse import urlparse
from typing import Optional, List, Dict, Any
import requests
import uuid

logger = logging.getLogger(__name__)
from src.utils.common.exceptions import (
    WorkspaceInitError,
    MarkdownIOError,
    ResultBlockWriteError,
)
from src.core.project.interrupts import is_interrupted



def get_actual_image_path(
    image_relative_path: str | Path,
    markdown_file_path: str | Path,
    root_dir: Path = None,
) -> Path:
    """
    Given an image's relative path from the markdown file, return the actual file path
    by resolving the relative path against the markdown file's location or the project root.

    Args:
        image_relative_path (str | Path): The relative path of the image as found in the markdown file.
        markdown_file_path (str | Path): The path to the markdown file.
        root_dir (Path, optional): The root directory of the project, for resolving root-relative paths.

    Returns:
        Path: The resolved absolute path to the image file.
    """
    if isinstance(image_relative_path, str) and image_relative_path.startswith("/"):
        if root_dir is None:
            # If root_dir is not provided but we have a root-relative path,
            # try to derive root_dir from markdown_file_path
            # This is a fallback and may not be accurate
            logger.warning(
                "Root directory not provided for root-relative path: %s",
                image_relative_path,
            )
            markdown_file_path = Path(markdown_file_path).resolve()
            # Attempt to find the project root (this is a guess)
            actual_image_path = markdown_file_path.parent / image_relative_path[1:]
        else:
            # Use the root directory to resolve the path
            image_path_without_leading_slash = image_relative_path[1:]
            actual_image_path = (root_dir / image_path_without_leading_slash).resolve()
            logger.info(
                f"Resolved root-relative path: {image_relative_path} -> {actual_image_path}"
            )
    else:
        # Handle regular relative paths as before
        image_relative_path = Path(image_relative_path)
        markdown_file_path = Path(markdown_file_path).resolve()
        actual_image_path = (markdown_file_path.parent / image_relative_path).resolve()

    return actual_image_path


def download_image(image_url: str, image_name: str, image_path: Path) -> None:
    """
    Download an image from a URL and save it to a file.
    """
    try:
        # send GET request to download image
        response = requests.get(image_url, stream=True)
        response.raise_for_status()  # check HTTP error
        
        # full file path
        file_path = os.path.join(image_path, image_name)
        
        # save image
        with open(file_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        logger.info(f"download image success: {file_path}")
        logger.info(f"downloaded image from {image_url} to {image_path / image_name}")

    except requests.exceptions.RequestException as e:
        logger.error(f"download image failed: {e}")
        return None
    except Exception as e:
        logger.error(f"save image failed: {e}")
        return None

def sanitize_filename_component(name: str) -> str:
    """
    Sanitize a string to be safe for filenames by replacing disallowed characters with '_'.

    Args:
        name (str): Raw title or component.

    Returns:
        str: Sanitized component suitable for filenames.
    """
    # Replace path separators and non-word characters with underscores
    sanitized = re.sub(r"[\\/]+", "_", name)
    sanitized = re.sub(r"[^0-9A-Za-z\-_.]+", "_", sanitized)
    # Collapse multiple underscores
    sanitized = re.sub(r"_+", "_", sanitized).strip("._")
    return sanitized or "untitled"

def init_translation_workspace(base_dir: str | Path, md_name: str, language_code: str) -> Dict[str, Path]:
    """
    Initialize Translation workspace structure under base_dir.

    Structure created:
    - Translation_MarkdownName_UniqueSuffix/
      - images/
      - blocks/
      - MarkdownName_original.md (created/overwritten empty)
      - MarkdownName_translation_LanguageCode.md (created/overwritten empty)

    Args:
        base_dir (str | Path): Base directory of the project.
        md_name (str): Name of the markdown file.
        language_code (str): Target language code, e.g. 'zh'.

    Returns:
        Dict[str, Path]: Paths for created items: translation_dir, images_dir, blocks_dir,
                         original_md, translation_md.
    """
    try:
        base_dir = Path(base_dir)
        # Generate unique suffix for Translation directory
        unique_suffix = str(uuid.uuid4())[:8]
        translation_dir = base_dir / f"Translation_{md_name}_{unique_suffix}"
        images_dir = translation_dir / "images"
        blocks_dir = translation_dir / "blocks"

        translation_dir.mkdir(parents=True, exist_ok=True)
        images_dir.mkdir(parents=True, exist_ok=True)
        blocks_dir.mkdir(parents=True, exist_ok=True)

        original_md = translation_dir / f"{md_name}_original.md"
        translation_md = translation_dir / f"{md_name}_translation_{language_code}.md"

        # Create/overwrite empty files
        original_md.write_text("", encoding="utf-8")
        translation_md.write_text("", encoding="utf-8")

        logger.info("Initialized Translation workspace at %s", translation_dir)

        return {
            "translation_dir": translation_dir,
            "images_dir": images_dir,
            "blocks_dir": blocks_dir,
            "original_md": original_md,
            "translation_md": translation_md,
        }
    except Exception as e:
        logger.error(f"Initialize translation workspace failed: {e}")
        raise WorkspaceInitError(str(e))

def get_and_save_original_markdown(translation_dir_original_md: str | Path,
    markdown_file: str | Path) -> str:
    """
    Save the original markdown content into Translation_MarkdownName_UniqueSuffix/MarkdownName_original.md.

    Args:
        translation_dir (str | Path): Path to the Translation directory.
        md_name (str): Name of the markdown file.
        markdown_file (str | Path): Path to the markdown file.

    Returns:
        str: The content of the original markdown file.
    """
    try:
        markdown_file = Path(markdown_file)
        markdown_content = markdown_file.read_text(encoding="utf-8")

        original_md = Path(translation_dir_original_md)
        original_md.write_text(markdown_content, encoding="utf-8")
        logger.info("Wrote original markdown to %s", original_md)
        return markdown_content
    except Exception as e:
        logger.error(f"Read or save original markdown file failed: {e}")
        raise MarkdownIOError(str(e))

def save_translated_markdown(
    translated_md_path: str | Path,
    content: str,
):
    """
    Save the translated markdown into Translation_MarkdownName_UniqueSuffix/MarkdownName_translation_LanguageCode.md.
    translated_md_path (str | Path): Path to the translated markdown file.

    Args:
        translated_md_path (str | Path): Path to the translated markdown file.
        content (str): Translated markdown content.
    """
    try:
        translated_md_path.write_text(content, encoding="utf-8")
        logger.info("Wrote translated markdown to %s", translated_md_path)
    except Exception as e:
        logger.error(f"Save translated markdown file failed: {e}")
        raise MarkdownIOError(str(e))
    

def write_result_block_json(
    translation_blocks_dir: str | Path,
    title: str,
    translation_chunks: List[tuple[int, str]],
    translated_chunks: List[str]
):
    """
    Write a result content block JSON file as per spec:
    {
        "TranslationBlock1": {"OriginalContent": "...", "TranslationContent": "..."},
        "TranslationBlock2": {"OriginalContent": "...", "Error": "..."},
        ...
    }

    Filename: <sanitized_title>.json under Translation_MarkdownName_UniqueSuffix/blocks/.

    Args:
        translation_blocks_dir (str | Path): Path to Translation_MarkdownName_UniqueSuffix/blocks directory.
        title (str): Title name used for filename.
        translation_chunks (List[tuple[int, str]]): List of (token_count, original_text) tuples.
        translated_chunks (List[str]): List of translated content strings corresponding to translation_chunks.
    """
    try:
        translation_blocks_dir = Path(translation_blocks_dir)
        translation_blocks_dir.mkdir(parents=True, exist_ok=True)
        safe_title = sanitize_filename_component(title)
        file_path = translation_blocks_dir / f"{safe_title}.json"

        payload: Dict[str, Dict[str, Any]] = {}

        # Ensure both lists have the same length
        if len(translation_chunks) != len(translated_chunks):
            logger.warning(
                "Mismatch between translation_chunks (%d) and translated_chunks (%d) for title '%s'",
                len(translation_chunks), len(translated_chunks), title
            )
            # Pad the shorter list to match lengths
            min_len = min(len(translation_chunks), len(translated_chunks))
            max_len = max(len(translation_chunks), len(translated_chunks))
            if len(translated_chunks) < max_len:
                translated_chunks.extend([""] * (max_len - len(translated_chunks)))

        for idx, ((token_count, original_text), translated_text) in enumerate(zip(translation_chunks, translated_chunks), start=1):
            key = f"TranslationBlock{idx}"
            block_obj: Dict[str, Any] = {"OriginalContent": original_text}

            # Check if translation contains error message (simple heuristic)
            has_error_keyword = bool(
                translated_text and any(
                    error_keyword in translated_text.lower()
                    for error_keyword in ["error", "exception", "failed", "timeout", "连接超时", "翻译失败"]
                )
            )
            # If user interrupted and this translation is empty/whitespace, mark as Error for better traceability
            interrupted_and_empty = is_interrupted() and (not translated_text or translated_text.strip() == "")

            if has_error_keyword or interrupted_and_empty:
                block_obj["Error"] = translated_text
            else:
                block_obj["TranslationContent"] = translated_text

            payload[key] = block_obj

        file_path.write_text(json.dumps(payload, ensure_ascii=False, indent=4), encoding="utf-8")
        logger.info("Wrote result block JSON to %s", file_path)
    except Exception as e:
        logger.error(f"Write result block JSON file failed: {e}")
        raise ResultBlockWriteError(str(e))

def _detect_extension_from_link(link: str) -> str:
    """
    Detect file extension from a URL or filesystem path. Fallback to '.png'.
    """
    path = urlparse(link).path if re.match(r"^https?://", link, flags=re.I) else link
    ext = os.path.splitext(path)[1].lower()
    if ext:
        return ext
    guessed = mimetypes.guess_extension(mimetypes.guess_type(path)[0] or "image/png")
    return guessed or ".png"

def copy_or_download_image(
    image_link: str,
    md_file_path: str | Path,
    root_dir: Path,
    destination_dir: str | Path,
    title: str,
    fig_index: int,
) -> Optional[Path]:
    """
    Save an image referenced in markdown into Translation_MarkdownName_UniqueSuffix/images by either downloading (http/https)
    or copying from local path. The saved filename will be '<Title>_fig_<n><ext>'.

    Args:
        image_link (str): The image URL or relative/local path.
        md_file_path (str | Path): Source markdown file path for resolving relative paths.
        root_dir (Path): Project root directory for root-relative path resolution.
        destination_dir (str | Path): Directory where the image will be saved.
        title (str): Title used for naming.
        fig_index (int): Figure index starting at 1.

    Returns:
        Optional[Path]: Saved image absolute path, or None on failure.
    """
    destination_dir = Path(destination_dir)
    destination_dir.mkdir(parents=True, exist_ok=True)

    ext = _detect_extension_from_link(image_link)
    safe_title = sanitize_filename_component(title)
    image_name = f"{safe_title}_fig_{fig_index}{ext}"
    target_path = destination_dir / image_name

    try:
        parsed = urlparse(image_link)
        if parsed.scheme in ("http", "https"):
            download_image(image_link, image_name, destination_dir)
            return target_path
        else:
            actual_path = get_actual_image_path(image_link, md_file_path, root_dir)
            shutil.copyfile(actual_path, target_path)
            logger.info("Copied local image %s to %s", actual_path, target_path)
            return target_path
    except Exception as e:
        logger.error("Failed to save image '%s': %s", image_link, e)
        return None

