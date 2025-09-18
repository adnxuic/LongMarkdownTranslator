"""
This module contains utility functions for handling Markdown content.
Functions include loading language mappings, generating translation prompts,
and processing specific Markdown structures such as comments and URLs.
"""

import re
import tiktoken
import logging

logger = logging.getLogger(__name__)


def _is_setext_h1(upper_line: str, underline: str) -> bool:
    """Return True if the two lines form a Setext-style H1.

    A Setext H1 is defined as a line of text followed by a line consisting
    primarily of '=' characters (with optional surrounding whitespace).
    """
    if not upper_line.strip():
        return False
    underline_stripped = underline.strip()
    if not underline_stripped:
        return False
    return all(ch == "=" for ch in underline_stripped)


def split_content_blocks_by_h1(content: str, md_name: str) -> list[tuple[str, str]]:
    """Split markdown content into content blocks by H1.

    Rules:
    - Between two first-level headings (H1) is one content block, named by the
      H1's text.
    - Recognizes both ATX H1 ('# Title') and Setext H1 (Title + underline of '=')
    - If the document has no H1 at all, treat the entire document as one block
      named by the markdown file name (md_name).
    - If there is content before the first H1, it becomes a block named md_name.

    Args:
        content: Full markdown text
        md_name: Markdown filename stem used for unnamed preface or no-H1 cases

    Returns:
        list[tuple[str, str]]: List of (title, block_content). The block_content
        includes the H1 line itself (ATX "# Title" or Setext title + underline).
    """
    lines = content.splitlines()

    blocks: list[tuple[str, str]] = []
    current_title: str | None = None
    current_lines: list[str] = []
    title_counts: dict[str, int] = {}

    i = 0
    total = len(lines)

    def _make_unique(title: str) -> str:
        """Ensure block title uniqueness when duplicate H1s appear."""
        # We cannot check membership directly in list[tuple]; use a counter map
        if title not in title_counts:
            title_counts[title] = 1
            return title
        # Title already seen; append incrementing suffix
        count = title_counts.get(title, 1)
        while True:
            candidate = f"{title} ({count})"
            if candidate not in title_counts:
                title_counts[title] = count + 1
                return candidate
            count += 1

    def flush_block(title: str | None, collected: list[str]):
        if not collected:
            return
        base_title = title if title else md_name
        block_title = _make_unique(base_title)
        blocks.append((block_title, "\n".join(collected).rstrip("\n")))

    while i < total:
        line = lines[i]

        # Detect ATX H1: "# Title" but not "##" etc.
        atx_match = re.match(r"^#\s+(.+?)\s*$", line)

        # Detect Setext H1: "Title" followed by "======"
        setext_match = False
        if i + 1 < total:
            setext_match = _is_setext_h1(line, lines[i + 1])

        if atx_match:
            # Flush previous block
            flush_block(current_title, current_lines)
            # Start new block including the H1 line itself
            current_lines = [line]
            current_title = atx_match.group(1).strip()
            i += 1
            continue
        elif setext_match:
            # Flush previous block
            flush_block(current_title, current_lines)
            # Start new block including the title line and underline line
            current_lines = [line, lines[i + 1]]
            current_title = line.strip()
            # Skip the underline line
            i += 2
            continue
        else:
            current_lines.append(line)
            i += 1

    # Flush the last collected lines
    flush_block(current_title, current_lines)

    if not blocks:
        # No lines or only whitespace → single block with md_name
        single = content.strip("\n")
        blocks.append((_make_unique(md_name), single))

    return blocks

def count_tokens(text: str, tokenizer) -> int:
    """
    Count the number of tokens in a given text using the tokenizer.

    Args:
        text (str): The text to tokenize.
        tokenizer (tiktoken.Encoding): The tokenizer to use.

    Returns:
        int: The number of tokens in the text.
    """
    return len(tokenizer.encode(text))

