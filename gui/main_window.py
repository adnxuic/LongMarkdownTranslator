import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import logging
import traceback
from pathlib import Path
import queue
import time
from typing import Dict, Any

from config.llm_config.config_setting import (
    ConfigSetting,
    update_config_from_gui,
    set_session_keys,
    write_env_keys,
)
from config.llm_config.aiconfig import AIConfig
from src.core.translate import translate_markdown
from src.utils.common.exceptions import ConfigError, WorkspaceInitError, MarkdownIOError, ResultBlockWriteError
from src.core.project.interrupts import request_interrupt, clear_interrupt


class QueueHandler(logging.Handler):
    """Custom log handler, put log messages into queue for GUI display"""
    
    def __init__(self, log_queue):
        super().__init__()
        self.log_queue = log_queue
    
    def emit(self, record):
        self.log_queue.put(self.format(record))


class ScrollableFrame(ttk.Frame):
    """A vertically scrollable frame for embedding many widgets in limited space.

    This wraps a `tk.Canvas` with a vertical `ttk.Scrollbar` and exposes
    `interior` as the container where children should be packed/gridded.
    """

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)

        self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0)
        self.vscrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vscrollbar.set)

        self.vscrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Frame inside canvas acts as the true parent for content
        self.interior = ttk.Frame(self.canvas)
        self.window_id = self.canvas.create_window((0, 0), window=self.interior, anchor="nw")

        # Update scrollregion when interior changes size
        self.interior.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )

        # Ensure the interior width tracks the canvas width
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self.window_id, width=e.width),
        )

        # Mouse wheel scrolling (Windows)
        self._bind_mousewheel()

    def _bind_mousewheel(self):
        def _on_mousewheel(event):
            # On Windows, event.delta is a multiple of 120
            self.canvas.yview_scroll(-int(event.delta / 120), "units")

        def _bind(_event=None):
            self.canvas.bind_all("<MouseWheel>", _on_mousewheel)

        def _unbind(_event=None):
            self.canvas.unbind_all("<MouseWheel>")

        self.interior.bind("<Enter>", _bind)
        self.interior.bind("<Leave>", _unbind)


