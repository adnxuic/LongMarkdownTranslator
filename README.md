# Long Markdown Translator (LMT)｜长 Markdown 文本翻译器

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![OS](https://img.shields.io/badge/OS-Windows-informational)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

一个面向长篇 Markdown 文档的批量与结构化翻译工具，用AI魔改自 [co-op-translator](https://github.com/Azure/co-op-translator)。
本项目支持按一级标题自动分块、基于 Token 智能再分块、图片自动处理与链接重写、逐块翻译超时保护与错误回退，并将结果按原文结构合并输出。

> [!IMPORTANT]
>
> 本项目主要针对 [MinerU OCR](https://github.com/opendatalab/MinerU) 输出的 Markdown 文档进行了专门优化，对此类文档的结构解析和翻译处理具有更好的兼容性和稳定性。

![GUI](./docs/imgs/GUI.png)

## 目录

- [✨ 主要特性](#-主要特性)
- [🚀 快速开始](#-快速开始)
- [📖 使用指南](#-使用指南)
- [🔬 翻译流程与产物](#-翻译流程与产物)
- [🛠️ 默认配置](#️-默认配置)
- [🏗️ 项目结构](#️-项目结构)
- [📄 许可证](#-许可证)

## ✨ 主要特性

- **GUI 一键使用**：提供图形界面，选择输入与输出后直接开始翻译。
- **结构化分块**：先按一级标题切分内容块，再基于 Token 与 Markdown 结构细分翻译块。
- **图片处理**：自动下载网络图片或复制本地图片到专属目录，并重写文内图片链接。
- **稳健执行**：逐块翻译，单块超时保护（默认 300s），错误块自动保留原文。
- **可扩展模型**： 支持 QwenMT、DeepSeek 的 AI 翻译，并可按模型配置提示词与密钥。
- **手动中断**：支持在 GUI 点击“停止翻译”或通过 API 触发中断，程序将自动保存已完成部分。

## 🚀 快速开始

### 环境要求
- Python 3.9+
- Windows

### 安装与启动 (Windows PowerShell)
```powershell
# 1. 克隆或下载本仓库，进入项目根目录
cd E:\PycharmProjects\PhysicsTranslator

# 2. 创建并激活虚拟环境
python -m venv .venv
. .\.venv\Scripts\Activate.ps1

# 3. 安装依赖
pip install -r requirements.txt

# 4. 启动 GUI
python .\main.py
```

## 📖 使用指南

1. **选择“输入文件/目录”**：可选单个 `.md` 文件或包含多个 `.md` 文件的目录。
2. **选择“输出目录”**：若留空将默认写入项目根目录下的 `history/` 目录，否则写入所选目录。
3. **选择“模型”**：目前支持 `QwenMT`、`DeepSeek`，并可在“提示词设置”里查看/编辑对应提示词。
4. **配置 API Key**：
   - **优先使用环境变量**：若已设置环境变量，则无需在 GUI 中填写。
   - **仅本次会话**：API Key 只在本次会话中有效。
   - **写入 .env**：将 API Key 保存到项目根目录的 `.env` 文件中，下次启动时自动读取。
5. **设置语言**：源语言可留空由 AI 自动识别，但目标语言必须填写。
6. **点击“开始翻译”**：右侧日志面板会实时输出过程日志与错误信息。
7. **点击“停止翻译”**：可随时中断翻译，程序将安全停止并保留已完成的结果。
8. **保存配置**：每次翻译前会自动保存配置；也可手动点击“保存配置”按钮仅保存当前设置。

## 🔬 翻译流程与产物

本项目遵循 `docs/ProjectProposal.md` 中定义的完整流程和规范。核心步骤如下：

- **阶段 1：创建文件结构**
  - 在输出目录下为每个输入文档创建独立的 `Translation_<MarkdownName>_<UniqueSuffix>/` 目录。
  - 目录中包含 `images/`、`blocks/`、原始 markdown 文件和翻译后 markdown 文件。

- **阶段 2：文档预处理**
  - 以一级标题为单位，将文档切分为“内容块”（context block）。
  - 基于 Token 上限与 Markdown 结构将内容块细分为多个“翻译块”（translation chunk）。

- **阶段 3：AI 翻译**
  - 逐个“翻译块”进行翻译，单块超时保护。
  - 每个“内容块”的翻译结果保存为一个对应的 `.json` 文件。
  - 自动处理图片段落，下载或复制图片并重写链接。

- **阶段 4：结果合并**
  - 将各块译文按原顺序合并为最终的翻译文档。
  - 对于翻译失败的块，将回退使用原文。

### 产物目录示例
```
Translation_<MarkdownName>_<UniqueSuffix>/
├── <MarkdownName>_original.md
├── <MarkdownName>_translation_<LanguageCode>.md
├── blocks/
│   ├── <Title_1_name>.json
│   └── ...
└── images/
    ├── <Title_1_name>_fig_1.png
    └── ...
```

`blocks/<Title>.json` 文件结构：
```json
{
  "TranslationBlock1": {"OriginalContent": "...", "TranslationContent": "..."},
  "TranslationBlock2": {"OriginalContent": "...", "Error": "..."}
}
```

## 🛠️ 默认配置

项目默认配置：
- **MAX_Tokens**：智能分块的 Token 上限，默认 `1536`。
- **并发度**：并行调用翻译 API 的数量，默认 `10`。
- **1分钟最多调用次数**：API 调用频率限制，默认 `60`。

## 🏗️ 项目结构
```
PhysicsTranslator/
├── config/                  # 配置文件
├── gui/                     # GUI 源码
├── src/                     # 核心逻辑
│   ├── core/
│   │   ├── translate.py     # 主翻译流程入口
│   │   ├── project/         # 项目与文件管理
│   │   └── llm/             # 大语言模型交互
│   └── utils/               # 工具函数
├── docs/                    # 文档
├── main.py                  # 应用入口 (启动 GUI)
├── requirements.txt
└── test/                    # 测试用例
```


## 📄 许可证

本项目采用 [MIT](https://opensource.org/licenses/MIT) 许可证。

