from abc import ABC, abstractmethod
import logging
from pathlib import Path
from config.llm_config.aiconfig import AIConfig

logger = logging.getLogger(__name__)


class MarkdownTranslator(ABC):
    """Define interface for markdown translation services.

    Provides common utilities and abstract methods to be implemented by providers.
    """

    TRANSLATION_TIMEOUT_SECONDS = 300  # Translation timeout in seconds

    def __init__(self, root_dir: Path = None):
        """Initialize translator with project configuration.

        Args:
            root_dir: Root directory of the project for path calculations
        """
        self.root_dir = root_dir
        self.source_language, self.target_language = AIConfig.get_source_target_language()

    @abstractmethod
    async def translate_text(self, text: str) -> str:
        """Execute a single translation prompt against LLM provider.

        Args:
            prompt: Translation instruction prompt content
            text: Text to translate

        Returns:
            Translated text content
        """
        pass

    @classmethod
    def create(cls, root_dir: Path = None) -> "MarkdownTranslator":
        """Create appropriate markdown translator based on configured provider.

        Factory method that instantiates the correct implementation based on
        the LLM provider configuration.

        Args:
            root_dir: Root directory of the project for path calculations

        Returns:
            Appropriate translator implementation instance

        Raises:
            ValueError: If no valid LLM provider is configured
        """
        selected_model = AIConfig.selected_model()
        if selected_model is None:
            raise ValueError(
                "No valid LLM provider configured. Please check your .env file and ensure AZURE_OPENAI_API_KEY or OPENAI_API_KEY is set."
            )

        if selected_model == "QwenMT":
            from src.core.llm.providers.qwen.qwenMT import (
                QwenMTMarkdownTranslator,
            )

            return QwenMTMarkdownTranslator(root_dir)

        elif selected_model == "DeepSeek":
            from src.core.llm.providers.deepseek.deepseek import (
                DeepSeekMarkdownTranslator,
            )

            return DeepSeekMarkdownTranslator(root_dir)
        else:
            raise ValueError(
                f"Unsupported LLM provider '{selected_model}'. Supported providers: QwenMT, OPENAI. Please check your configuration."
            )
