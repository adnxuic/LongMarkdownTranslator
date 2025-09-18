import sys
from pathlib import Path

# Ensure project root is on sys.path before importing project packages
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from config.llm_config.aiconfig import AIConfig

print(AIConfig.get_prompt("QwenMT"))
print(AIConfig.get_prompt("DeepSeek"))
