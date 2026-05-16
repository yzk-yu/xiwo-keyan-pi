"""LLM 调用封装(支持多 Provider)

负责: 调用 DeepSeek / 通义千问 / Kimi API,统一接口
"""
import os
import json
from openai import OpenAI

# 全局 client 字典(按 provider 缓存)
_clients = {}

# Provider 配置
PROVIDER_CONFIG = {
    "deepseek": {
        "api_key_env": "DEEPSEEK_API_KEY",
        "base_url_env": "DEEPSEEK_BASE_URL",
        "default_base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
    },
    "qwen": {
        "api_key_env": "QWEN_API_KEY",
        "base_url_env": "QWEN_BASE_URL",
        "default_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "moonshot": {
        "api_key_env": "MOONSHOT_API_KEY",
        "base_url_env": "MOONSHOT_BASE_URL",
        "default_base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-32k",
    },
}


def get_client(provider: str = "deepseek") -> OpenAI:
    """获取或创建指定 provider 的 LLM client"""
    if provider not in _clients:
        if provider not in PROVIDER_CONFIG:
            raise ValueError(f"不支持的 provider: {provider}")
        
        cfg = PROVIDER_CONFIG[provider]
        api_key = os.getenv(cfg["api_key_env"])
        base_url = os.getenv(cfg["base_url_env"], cfg["default_base_url"])
        
        if not api_key:
            raise RuntimeError(
                f"未找到 {cfg['api_key_env']}。请检查 .env 文件。"
            )
        
        _clients[provider] = OpenAI(api_key=api_key, base_url=base_url)
    
    return _clients[provider]


def chat(prompt: str, system: str = None, json_mode: bool = False, 
         provider: str = "deepseek", model: str = None) -> str:
    """通用 LLM 调用
    
    参数:
        prompt: 用户输入
        system: 系统角色(可选)
        json_mode: 是否要求返回 JSON
        provider: 哪个厂商("deepseek"/"qwen"/"moonshot")
        model: 指定模型名(不指定用默认)
    """
    client = get_client(provider)
    
    if model is None:
        model = PROVIDER_CONFIG[provider]["model"]
    
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    
    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    
    response = client.chat.completions.create(**kwargs)
    return response.choices[0].message.content


def chat_json(prompt: str, system: str = None, 
              provider: str = "deepseek", model: str = None) -> dict:
    """要求 AI 返回 JSON 格式,并自动解析成字典"""
    result = chat(prompt, system, json_mode=True, provider=provider, model=model)
    return json.loads(result)


# 命令行测试
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    print("=" * 50)
    print("测试 3 个 Provider 是否都能调通")
    print("=" * 50)
    
    for provider in ["deepseek", "qwen", "moonshot"]:
        print()
        print(f"--- 测试 {provider} ---")
        try:
            response = chat(
                "请用一句话(20字以内)介绍自己。", 
                provider=provider
            )
            print(f"OK {provider}: {response}")
        except Exception as e:
            print(f"FAIL {provider}: {e}")