def split_content_block_to_paragraphs(
    content: str, tokenizer: tiktoken.Encoding | None = None
) -> list[tuple[int, str]]:
    """Split markdown into paragraphs and compute token count for each.

    Rules:
    - Normal paragraphs: split by blank lines (two or more newlines). Token is
      the actual token count.
    - Code blocks (```...```) are treated as individual paragraphs with token count -1.
    - Quote blocks (> prefixed multi-line content) are treated as individual paragraphs.
    - Table blocks (| ... | multi-line content) are treated as individual paragraphs with token count -1.
    - Image paragraph: if a paragraph contains only one markdown image (e.g.,
      "![](url)" or "![alt](url)"), its token count is -1.
    - If an image marker and text are on the same line (i.e., text follows
      immediately after "![...](...)" without a newline), split into two
      paragraphs: one image paragraph and one text paragraph.

    Args:
        content: Raw markdown text block.
        tokenizer: Tokenizer to use. If not provided, defaults to
            encoding "cl100k_base".

    Returns:
        list[tuple[int, str]]: [(token_count or -1, paragraph_text)]
        Token count is -1 for: images, code blocks, and table blocks.
    """
    if tokenizer is None:
        # Fallback to a general encoding; remain consistent with other modules
        tokenizer = tiktoken.get_encoding("cl100k_base")

    # Define patterns for special blocks
    code_block_pattern = r"```[\s\S]*?```"
    blockquote_pattern = r"(?:^\s*>.*(?:\n^\s*>.*)*)"
    table_pattern = r"(?:^\s*\|.*\|.*(?:\n^\s*\|.*\|.*)*)"
    
    # Combine patterns (excluding HTML tags as requested)
    block_pattern = re.compile(
        f"({code_block_pattern}|{blockquote_pattern}|{table_pattern})",
        re.MULTILINE
    )
    
    image_pattern = re.compile(r"!\[[^\]]*\]\([^\)]+\)")
    processed_paragraphs: list[str] = []
    
    # Find all special blocks and their positions
    matches = list(block_pattern.finditer(content))
    last_end = 0
    
    for match in matches:
        start, end = match.span()
        
        # Add content before this special block
        if start > last_end:
            before_content = content[last_end:start]
            if before_content.strip():
                # Process regular content (split by blank lines and handle images)
                raw_paragraphs = [p for p in re.split(r"\n{2,}", before_content) if p and p.strip()]
                for para in raw_paragraphs:
                    processed_paragraphs.extend(_process_paragraph_with_images(para, image_pattern))
        
        # Add the special block itself
        special_block = match.group(1)

        # If this is a table block and the last line contains trailing text
        # after the final '|', split that trailing text out so that the table
        # becomes its own paragraph and the trailing text is treated as normal
        # content that follows.
        def _looks_like_table_block(text: str) -> bool:
            lines = [ln for ln in text.split("\n") if ln.strip()]
            if not lines:
                return False
            first = lines[0].lstrip()
            return first.startswith("|")

        if _looks_like_table_block(special_block):
            lines = special_block.split("\n")
            if lines:
                last_line = lines[-1]
                # Find the last '|' in the last line
                last_bar_index = last_line.rfind("|")
                if last_bar_index != -1 and last_bar_index + 1 < len(last_line):
                    trailing_segment = last_line[last_bar_index + 1 :]
                    # Only treat as trailing text if there is non-whitespace
                    # content after the last '|'.
                    if trailing_segment.strip():
                        # Trim table last line to end at the last '|'
                        lines[-1] = last_line[: last_bar_index + 1].rstrip()
                        table_only_block = "\n".join(lines)
                        processed_paragraphs.append(table_only_block)

                        # Adjust last_end so that trailing text becomes part of
                        # the upcoming "before_content" of the next iteration.
                        consumed_len = len(special_block) - len(trailing_segment)
                        last_end = start + consumed_len
                        continue

        # Default: push the block as-is
        processed_paragraphs.append(special_block)
        last_end = end
    
    # Add remaining content after the last special block
    if last_end < len(content):
        remaining_content = content[last_end:]
        if remaining_content.strip():
            # Process regular content (split by blank lines and handle images)
            raw_paragraphs = [p for p in re.split(r"\n{2,}", remaining_content) if p and p.strip()]
            for para in raw_paragraphs:
                processed_paragraphs.extend(_process_paragraph_with_images(para, image_pattern))

    def _is_image_only(paragraph: str) -> bool:
        """Return True if the paragraph consists of a single image marker only."""
        stripped = paragraph.strip()
        return bool(re.fullmatch(r"!\[[^\]]*\]\([^\)]+\)", stripped))

    def _is_code_block(paragraph: str) -> bool:
        """Return True if the paragraph is a code block."""
        stripped = paragraph.strip()
        return stripped.startswith("```") and stripped.endswith("```")

    def _is_table_block(paragraph: str) -> bool:
        """Return True if the paragraph is a table block."""
        lines = [line.strip() for line in paragraph.split("\n") if line.strip()]
        if not lines:
            return False
        # Check if all non-empty lines start and end with |
        return all(line.startswith("|") and line.endswith("|") for line in lines)

    results: list[tuple[int, str]] = []
    for para in processed_paragraphs:
        if _is_image_only(para):
            results.append((-1, para))
        elif _is_code_block(para):
            results.append((-1, para))
        elif _is_table_block(para):
            results.append((-1, para))
        else:
            tokens = count_tokens(para, tokenizer)
            results.append((tokens, para))

    return results

