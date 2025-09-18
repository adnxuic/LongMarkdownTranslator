import os
import json
from pathlib import Path
import logging
from src.utils.common.exceptions import ConfigError

# Try to load environment variables from a .env file if python-dotenv is available.
# This allows users to store API keys in .env instead of config.json.
try:
    from dotenv import load_dotenv, find_dotenv  # type: ignore

    # Load the first .env discovered upwards from CWD. Do not override existing envs.
    load_dotenv(find_dotenv(), override=False)
except Exception:  # pragma: no cover - optional dependency
    # If python-dotenv is not installed, continue silently; env vars may still be set.
    pass

logger = logging.getLogger(__name__)

class AIConfig:
    """
    AI Configuration
    """

    @staticmethod
    def get_qwen_api_key():
        """Retrieve the Qwen API key from environment variables or config file."""
        # First try environment variable (possibly loaded from .env)
        api_key = os.getenv("DASHSCOPE_API_KEY")
        if api_key:
            return api_key

        # Best-effort: attempt to (re)load .env in case it was created after import
        try:
            from dotenv import load_dotenv, find_dotenv  # type: ignore

            load_dotenv(find_dotenv(), override=False)
            api_key = os.getenv("DASHSCOPE_API_KEY")
            if api_key:
                return api_key
        except Exception:
            pass
        
        logger.error("Qwen API key not found in environment")
        raise ConfigError("Qwen API key not found. Set DASHSCOPE_API_KEY or add it to .env")

    @staticmethod
    def get_deepseek_api_key():
        """Retrieve the DeepSeek API key from environment variables or config file."""
        # First try environment variable (possibly loaded from .env)
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if api_key:
            return api_key

        # Best-effort: attempt to (re)load .env in case it was created after import
        try:
            from dotenv import load_dotenv, find_dotenv  # type: ignore

            load_dotenv(find_dotenv(), override=False)
            api_key = os.getenv("DEEPSEEK_API_KEY")
            if api_key:
                return api_key
        except Exception:
            pass

        logger.error("DeepSeek API key not found in environment")
        raise ConfigError("DeepSeek API key not found. Set DEEPSEEK_API_KEY or add it to .env")

    @staticmethod
    def selected_model():
        """Retrieve the selected model from config file."""
        config_path = Path(__file__).parent.parent / "config.json"
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                model = config.get("SELECTED_MODEL", "")
                if model:
                    return model
                else:
                    logger.error("Don't have any model, can't continue translation")
                    raise ConfigError("No model selected in config.json")
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.error(f"Read config file failed: {e}")
            raise ConfigError(f"Failed to read config.json: {e}")

    @staticmethod
    def get_prompt(model: str) -> str|None:
        """
        Retrieve the prompt from config file.
        Args:
            model: The model to get the prompt for

        Returns:
            The prompt for the model
        """
        config_path = Path(__file__).parent.parent / "config.json"
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                prompt = config.get("Prompt", {}).get(model, "")
                return prompt if prompt else None
        except (FileNotFoundError, json.JSONDecodeError):
            return None
        
    @staticmethod
    def get_source_target_language():
        """Retrieve the source language from config file."""
        config_path = Path(__file__).parent.parent / "config.json"
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                source_language = config.get("SourceLanguage", "")
                target_language = config.get("TargetLanguage", "")
                logger.info(f"source_language: {source_language}, target_language: {target_language}")
                # Target language is required, source language can be empty
                if target_language:
                    return source_language, target_language
                else:
                    logger.error("Target language not found, can't continue translation")
                    raise ConfigError("Target language missing in config.json")
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.error(f"Read config file failed: {e}")
            raise ConfigError(f"Failed to read config.json: {e}")