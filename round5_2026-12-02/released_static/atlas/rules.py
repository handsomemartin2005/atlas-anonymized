"""Rule dictionaries used by the Atlas replication scripts.

The dictionaries correspond to the paper workflow:
- repository-level LLM evidence extraction
- component normalization
- load-mode, supplier, and function inference
- plaintext credential screening
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Pattern


IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    "venv",
    ".venv",
    "env",
    ".env",
    "dist",
    "build",
    "target",
    ".tox",
    ".cache",
}

TEXT_EXTENSIONS = {
    ".py",
    ".ipynb",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".kt",
    ".go",
    ".rs",
    ".rb",
    ".php",
    ".cs",
    ".c",
    ".cc",
    ".cpp",
    ".cxx",
    ".h",
    ".hpp",
    ".m",
    ".mm",
    ".swift",
    ".scala",
    ".sh",
    ".ps1",
    ".bat",
    ".cmd",
    ".md",
    ".rst",
    ".txt",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".xml",
    ".gradle",
    ".properties",
}

DEPENDENCY_FILES = {
    "requirements.txt",
    "pyproject.toml",
    "poetry.lock",
    "pipfile",
    "pipfile.lock",
    "environment.yml",
    "environment.yaml",
    "setup.py",
    "setup.cfg",
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "go.mod",
    "cargo.toml",
    "gemfile",
    "composer.json",
    "dockerfile",
    "docker-compose.yml",
    "compose.yml",
}

CONFIG_EXTENSIONS = {".yaml", ".yml", ".toml", ".ini", ".cfg", ".json", ".env", ".properties"}

LLM_KEYWORDS = [
    "gpt",
    "chatgpt",
    "llm",
    "rag",
    "prompt",
    "agent",
    "inference",
    "openai",
    "anthropic",
    "mistral",
    "vertex ai",
    "gemini",
    "bedrock",
    "deepseek",
    "ollama",
    "langchain",
    "llama-index",
    "llama index",
    "haystack",
    "llama",
    "qwen",
    "phi",
    "mixtral",
    "yi",
    "rwkv",
]

EXCLUSION_KEYWORDS = [
    "eslint",
    "gpt partition table",
    "graphics pipeline",
    "llmnr",
]


@dataclass(frozen=True)
class RuleGroup:
    name: str
    patterns: tuple[str, ...]

    def compile(self) -> tuple[Pattern[str], ...]:
        return tuple(re.compile(pattern, re.IGNORECASE) for pattern in self.patterns)


COMPONENT_RULES = [
    RuleGroup("openai", (r"\bopenai\b", r"\bgpt-?[345o]?\b", r"api\.openai\.com", r"azure[_ -]?openai")),
    RuleGroup("anthropic", (r"\banthropic\b", r"\bclaude\b", r"api\.anthropic\.com")),
    RuleGroup("google_gemini", (r"\bgemini\b", r"generativelanguage\.googleapis\.com", r"vertex ai")),
    RuleGroup("amazon_bedrock", (r"\bbedrock\b", r"bedrock-runtime\.[^/]+\.amazonaws\.com")),
    RuleGroup("mistral", (r"\bmistral\b", r"api\.mistral\.ai")),
    RuleGroup("cohere", (r"\bcohere\b", r"cohere\.Client")),
    RuleGroup("deepseek", (r"\bdeepseek\b", r"api\.deepseek\.com")),
    RuleGroup("perplexity", (r"\bperplexity\b", r"api\.perplexity\.ai", r"\bpplx\b")),
    RuleGroup("ollama", (r"\bollama\b", r"OLLAMA_BASE_URL")),
    RuleGroup("langchain", (r"\blangchain\b",)),
    RuleGroup("llama_index", (r"\bllama[-_ ]index\b",)),
    RuleGroup("haystack", (r"\bhaystack\b",)),
    RuleGroup("transformers", (r"\btransformers\b", r"from_pretrained\(")),
    RuleGroup("vllm", (r"\bvllm\b",)),
    RuleGroup("llama_cpp", (r"llama\.cpp", r"\bgguf\b", r"\bggml\b")),
]

LOAD_MODE_RULES = [
    RuleGroup(
        "cloud_api",
        (
            r"OPENAI_API_KEY",
            r"ANTHROPIC_API_KEY",
            r"GOOGLE_API_KEY",
            r"GEMINI_API_KEY",
            r"DEEPSEEK_API_KEY",
            r"MISTRAL_API_KEY",
            r"COHERE_API_KEY",
            r"BEDROCK",
            r"api\.openai\.com",
            r"api\.anthropic\.com",
            r"generativelanguage\.googleapis\.com",
            r"bedrock-runtime\.",
            r"api\.deepseek\.com",
            r"openrouter\.ai",
        ),
    ),
    RuleGroup(
        "separate_model_runtime",
        (
            r"\bollama\b",
            r"OLLAMA_BASE_URL",
            r"\bvllm\b",
            r"text-generation-inference",
            r"\btgi\b",
            r"llama\.cpp",
            r"\bgguf\b",
            r"from_pretrained\(",
            r"local_files_only",
            r"torch\.load\(",
            r"\bsafetensors\b",
            r"\bonnxruntime\b",
            r"tensorrt",
            r"\bcuda\b",
        ),
    ),
    RuleGroup(
        "bundled_model_runtime",
        (
            r"bundled model",
            r"bundled weights",
            r"weights included",
            r"ships with weights",
            r"included checkpoint",
            r"\.safetensors\b",
            r"\.gguf\b",
            r"\.onnx\b",
            r"\.tflite\b",
        ),
    ),
    RuleGroup(
        "configurable_backend",
        (
            r"MODEL_PROVIDER",
            r"LLM_PROVIDER",
            r"--provider",
            r"--backend",
            r"provider registry",
            r"backend registry",
            r"OPENAI_BASE_URL",
            r"OLLAMA_BASE_URL",
            r"compatible endpoint",
            r"selectable backend",
            r"configurable provider",
        ),
    ),
]

SUPPLIER_RULES = [
    RuleGroup("openai", (r"OPENAI_API_KEY", r"AZURE_OPENAI_(KEY|ENDPOINT)", r"api\.openai\.com", r"\bimport\s+openai\b")),
    RuleGroup("anthropic", (r"ANTHROPIC_API_KEY", r"api\.anthropic\.com", r"\bimport\s+anthropic\b")),
    RuleGroup("google_gemini", (r"(GOOGLE_API_KEY|GEMINI_API_KEY)", r"generativelanguage\.googleapis\.com", r"google\.generativeai")),
    RuleGroup("amazon_bedrock", (r"BEDROCK", r"bedrock-runtime\.", r"boto3\.client\(['\"]bedrock")),
    RuleGroup("mistral", (r"MISTRAL_API_KEY", r"api\.mistral\.ai")),
    RuleGroup("cohere", (r"COHERE_API_KEY", r"\bimport\s+cohere\b", r"cohere\.Client")),
    RuleGroup("deepseek", (r"DEEPSEEK_API_KEY", r"api\.deepseek\.com")),
    RuleGroup("perplexity", (r"PPLX_API_KEY", r"api\.perplexity\.ai")),
]

FUNCTION_RULES = [
    RuleGroup("text_generation", (r"chatbot", r"chat[-_ ]?(gpt|bot)", r"\bllm\b", r"text[-_ ]?generation", r"completion", r"prompt[-_ ]?engine")),
    RuleGroup("retrieval_and_embedding", (r"embedding", r"sentence[-_ ]?transformers?", r"\bfaiss\b", r"\bchroma\b", r"\bmilvus\b", r"\bpgvector\b", r"semantic[-_ ]?search", r"vector[-_ ]?(db|store)", r"\brag\b")),
    RuleGroup("document_parsing_ocr_tables", (r"\bocr\b", r"paddleocr", r"tesseract", r"doc(layout|parser)", r"table( ?(extraction|recognition|structure))", r"pdf( ?(parser|extract|miner|plumber))", r"unstructured", r"docling")),
    RuleGroup("image_recognition_detection", (r"image (classification|recognition|tagging)", r"object[-_ ]?detection", r"\byolo", r"ultralytics", r"mmdetection", r"segmentation", r"detectron2")),
    RuleGroup("image_generation_editing", (r"stable[-_ ]diffusion", r"diffusers", r"\bsdxl\b", r"inpaint(ing)?", r"controlnet", r"img2img", r"text2img", r"latent diffusion")),
    RuleGroup("video_analysis_enhancement", (r"video (super[-_ ]?resolution|sr)", r"frame interpolation", r"scene detection", r"action recognition", r"video caption", r"video summar(y|ization)")),
    RuleGroup("speech_recognition_asr", (r"whisper(\.cpp)?", r"\basr\b", r"automatic speech recognition", r"\bvad\b", r"speaker (diarization|verification)")),
    RuleGroup("speech_synthesis_tts", (r"\btts\b", r"text[-_ ]to[-_ ]speech", r"coqui[-_ ]tts", r"\bvits\b", r"\bxtts\b", r"\brvc\b")),
    RuleGroup("audio_enhancement", (r"denoise|noise reduction", r"audio (enhancement|separation|source)", r"beamforming", r"dereverberation", r"\bdemucs\b")),
    RuleGroup("translation_summarization_extraction", (r"translation", r"translate", r"summar(y|ization)", r"qa( ?system)?", r"information extraction", r"\bner\b", r"relation extraction")),
    RuleGroup("safety_moderation_filtering", (r"content (safety|moderation|filter)", r"red[-_ ]teaming", r"jailbreak detection", r"toxicity", r"\bnsfw\b")),
    RuleGroup("agent_automation_tool_use", (r"\bagent(?!ic)\b", r"tool[-_ ]use", r"function call", r"action graph", r"workflow", r"planner", r"autonomous", r"\bautogen\b", r"crew(ai)?")),
    RuleGroup("training_finetuning_distillation", (r"finetune|fine[-_ ]tuning", r"\bsft\b", r"\bdpo\b", r"\bppo\b", r"\bqlora\b", r"distill(ation)?", r"\brlhf\b", r"pretrain")),
    RuleGroup("inference_serving_acceleration", (r"\bvllm\b", r"text[-_ ]generation[-_ ]inference", r"tensor(rt)?", r"\bonnxruntime\b", r"gguf|llama\.cpp", r"quant(ization|ized|ize)", r"serv(er|ing)", r"throughput|latenc(y|ies)")),
    RuleGroup("web_crawling_cleaning", (r"crawler|scraper", r"playwright|selenium", r"markdown output|result\.markdown", r"\btrafilatura\b", r"extraction pipeline")),
    RuleGroup("network_traffic_log_analysis", (r"pcap|wireshark|netflow|zeek|suricata", r"traffic (analysis|anomaly)", r"\bids\b|\bips\b", r"packet (parse|inspect)", r"log (ingestion|parsing|analy(sis|tics))")),
    RuleGroup("recommendation_search_ranking", (r"recommender|recommendation", r"ranking", r"\bctr\b|\bcvr\b", r"search engine", r"\bbm25\b", r"elasticsearch|opensearch")),
]

SECRET_PATTERNS = [
    RuleGroup("openai_key", (r"\bsk-[A-Za-z0-9_-]{20,}",)),
    RuleGroup("anthropic_key", (r"\bsk-ant-[A-Za-z0-9_-]{20,}",)),
    RuleGroup("google_api_key", (r"\bAIza[0-9A-Za-z_-]{20,}",)),
    RuleGroup("aws_access_key", (r"\bAKIA[0-9A-Z]{16}\b",)),
    RuleGroup("github_token", (r"\bgh[pousr]_[A-Za-z0-9_]{30,}\b",)),
]

PLACEHOLDER_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"your[_ -]?api[_ -]?key",
        r"<api[_ -]?key>",
        r"\{api[_ -]?key\}",
        r"dummy",
        r"example",
        r"placeholder",
        r"xxxx",
        r"test[_ -]?key",
    )
]