def split_super_long_paragraph(paragraph: str, max_tokens: int) -> list[str]:
    """Split a super long paragraph into multiple sentence/clause chunks.

    The function ensures each returned chunk's token count is <= max_tokens.
    Strategy:
    1) Try sentence-level segmentation for both English and Chinese punctuation.
    2) If any sentence still exceeds the limit, split further by clause delimiters
       (commas, semicolons, Chinese enumeration commas, etc.).
    3) As a final fallback, greedily split by token budget at character granularity.

    Args:
        paragraph: The original paragraph text to be split.
        max_tokens: Maximum tokens allowed per returned chunk.

    Returns:
        A list of text chunks, each with token count <= max_tokens.
    """
    if not paragraph or max_tokens <= 0:
        return [paragraph] if paragraph else []

    tokenizer = tiktoken.get_encoding("cl100k_base")

    def _within_budget(text: str) -> bool:
        return count_tokens(text, tokenizer) <= max_tokens

    def _greedy_split_by_tokens(text: str) -> list[str]:
        # Fallback splitter: produce chunks that fit the token budget by
        # greedily appending characters.
        if not text:
            return []
        chunks: list[str] = []
        current: list[str] = []
        for ch in text:
            tentative = "".join(current) + ch
            if _within_budget(tentative) or not current:
                current.append(ch)
            else:
                chunks.append("".join(current))
                current = [ch]
        if current:
            chunks.append("".join(current))
        return chunks

    def _accumulate_units(units: list[str]) -> list[str]:
        # Merge units while respecting token budget
        result: list[str] = []
        buf: list[str] = []
        for unit in units:
            unit = unit.strip()
            if not unit:
                continue
            if not buf:
                buf.append(unit)
                continue
            tentative = "".join(buf) + unit
            if _within_budget(tentative):
                buf.append(unit)
            else:
                result.append("".join(buf))
                buf = [unit]
        if buf:
            result.append("".join(buf))
        return result

    # Step 1: sentence-level split (handles English and Chinese punctuation)
    # Capture sequences ending with sentence punctuation or end of string.
    sentence_pattern = re.compile(r"[^。！？.!?;\n]+(?:[。！？.!?;]+|$)")
    sentences = [m.group(0) for m in sentence_pattern.finditer(paragraph)]

    # If sentence split fails (e.g., returns empty), use whole paragraph
    if not sentences:
        sentences = [paragraph]

    # Step 2: For any sentence over budget, split by clause delimiters
    clause_delims_pattern = re.compile(r"[^，,、；;：:]+(?:[，,、；;：:]+|$)")
    normalized_units: list[str] = []
    for sent in sentences:
        if _within_budget(sent):
            normalized_units.append(sent)
            continue
        # Split into clauses
        clauses = [m.group(0) for m in clause_delims_pattern.finditer(sent)]
        # If clause split still yields a single huge clause, fallback to greedy
        if len(clauses) == 1 and not _within_budget(clauses[0]):
            normalized_units.extend(_greedy_split_by_tokens(clauses[0]))
        else:
            for clause in clauses:
                clause = clause.strip()
                if not clause:
                    continue
                if _within_budget(clause):
                    normalized_units.append(clause)
                else:
                    normalized_units.extend(_greedy_split_by_tokens(clause))

    # Step 3: Accumulate normalized units into chunks within budget
    if not normalized_units:
        normalized_units = [paragraph]

    chunks = _accumulate_units(normalized_units)

    # Final safety: ensure each chunk fits; if not, greedy split it further
    final_chunks: list[str] = []
    for ch in chunks:
        if _within_budget(ch):
            final_chunks.append(ch)
        else:
            final_chunks.extend(_greedy_split_by_tokens(ch))

    return final_chunks


