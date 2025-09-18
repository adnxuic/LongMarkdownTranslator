#!/usr/bin/env python3
"""
Long Markdown Translator
Main entry point, start GUI application
"""

import sys
import logging
from pathlib import Path

# Add project root directory to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from gui import main as gui_main


def setup_logging():
    """Set up basic logging configuration"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )


def main():
    """Main function, start GUI application"""
    try:
        # Set up logging
        setup_logging()
        logger = logging.getLogger(__name__)
        
        # Best-effort load of .env at application start (no override)
        try:
            from dotenv import load_dotenv, find_dotenv  # type: ignore
            load_dotenv(find_dotenv(), override=False)
            logger.info(".env loaded (if present)")
        except Exception:
            # Optional dependency; continue even if unavailable
            pass

        logger.info("Start LongMarkdown Translator GUI application")
        
        # Start GUI
        gui_main()
        
    except KeyboardInterrupt:
        print("\nProgram interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"Start failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
