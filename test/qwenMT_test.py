import os
from openai import OpenAI

# 读取Markdown文件
with open("test/testmarkdwon/15_small.md", "r", encoding="utf-8") as file:
    markdown_content = file.read()

client = OpenAI(
    # 若没有配置环境变量，请用阿里云百炼API Key将下行替换为：api_key="sk-xxx",
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)
messages = [
    {
        "role": "user",
        "content": markdown_content
    }
]

# --- 使用 domains 参数 (您的原始代码) ---
print("--- [使用 domains] 的翻译结果 ---")
translation_options_with_domains = {
    "source_lang": "English",
    "target_lang": "Chinese",
    "domains": "This is a paragraph about quantum mechanics. In the translation process, please take care to maintain the accuracy of the scientific terminology and to preserve as much as possible the professionalism and style of the original text."
}

completion_with_domains = client.chat.completions.create(
    model="qwen-mt-plus",
    messages=messages,
    extra_body={
        "translation_options": translation_options_with_domains
    }
)
print(completion_with_domains.choices[0].message.content)