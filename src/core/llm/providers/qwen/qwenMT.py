from pathlib import Path
from src.core.llm.markdown_translator import MarkdownTranslator
from config.llm_config.aiconfig import AIConfig
from openai import OpenAI
import logging
import time
import asyncio

logger = logging.getLogger(__name__)

class QwenMTMarkdownTranslator(MarkdownTranslator):
    """QwenMT implementation for markdown translation."""

    def __init__(self, root_dir: Path = None):
        """Initialize translator with QwenMT configuration.

        Args:
            root_dir: Optional root directory for the project
        """
        super().__init__(root_dir)

        try:
            self.api_key = AIConfig.get_qwen_api_key()
        except Exception as e:
            logger.error(f"Error getting Qwen API key: {e}")
            raise e

        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )

        self.prompt = AIConfig.get_prompt("QwenMT")

        if self.source_language == "":
            self.source_language = "auto"

    async def translate_text(self, text: str) -> str:
        """Execute translation prompt against QwenMT service.

        Args:
            prompt: Translation instruction prompt content
            text: Text to translate

        Returns:
            Translated text content or empty string on error
        """
        try:
            # Configure model parameters for translation quality
            

            start_time = time.time()

            messages = [
                        {
                            "role": "user",
                            "content": text
                        }
            ]

            if self.prompt:
                translation_options_with_domains = {
                "source_lang": self.source_language,
                "target_lang": self.target_language,
                "domains": self.prompt
                }
            else:
                translation_options_with_domains = {
                "source_lang": self.source_language,
                "target_lang": self.target_language
                }

            logger.info(f"translation_options_with_domains: {translation_options_with_domains}")

            completion_with_domains = self.client.chat.completions.create(
                model="qwen-mt-plus",
                messages=messages,
                extra_body={
                    "translation_options": translation_options_with_domains
                }
            )

            result = completion_with_domains.choices[0].message.content
            end_time = time.time()
            logger.info(
                f"Text translated in {end_time - start_time} seconds"
            )

            await asyncio.sleep(1)
            return str(result)
        except Exception as e:
            logger.error(f"Error in text translation - {self.prompt}: {e}")
            return str(e)