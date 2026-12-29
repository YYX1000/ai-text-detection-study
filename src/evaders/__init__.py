"""S3 · 规避手段注册表（门禁 G3-1: 每种手段有操作定义与强度参数）"""
EVADERS = {}  # name -> callable(text, strength) -> rewritten_text
