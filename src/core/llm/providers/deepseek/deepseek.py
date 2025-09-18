from pathlib import Path
from src.core.llm.markdown_translator import MarkdownTranslator
from config.llm_config.aiconfig import AIConfig
import logging
import time
import asyncio
from openai import OpenAI

logger = logging.getLogger(__name__)

class DeepSeekMarkdownTranslator(MarkdownTranslator):
    """DeepSeek implementation for markdown translation."""

    def __init__(self, root_dir: Path = None):
        """Initialize translator with DeepSeek configuration.

        Args:
            root_dir: Optional root directory for the project
        """
        super().__init__(root_dir)

        try:
            self.api_key = AIConfig.get_deepseek_api_key()
        except Exception as e:
            logger.error(f"Error getting DeepSeek API key: {e}")
            raise e

        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://api.deepseek.com",
        )

        self.prompt = AIConfig.get_prompt("DeepSeek")

    async def translate_text(self, text: str) -> str:
        """Execute translation prompt against DeepSeek service.

        Args:
            prompt: Translation instruction prompt content
            text: Text to translate

        Returns:
            Translated text content or empty string on error
        """
        try:
            # Configure model parameters for translation quality
            

            start_time = time.time()

            if self.prompt:
                prompt = self.prompt
            else:
                prompt = f"translate the following text to {self.target_language}: "

            logger.info(f"Deepseek Prompt: {prompt}")

            content = prompt + "\n" + text

            response = self.client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "You are a helpful assistant"},
                {"role": "user", "content": content},
            ],
            temperature=1.3,
            stream=False
            )

            result = response.choices[0].message.content

            end_time = time.time()
            logger.info(
                f"Text translated in {end_time - start_time} seconds"
            )

            await asyncio.sleep(1)
            return str(result)
        except Exception as e:
            logger.error(f"Error in text translation - {self.prompt}: {e}")
            return str(e)