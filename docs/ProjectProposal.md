

# 翻译流程与翻译完成后项目结构

## 阶段1：创建文件结构
1. 创建 Translation/ 目录。
2. 在 Translation/ 下创建 images/、blocks/、original.md、translation_zh.md。

## 阶段2：文档预处理
1. 文件导入：导入 .md 文件，并写入 original.md。
2. Markdown 内容预分块：将 Markdown 文档中两个一级标题之间的内容作为一块（称为内容块：context block）,内容块名为一级标题的名字；若该 Markdown 文档没有一级标题，则将整个文档作为一个内容块，文件名为 Temp_MarkdownName。
3. 智能分块：基于 Token 数量（小于等于 MAX_Tokens）和 Markdown 结构分割文档（详见“翻译块拆分原则”），将内容块继续细分为翻译块（translation chunk）（翻译块内容直接输入 AI 翻译）。

## 阶段3：AI翻译
1. 生成翻译提示：为每个内容块生成专用的翻译指令。
2. 序列化翻译：逐个翻译块（翻译块：translation chunk）翻译，超时保护（300 秒/块）；为每个内容块创建对应的 Temp_Title_1_name.json 文件，并将原文与翻译结果写入该文件；若翻译报错，则将错误信息写入 Error 字段。具体 JSON 文件结构见“翻译完成后项目结构”中的例子。
3. 如果翻译块是图片段落，则：
    * 如果是网络图片（链接以http开头），则下载到Translation/images文件夹中；
    * 如果是本地文件，则复制到Translation/images文件夹中；
    * 下载和复制的图片都命名为Title_1_name_fig_1.png、Title_1_name_fig_2.png、...、Title_2_name_fig_1.png、Title_2_name_fig_2.png、...、Title_n_name_fig_1.png、Title_n_name_fig_2.png、...；
    * 图片段落的TranslationContent中的图片链接替换为Translation/images文件夹中的图片链接；
4. 结果合并：将翻译结果按顺序重新组装成完整文档，写入 translation_zh.md；对于报错的部分，回退为原文。

## 翻译完成后项目结构
Translation_MarkdownName_UniqueSuffix/                 
├── images/                  # 提取图片目录 
│   └── example.png          # 提取图片
├── blocks/                  # 内容块目录
│   └── Title_1_name.json    # 内容块，以1级标题为拆分标志，内容块以json格式存储，一个内容块json里面包含多个翻译块原文及其翻译内容（translation chunk）
│   └── Title_2_name.json    
│   └── ...
│   └── Title_n_name.json    
├── MarkdownName_original.md              # 原始文档
└── MarkdownName_translation_LanguageCode.md        # 翻译后的文档（根据翻译目标语言的不同，_LanguageCode 后缀不同）

Title_1_name.json 例子：
```json
{
    "TranslationBlock1": 
    {
        "OriginalContent": "OriginalContent",
        "TranslationContent": "TranslationContent"
    },
    "TranslationBlock2": 
    {
        "OriginalContent": "OriginalContent",
        "TranslationContent": "TranslationContent"
    },
    "TranslationBlock3": 
    {
        "OriginalContent": "OriginalContent",
        "Error": "ErrorContent"                         
    },
    ...
    "TranslationBlockn": 
    {
        "OriginalContent": "OriginalContent",
        "TranslationContent": "TranslationContent"
    }
}
```

## 翻译块拆分原则
1. 同时满足以下两个条件：
    - 每个翻译块（translation chunk）的 Token 数量小于等于 MAX_Tokens；
    - 每个翻译块的内容包含一个完整的 Markdown 结构（包括段落、列表、代码块等）。
    - 如果一个段落的Token数量大于MAX_Tokens，则将该段落继续细分为多个文本段，每个文本段由若干个完整句子组成且每个文本段的Token数量小于等于MAX_Tokens。
2. 如果一个翻译块的内容无法满足上述两个条件，则将该翻译块继续细分为多个翻译块，直到满足上述两个条件为止。
3. 如果遇到图片段落（即 Markdown 中包含“\!\[\](图片链接)”），则将该图片段落和其下一个段落（通常为图片描述）作为一个翻译块（translation chunk）。
    - 如果图片段落中没有文字，则将该图片段落作为一个翻译块（实际不翻译）。
    - 如果图片段落中有文字，则将“\!\[\](图片链接)”之后的文字作为一个独立翻译块（translation chunk）。

# 可设置Config参数

## 文件参数
1. 输入文件路径
2. 导出文件路径


## AI翻译相关参数
1. API_KEYS(默认从环境变量中获取)
2. MAX_Tokens(Default) = 1536
3. api并行数(Default) = 10

# 附录

## QwenMT Domains Prompt
以下是一些常见的Domains Prompt，可以根据需要选择使用。
### Quantum Mechanics
```
    "domains": "This is a paragraph about quantum mechanics. In the translation process, please take care to maintain the accuracy of the scientific terminology and to preserve as much as possible the professionalism and style of the original text."
```