class TranslatorGUI:
    """LongMarkdown Translator GUI Main Window"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("长MD文本翻译器 - LongMarkdown Translator")
        self.root.geometry("1200x800")
        self.root.minsize(1000, 600)
        
        # Set icon (if exists)
        try:
            # self.root.iconbitmap("icon.ico")  # Can add icon file
            pass
        except:
            pass
        
        # Initialize configuration setting
        self.config_setting = ConfigSetting()
        self.current_config = {}
        
        # Log queue for thread communication between GUI and background thread
        self.log_queue = queue.Queue()
        
        # Translation thread control
        self.translation_thread = None
        self.is_translating = False
        
        # Set up logging system
        self.setup_logging()
        
        # Create GUI interface components
        self.create_widgets()
        
        # Load configuration from file
        self.load_config()
        
        # Start log update timer to display log messages in GUI
        self.update_log_display()
    
    def setup_logging(self):
        """Set up logging system for both GUI and background thread"""
        # Create root logger
        self.logger = logging.getLogger()
        self.logger.setLevel(logging.INFO)
        
        # Clear existing handlers to avoid duplicate logging
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
        
        # Create queue handler to put log messages into queue
        queue_handler = QueueHandler(self.log_queue)
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        queue_handler.setFormatter(formatter)
        self.logger.addHandler(queue_handler)
    
    def create_widgets(self):
        """Create GUI components for parameter setting and log display"""
        # Main frame
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Left parameter setting area
        self.create_left_panel(main_frame)
        
        # Right log display area
        self.create_right_panel(main_frame)
    
    def create_left_panel(self, parent):
        """Create left parameter setting panel with vertical scrolling"""
        # Container with fixed width to host the scrollable area
        left_container = ttk.Frame(parent)
        left_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 5))
        left_container.configure(width=500)
        # Prevent automatic shrinking to fit children so width stays effective
        left_container.pack_propagate(False)

        # Scrollable area
        scrollable = ScrollableFrame(left_container)
        scrollable.pack(fill=tk.BOTH, expand=True)

        # Actual settings frame inside the scrollable area
        left_frame = ttk.LabelFrame(scrollable.interior, text="参数设置", padding=10)
        left_frame.pack(fill=tk.BOTH, expand=True)

        # File path setting
        self.create_file_path_section(left_frame)

        # Language setting
        self.create_language_section(left_frame)

        # Model and API setting
        self.create_model_section(left_frame)

        # Prompt setting
        self.create_prompt_section(left_frame)

        # Control buttons
        self.create_control_buttons(left_frame)
    
    def create_file_path_section(self, parent):
        """Create file path setting area"""
        # File path frame
        file_frame = ttk.LabelFrame(parent, text="文件路径", padding=5)
        file_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Input file path
        ttk.Label(file_frame, text="输入文件/目录:").pack(anchor=tk.W)
        input_frame = ttk.Frame(file_frame)
        input_frame.pack(fill=tk.X, pady=(2, 5))
        
        self.input_path_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.input_path_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(input_frame, text="选文件", width=8, command=self.select_input_file).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(input_frame, text="选目录", width=8, command=self.select_input_dir).pack(side=tk.RIGHT, padx=(5, 5))
        
        # Output file path
        ttk.Label(file_frame, text="输出目录:").pack(anchor=tk.W)
        output_frame = ttk.Frame(file_frame)
        output_frame.pack(fill=tk.X, pady=(2, 0))
        
        self.output_path_var = tk.StringVar()
        # Set default display to project root / "history"
        try:
            project_root = Path(__file__).resolve().parents[1]
            default_history = project_root / "history"
            self.output_path_var.set(str(default_history))
        except Exception:
            # Fallback silently if any error, keep empty
            pass
        ttk.Entry(output_frame, textvariable=self.output_path_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(output_frame, text="浏览", width=8,
                  command=self.browse_output_path).pack(side=tk.RIGHT, padx=(5, 0))
    
    def create_language_section(self, parent):
        """Create language setting area"""
        lang_frame = ttk.LabelFrame(parent, text="语言设置", padding=5)
        lang_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Create two column layout
        lang_grid = ttk.Frame(lang_frame)
        lang_grid.pack(fill=tk.X)
        
        # Source language
        ttk.Label(lang_grid, text="源语言:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.source_lang_var = tk.StringVar()
        source_combo = ttk.Combobox(lang_grid, textvariable=self.source_lang_var, width=15)
        source_combo['values'] = ('English', 'Chinese', 'French', 'German', 'Japanese', 'Spanish')
        source_combo.grid(row=0, column=1, sticky=tk.W)
        
        # Target language
        ttk.Label(lang_grid, text="目标语言:").grid(row=1, column=0, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        self.target_lang_var = tk.StringVar()
        target_combo = ttk.Combobox(lang_grid, textvariable=self.target_lang_var, width=15)
        target_combo['values'] = ('Chinese', 'English', 'French', 'German', 'Japanese', 'Spanish')
        target_combo.grid(row=1, column=1, sticky=tk.W, pady=(5, 0))
    
    def create_model_section(self, parent):
        """Create model and API setting area"""
        model_frame = ttk.LabelFrame(parent, text="模型设置", padding=5)
        model_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Model selection
        ttk.Label(model_frame, text="选择模型:").pack(anchor=tk.W)
        self.model_var = tk.StringVar()
        model_combo = ttk.Combobox(model_frame, textvariable=self.model_var, width=20)
        model_combo['values'] = ('QwenMT', 'DeepSeek')
        model_combo.pack(fill=tk.X, pady=(2, 10))
        model_combo.bind('<<ComboboxSelected>>', self.on_model_changed)
        
        # API key setting
        api_frame = ttk.LabelFrame(model_frame, text="API密钥", padding=5)
        api_frame.pack(fill=tk.X, pady=(0, 5))
        
        # Qwen API key
        ttk.Label(api_frame, text="Qwen API Key:").pack(anchor=tk.W)
        self.qwen_key_var = tk.StringVar()
        qwen_entry = ttk.Entry(api_frame, textvariable=self.qwen_key_var, show="*")
        qwen_entry.pack(fill=tk.X, pady=(2, 5))
        
        # DeepSeek API key
        ttk.Label(api_frame, text="DeepSeek API Key:").pack(anchor=tk.W)
        self.deepseek_key_var = tk.StringVar()
        deepseek_entry = ttk.Entry(api_frame, textvariable=self.deepseek_key_var, show="*")
        deepseek_entry.pack(fill=tk.X, pady=(2, 0))

        # Save mode for API keys
        save_mode_frame = ttk.Frame(api_frame)
        save_mode_frame.pack(fill=tk.X, pady=(8, 0))

        ttk.Label(save_mode_frame, text="密钥保存方式:").pack(anchor=tk.W)
        self.save_mode_var = tk.StringVar(value="session")
        radio_frame = ttk.Frame(save_mode_frame)
        radio_frame.pack(fill=tk.X, pady=(2, 0))

        ttk.Radiobutton(radio_frame, text="仅本次会话", value="session", variable=self.save_mode_var).pack(side=tk.LEFT)
        ttk.Radiobutton(radio_frame, text="写入环境变量(.env)", value="env", variable=self.save_mode_var).pack(side=tk.LEFT, padx=(10, 0))
    
    def create_prompt_section(self, parent):
        """Create prompt setting area"""
        prompt_frame = ttk.LabelFrame(parent, text="提示词设置", padding=5)
        prompt_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        ttk.Label(prompt_frame, text="当前模型提示词:").pack(anchor=tk.W)
        
        # Prompt text box
        self.prompt_text = scrolledtext.ScrolledText(
            prompt_frame, 
            height=8, 
            wrap=tk.WORD,
            font=('Consolas', 9)
        )
        self.prompt_text.pack(fill=tk.BOTH, expand=True, pady=(2, 0))
    
    def create_control_buttons(self, parent):
        """Create control buttons"""
        button_frame = ttk.Frame(parent)
        button_frame.pack(fill=tk.X, pady=(5, 0))
        
        # Save configuration button
        self.save_config_btn = ttk.Button(
            button_frame, 
            text="保存配置", 
            command=self.save_config
        )
        self.save_config_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Translate button
        self.translate_btn = ttk.Button(
            button_frame, 
            text="开始翻译", 
            command=self.start_translation
        )
        self.translate_btn.pack(side=tk.RIGHT)

        # Stop button
        self.stop_btn = ttk.Button(
            button_frame,
            text="停止翻译",
            command=self.stop_translation,
            state=tk.DISABLED,
        )
        self.stop_btn.pack(side=tk.RIGHT, padx=(10, 10))
    
    def create_right_panel(self, parent):
        """Create right log display panel"""
        # Right frame
        right_frame = ttk.LabelFrame(parent, text="日志输出", padding=10)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        # Log display area
        self.log_text = scrolledtext.ScrolledText(
            right_frame,
            wrap=tk.WORD,
            font=('Consolas', 9),
            state=tk.DISABLED
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Clear log button
        clear_btn = ttk.Button(right_frame, text="清除日志", command=self.clear_log)
        clear_btn.pack(anchor=tk.E, pady=(5, 0))
    
    def select_input_file(self):
        """Select input file"""
        file_path = filedialog.askopenfilename(
            title="选择Markdown文件",
            filetypes=[("Markdown files", "*.md"), ("All files", "*.*")]
        )
        if file_path:
            self.input_path_var.set(file_path)

    def select_input_dir(self):
        """Select input directory"""
        dir_path = filedialog.askdirectory(title="选择输入目录")
        if dir_path:
            self.input_path_var.set(dir_path)
    
    def browse_output_path(self):
        """Browse output directory"""
        dir_path = filedialog.askdirectory(title="选择输出目录")
        if dir_path:
            self.output_path_var.set(dir_path)
    
    def on_model_changed(self, event=None):
        """Callback when model selection changes"""
        model = self.model_var.get()
        if model:
            # Get and display the prompt for the corresponding model
            try:
                prompt = AIConfig.get_prompt(model)
                self.prompt_text.delete(1.0, tk.END)
                if prompt:
                    self.prompt_text.insert(1.0, prompt)
                else:
                    self.prompt_text.insert(1.0, "")
            except Exception as e:
                self.log_message(f"获取提示词失败: {e}", "ERROR")
    
    def load_config(self):
        """Load settings from configuration file"""
        try:
            self.current_config = self.config_setting.read_config()
            
            # Do not load API keys from config.json anymore. Prefer environment variables.
            # Keep inputs empty while logging presence of env-based keys.
            import os
            qwen_env = os.getenv("DASHSCOPE_API_KEY")
            deepseek_env = os.getenv("DEEPSEEK_API_KEY")
            self.qwen_key_var.set("")
            self.deepseek_key_var.set("")
            if qwen_env:
                self.log_message("检测到环境变量中的 Qwen API Key", "INFO")
            if deepseek_env:
                self.log_message("检测到环境变量中的 DeepSeek API Key", "INFO")
            
            # Load model selection
            selected_model = self.current_config.get("SELECTED_MODEL", "")
            self.model_var.set(selected_model)
            
            # Load language settings
            self.source_lang_var.set(self.current_config.get("SourceLanguage", "English"))
            self.target_lang_var.set(self.current_config.get("TargetLanguage", "Chinese"))
            
            # Load prompt
            self.on_model_changed()
            
            self.log_message("配置加载成功", "INFO")
            
        except Exception as e:
            self.log_message(f"配置加载失败: {e}", "ERROR")
            messagebox.showerror("错误", f"配置加载失败: {e}")
    
    def save_config(self):
        """Save configuration to file"""
        try:
            # Collect settings from GUI
            settings = {
                # Keys are handled via env/session and are not persisted to config.json
                "selected_model": self.model_var.get(),
                "source_language": self.source_lang_var.get(),
                "target_language": self.target_lang_var.get(),
                "prompts": {
                    self.model_var.get(): self.prompt_text.get(1.0, tk.END).strip()
                } if self.model_var.get() else {}
            }
            
            # Verify necessary settings
            if not settings["target_language"]:
                messagebox.showerror("错误", "目标语言不能为空")
                return
            
            if not settings["selected_model"]:
                messagebox.showerror("错误", "请选择一个模型")
                return
            
            # Update non-secret configuration
            update_config_from_gui(settings)

            # Handle API keys according to selected save mode
            qwen_key = self.qwen_key_var.get().strip()
            deepseek_key = self.deepseek_key_var.get().strip()
            mode = self.save_mode_var.get()

            # If user provided keys, apply according to mode
            if qwen_key or deepseek_key:
                if mode == "session":
                    set_session_keys(qwen_key if qwen_key else None, deepseek_key if deepseek_key else None)
                    self.log_message("API密钥已设置到当前会话", "INFO")
                elif mode == "env":
                    try:
                        path_written = write_env_keys(qwen_key if qwen_key else None, deepseek_key if deepseek_key else None)
                        # Also set for current session immediately
                        set_session_keys(qwen_key if qwen_key else None, deepseek_key if deepseek_key else None)
                        self.log_message(f"API密钥已写入 .env: {path_written}", "INFO")
                    except Exception as e:
                        self.log_message(f"写入 .env 失败: {e}", "ERROR")
                        messagebox.showerror("错误", f"写入 .env 失败: {e}")
                        return

            self.log_message("配置保存成功", "INFO")
            messagebox.showinfo("成功", "配置保存成功")
            
        except Exception as e:
            self.log_message(f"配置保存失败: {e}", "ERROR")
            messagebox.showerror("错误", f"配置保存失败: {e}")
    
    def start_translation(self):
        """Start translation"""
        # Verify input
        input_path = self.input_path_var.get().strip()
        output_path = self.output_path_var.get().strip()
        
        if not input_path:
            messagebox.showerror("错误", "请选择输入文件或目录")
            return
        
        # If output path is empty, fallback to default history dir under project root
        if not output_path:
            project_root = Path(__file__).resolve().parents[1]
            default_history = project_root / "history"
            try:
                default_history.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                messagebox.showerror("错误", f"创建默认输出目录失败: {e}")
                return
            output_path = str(default_history)
            self.output_path_var.set(output_path)
        
        if not Path(input_path).exists():
            messagebox.showerror("错误", "输入文件或目录不存在")
            return
        
        # Save configuration first
        self.save_config()
        
        # Set UI state
        self.is_translating = True
        self.translate_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        # Clear previous interrupt, if any
        clear_interrupt()
        
        # Start translation thread
        self.translation_thread = threading.Thread(
            target=self.run_translation,
            args=(input_path, output_path),
            daemon=True
        )
        self.translation_thread.start()
        
        self.log_message("翻译任务已启动", "INFO")
    
    def run_translation(self, input_path: str, output_path: str):
        """Run translation in background thread"""
        try:
            self.log_message(f"开始翻译: {input_path} -> {output_path}", "INFO")
            translate_markdown(input_path, output_path)
            
            if self.is_translating:  # Check if stopped by user
                self.log_message("翻译完成!", "INFO")
                # Show completion message in main thread
                self.root.after(0, lambda: messagebox.showinfo("成功", "翻译完成!"))
            
        except (ConfigError, WorkspaceInitError, MarkdownIOError, ResultBlockWriteError) as e:
            self.log_message(f"翻译失败: {e}", "ERROR")
            self.root.after(0, lambda: messagebox.showerror("翻译失败", str(e)))
            
        except Exception as e:
            self.log_message(f"未知错误: {e}", "ERROR")
            self.log_message(f"详细错误信息: {traceback.format_exc()}", "DEBUG")
            self.root.after(0, lambda: messagebox.showerror("未知错误", f"翻译过程中发生错误: {e}"))
            
        finally:
            # Restore UI state
            self.is_translating = False
            self.root.after(0, self.translation_finished)
    
    def translation_finished(self):
        """Restore UI state after translation finished"""
        self.translate_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)

    def stop_translation(self):
        """User-initiated graceful stop of translation"""
        if not self.is_translating:
            return
        self.log_message("收到停止指令，正在尝试安全中断……", "INFO")
        request_interrupt()
    
    def log_message(self, message: str, level: str = "INFO"):
        """Add log message to queue"""
        timestamp = time.strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {level}: {message}"
        self.log_queue.put(formatted_message)
    
    def update_log_display(self):
        """Update log display"""
        try:
            while True:
                message = self.log_queue.get_nowait()
                self.log_text.config(state=tk.NORMAL)
                self.log_text.insert(tk.END, message + "\n")
                self.log_text.see(tk.END)
                self.log_text.config(state=tk.DISABLED)
        except queue.Empty:
            pass
        
        # Continue updating periodically
        self.root.after(100, self.update_log_display)
    
    def clear_log(self):
        """Clear log display"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def run(self):
        """Start GUI application"""
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.log_message("应用被用户中断", "INFO")
        except Exception as e:
            self.log_message(f"应用运行错误: {e}", "ERROR")


def main():
    """Main function to start GUI application"""
    app = TranslatorGUI()
    app.run()


if __name__ == "__main__":
    main()
