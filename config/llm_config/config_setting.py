import json
import logging
import os
from pathlib import Path
from typing import Dict, Any, Optional
from src.utils.common.exceptions import ConfigError

logger = logging.getLogger(__name__)


class ConfigSetting:
    """Configuration setting class, for reading and writing configuration file"""
    
    def __init__(self):
        self.config_path = Path(__file__).parent.parent / "config.json"
        # Ensure backward-compatible default structure in memory (do not auto-write secrets)
        self._default_config: Dict[str, Any] = {
            "SELECTED_MODEL": "QwenMT",
            "Prompt": {"QwenMT": "", "DeepSeek": ""},
            "SourceLanguage": "English",
            "TargetLanguage": "Chinese",
        }
        
    def read_config(self) -> Dict[str, Any]:
        """Read configuration file"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            # Fill defaults for missing keys (but do not write back automatically)
            for k, v in self._default_config.items():
                if k not in config:
                    config[k] = v
            # Ensure nested keys in Prompt exist
            config.setdefault("Prompt", {}).setdefault("QwenMT", "")
            config.setdefault("Prompt", {}).setdefault("DeepSeek", "")
            logger.info("Configuration file read successfully")
            return config
        except FileNotFoundError as e:
            logger.warning(f"Configuration file not found, creating default one: {self.config_path}")
            # Create parent directory if missing
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            default_conf = dict(self._default_config)
            # Persist a default config.json without secrets
            self.write_config(default_conf)
            return default_conf
        except json.JSONDecodeError as e:
            logger.error(f"Invalid configuration file format: {e}")
            # Do not overwrite potentially user-edited file automatically; return defaults
            return dict(self._default_config)
    
    def write_config(self, config: Dict[str, Any]) -> None:
        """Write configuration file"""
        try:
            # Never write API keys to config.json
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            logger.info("Configuration file written successfully")
        except Exception as e:
            logger.error(f"Failed to write configuration file: {e}")
            raise ConfigError(f"Failed to write config.json: {e}")
    
    def update_api_keys(self, qwen_key: str = None, deepseek_key: str = None) -> None:
        """Deprecated: API keys are no longer stored in config.json.
        This method is retained for backward compatibility and will NO-OP while logging a warning.
        """
        logger.warning(
            "update_api_keys is deprecated and does not write secrets to config.json. "
            "Please use environment variables or .env file."
        )
    
    def update_model_selection(self, model: str) -> None:
        """Update selected model"""
        config = self.read_config()
        config["SELECTED_MODEL"] = model
        self.write_config(config)
        logger.info(f"Model selection updated to: {model}")
    
    def update_prompt(self, model: str, prompt: str) -> None:
        """Update prompt for the model"""
        config = self.read_config()
        config["Prompt"][model] = prompt
        self.write_config(config)
        logger.info(f"Prompt for model {model} updated successfully")
    
    def update_languages(self, source_language: str = None, target_language: str = None) -> None:
        """Update source language and target language"""
        config = self.read_config()
        
        if source_language is not None:
            config["SourceLanguage"] = source_language
        if target_language is not None:
            config["TargetLanguage"] = target_language
            
        self.write_config(config)
        logger.info(f"Language settings updated successfully: source language={source_language}, target language={target_language}")
    
    def update_all_settings(self, 
                           qwen_key: str = None,
                           deepseek_key: str = None,
                           selected_model: str = None,
                           source_language: str = None,
                           target_language: str = None,
                           prompts: Dict[str, str] = None) -> None:
        """Update all settings at once"""
        config = self.read_config()
        
        # Never persist API keys here. They must be managed via env/.env
        
        # Update model selection
        if selected_model is not None:
            config["SELECTED_MODEL"] = selected_model
        
        # Update language settings
        if source_language is not None:
            config["SourceLanguage"] = source_language
        if target_language is not None:
            config["TargetLanguage"] = target_language
        
        # Update prompt
        if prompts is not None:
            for model, prompt in prompts.items():
                config["Prompt"][model] = prompt
        
        self.write_config(config)
        logger.info("All configuration settings updated successfully")


# -------- New helpers for environment-based secret management --------
def _project_root() -> Path:
    """Return the project root directory (two levels up from this file)."""
    return Path(__file__).resolve().parents[2]


def env_file_path(explicit_path: Optional[Path] = None) -> Path:
    """Return the intended .env file path under project root unless an explicit path is provided."""
    if explicit_path is not None:
        return explicit_path
    return _project_root() / ".env"


def set_session_keys(qwen_key: Optional[str] = None, deepseek_key: Optional[str] = None) -> None:
    """Set API keys in current process environment only (not persisted)."""
    if qwen_key:
        os.environ["DASHSCOPE_API_KEY"] = qwen_key
        logger.info("DASHSCOPE_API_KEY set for current session")
    if deepseek_key:
        os.environ["DEEPSEEK_API_KEY"] = deepseek_key
        logger.info("DEEPSEEK_API_KEY set for current session")


def write_env_keys(qwen_key: Optional[str] = None, deepseek_key: Optional[str] = None, env_path: Optional[Path] = None) -> Path:
    """Persist API keys into a .env file. Returns the path written.

    Requires python-dotenv.
    """
    target_path = env_file_path(env_path)
    try:
        from dotenv import set_key  # type: ignore
    except Exception as e:
        raise ConfigError(
            "python-dotenv is required to write .env. Please install it: pip install python-dotenv"
        ) from e

    target_path.parent.mkdir(parents=True, exist_ok=True)
    # Ensure the file exists before set_key operations
    if not target_path.exists():
        target_path.write_text("", encoding="utf-8")

    if qwen_key is not None and qwen_key != "":
        set_key(str(target_path), "DASHSCOPE_API_KEY", qwen_key)
        logger.info("Wrote DASHSCOPE_API_KEY to %s", target_path)
    if deepseek_key is not None and deepseek_key != "":
        set_key(str(target_path), "DEEPSEEK_API_KEY", deepseek_key)
        logger.info("Wrote DEEPSEEK_API_KEY to %s", target_path)

    return target_path

def update_config_from_gui(settings: Dict[str, Any]) -> None:
    """Convenience function to update configuration from GUI"""
    config_setting = ConfigSetting()
    config_setting.update_all_settings(
        # Never persist keys here
        selected_model=settings.get("selected_model"),
        source_language=settings.get("source_language"),
        target_language=settings.get("target_language"),
        prompts=settings.get("prompts")
    )