def _process_paragraph_with_images(para: str, image_pattern) -> list[str]:
    """Helper function to process a paragraph and split on images if needed."""
    result_paragraphs = []
    
    # Check if paragraph contains image marker and split accordingly
    pending = [para]
    while pending:
        current = pending.pop(0)
        lines = current.split("\n")
        split_done = False

        for idx, line in enumerate(lines):
            m = image_pattern.search(line)
            if not m:
                continue
            
            # Case 1: Image marker with text on the same line
            after_img = line[m.end():]
            if after_img.strip():
                # Split: image part vs text part on same line + remaining lines
                left_line = line[: m.end()]
                left_part_lines = lines[:idx] + [left_line]
                left_part = "\n".join(left_part_lines)

                right_line = line[m.end():]
                right_part_lines = [right_line] + lines[idx + 1 :]
                right_part = "\n".join(right_part_lines)

                result_paragraphs.append(left_part)
                pending.insert(0, right_part)
                split_done = True
                break
            
            # Case 2: Image marker alone but followed by more content
            elif idx + 1 < len(lines) or lines[:idx]:
                # There are lines before or after the image line
                has_content_before = any(l.strip() for l in lines[:idx])
                has_content_after = any(l.strip() for l in lines[idx + 1:])
                
                if has_content_before or has_content_after:
                    # Split: everything up to and including image line vs remaining content
                    left_part_lines = lines[:idx + 1]
                    left_part = "\n".join(left_part_lines)
                    
                    if has_content_after:
                        right_part_lines = lines[idx + 1:]
                        right_part = "\n".join(right_part_lines)
                        
                        result_paragraphs.append(left_part)
                        pending.insert(0, right_part)
                        split_done = True
                        break
                    else:
                        # Only content before image, just add the left part
                        result_paragraphs.append(left_part)
                        split_done = True
                        break

        if not split_done:
            result_paragraphs.append(current)
    
    return result_paragraphs

def recombine_paragraphs_into_translation_chunks(paragraphs: list[tuple[int, str]], max_tokens: int = 1536) -> list[tuple[int, str]]:
    """
    Recombine paragraphs into translation chunks.
    
    Args:
        paragraphs: List of (token_count, paragraph_text) tuples
        max_tokens: Maximum tokens allowed per translation chunk
    
    Returns:
        list[tuple[int, str]]: [(token_count or -1, chunk_text)]
        Token count is -1 for: images, code blocks, and table blocks.
        Quote blocks maintain their token count but form separate chunks.
    """
    def _is_quote_block(paragraph: str) -> bool:
        """Return True if the paragraph is a quote block."""
        lines = [line.strip() for line in paragraph.split("\n") if line.strip()]
        if not lines:
            return False
        # Check if all non-empty lines start with >
        return all(line.startswith(">") for line in lines)
    
    if not paragraphs:
        return []
    
    translation_chunks: list[tuple[int, str]] = []
    current_chunk_paragraphs: list[str] = []
    current_chunk_tokens: int = 0
    
    for token_count, paragraph_text in paragraphs:
        # Case 1: Quote blocks form separate chunks but maintain their token count
        if token_count != -1 and _is_quote_block(paragraph_text):
            # Save current accumulated chunk if any
            if current_chunk_paragraphs:
                chunk_text = "\n\n".join(current_chunk_paragraphs)
                translation_chunks.append((current_chunk_tokens, chunk_text))
                current_chunk_paragraphs = []
                current_chunk_tokens = 0
            
            # Quote block forms its own chunk with preserved token count
            translation_chunks.append((token_count, paragraph_text))
            continue
        
        # Case 2: Paragraphs with -1 tokens (images, code blocks, table blocks) form separate chunks
        if token_count == -1:
            # Save current accumulated chunk if any
            if current_chunk_paragraphs:
                chunk_text = "\n\n".join(current_chunk_paragraphs)
                translation_chunks.append((current_chunk_tokens, chunk_text))
                current_chunk_paragraphs = []
                current_chunk_tokens = 0
            
            # -1 paragraphs form independent translation chunks
            translation_chunks.append((-1, paragraph_text))
            continue
        
        # Case 3: Single paragraph with tokens > max_tokens forms its own chunk
        if token_count > max_tokens:
            # Save current accumulated chunk if any
            if current_chunk_paragraphs:
                chunk_text = "\n\n".join(current_chunk_paragraphs)
                translation_chunks.append((current_chunk_tokens, chunk_text))
                current_chunk_paragraphs = []
                current_chunk_tokens = 0
            
            # Large paragraph forms independent translation chunk
            translation_chunks.append((token_count, paragraph_text))
            continue
        
        # Case 4: Normal paragraphs, try to merge into current translation chunk
        # Check if adding this paragraph would exceed max_tokens
        new_total_tokens = current_chunk_tokens + token_count
        
        if current_chunk_paragraphs and new_total_tokens > max_tokens:
            # Adding current paragraph would exceed limit, save current chunk first
            chunk_text = "\n\n".join(current_chunk_paragraphs)
            translation_chunks.append((current_chunk_tokens, chunk_text))
            
            # Start new translation chunk
            current_chunk_paragraphs = [paragraph_text]
            current_chunk_tokens = token_count
        else:
            # Can add to current translation chunk
            current_chunk_paragraphs.append(paragraph_text)
            current_chunk_tokens = new_total_tokens
    
    # Save the final translation chunk if any
    if current_chunk_paragraphs:
        chunk_text = "\n\n".join(current_chunk_paragraphs)
        translation_chunks.append((current_chunk_tokens, chunk_text))
    
    return translation_chunks