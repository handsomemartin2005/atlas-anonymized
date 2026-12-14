# Local Regex / Keyword Summary

Total rules/keywords: 411

## api_supplier_detection / `amazon_bedrock`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)BEDROCK(_API_KEY)?`
  - `(?i)https?://bedrock-runtime\.[^/]+\.amazonaws\.com\b`
  - `(?i)boto3\.client\(['\"]bedrock['\"]\)`

## api_supplier_detection / `anthropic`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)ANTHROPIC_API_KEY`
  - `(?i)https?://api\.anthropic\.com\b`
  - `(?i)\bimport\s+anthropic\b`

## api_supplier_detection / `cohere`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)COHERE_API_KEY`
  - `(?i)\bimport\s+cohere\b`
  - `(?i)cohere\.Client\(`

## api_supplier_detection / `deepseek`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)DEEPSEEK_API_KEY`
  - `(?i)https?://api\.deepseek\.com\b`

## api_supplier_detection / `google_gemini`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)(GOOGLE_API_KEY|GEMINI_API_KEY)`
  - `(?i)https?://generativelanguage\.googleapis\.com\b`
  - `(?i)\bimport\s+google\.generativeai\b`

## api_supplier_detection / `mistral`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)MISTRAL_API_KEY`
  - `(?i)https?://api\.mistral\.ai\b`

## api_supplier_detection / `openai`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)OPENAI_API_KEY`
  - `(?i)AZURE_OPENAI_(KEY|ENDPOINT)`
  - `(?i)https?://api\.openai\.com\b`
  - `(?i)https?://[^/]*\.openai\.azure\.com\b`
  - `(?i)\bfrom\s+openai\s+import\b`
  - `(?i)\bimport\s+openai\b`

## api_supplier_detection / `perplexity`
- Source: `benchmark/api.py`
- Kind: regex
- Note: M1 local regex over README, dependency/config files, and code snippets
- Patterns / keywords:
  - `(?i)PPLX_API_KEY`
  - `(?i)https?://api\.perplexity\.ai\b`

## binary_llm_identification / `contains_llm`
- Source: `benchmark/llm_binary.py`
- Kind: regex
- Note: M1 local regex over URL, repo name, and cached README
- Patterns / keywords:
  - `\bllm(s)?\b`
  - `\bgpt[-_ ]?\d*`
  - `\bchatgpt\b`
  - `\bopenai\b`
  - `\banthropic\b`
  - `\bclaude\b`
  - `\bgemini\b`
  - `\bdeepseek\b`
  - `\bqwen\b`
  - `\bllama\b`
  - `\bmistral\b`
  - `\blangchain\b`
  - `\bllama[-_ ]?index\b`
  - `\brag\b`
  - `\bprompt engineering\b`
  - `\bchatbot\b`
  - `\bagent(s)?\b`
  - `\btool[-_ ]?use\b`
  - `\bfunction calling\b`
  - `\btext generation\b`
  - `\btransformers?\.AutoModelForCausalLM\b`
  - `\bAutoModelForCausalLM\b`

## component_to_function_hint / `Agent/自动化/工具调用`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `langchain`

## component_to_function_hint / `图像生成/编辑`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `diffusers`
  - `stable-diffusion`

## component_to_function_hint / `图像识别/检测`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `ultralytics`
  - `mmdetection`

## component_to_function_hint / `对话/文本生成`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `openai`
  - `gpt-`

## component_to_function_hint / `推理服务/加速`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `onnxruntime`
  - `vllm`
  - `llama.cpp`

## component_to_function_hint / `检索/向量嵌入`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `llama-index`
  - `sentence-transformers`
  - `faiss`
  - `chroma`
  - `milvus`

## component_to_function_hint / `网页抓取/清洗`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `crawl4ai`

## component_to_function_hint / `语音合成/语音生成(TTS)`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `coqui-tts`

## component_to_function_hint / `语音识别(ASR)/说话人`
- Source: `tools/06_llm_review_functions.py`
- Kind: keyword
- Note: Component-to-function hint used in LLM prompt
- Patterns / keywords:
  - `whisper`

## function_labeling / `Agent/自动化/工具调用`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `\bagent(?!ic)\b`
  - `tool[-_ ]use`
  - `function call`
  - `action graph`
  - `workflow`
  - `planner`
  - `autonomous`
  - `\bautogen\b`
  - `crew(ai)?`

## function_labeling / `图像生成/编辑`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `stable[-_ ]diffusion`
  - `\bdiffusers\b`
  - `\bsdxl\b`
  - `inpaint(ing)?`
  - `\bcontrolnet\b`
  - `\blora\b`
  - `\bimg2img\b`
  - `\btext2img\b`
  - `latent diffusion`

## function_labeling / `图像识别/检测`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `image (classification|recognition|tagging)`
  - `object[-_ ]?detection`
  - `\byolo(v[345678x]?)?\b`
  - `\bultralytics\b`
  - `\bmmdetection\b`
  - `\bsegmentation\b`
  - `\bsam(?!ple)\b`
  - `\bdetectron2\b`
  - `\bopencv\b`

## function_labeling / `安全/审核/过滤`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `content (safety|moderation|filter)`
  - `red[-_ ]teaming`
  - `jailbreak detection`
  - `toxicity`
  - `\bnsfw\b`

## function_labeling / `对话/文本生成`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `chatbot`
  - `chat[-_ ]?(gpt|bot)`
  - `\bllm\b`
  - `text[-_ ]?generation`
  - `completion`
  - `instruct`
  - `prompt[-_ ]?engine`
  - `few[-_ ]?shot`
  - `\brag(?!e)\b`
  - `\bagent(?!ic)\b`
  - `copilot`

## function_labeling / `推理服务/加速`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `\bvllm\b`
  - `tgi|text[-_ ]generation[-_ ]inference`
  - `tensor(rt)?`
  - `\bonnxruntime\b`
  - `gguf|llama\.cpp`
  - `quant(ization|ized|ize)`
  - `serv(er|ing)`
  - `throughput|latenc(y|ies)`

## function_labeling / `推荐/搜索/排序`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `recommender|recommendation`
  - `ranking`
  - `\bctr\b|\bcvr\b`
  - `search engine`
  - `\bbm25\b`
  - `elasticsearch|opensearch`

## function_labeling / `文档解析/OCR/表格抽取`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `\bocr\b`
  - `\bpaddleocr\b`
  - `\btesseract\b`
  - `doc(layout|parser)`
  - `layout(parser|lm|analysis)`
  - `table( ?(extraction|recognition|structure))`
  - `pdf( ?(parser|extract|miner|plumber))`
  - `documents? (parsing|extraction)`
  - `\bunstructured\b`
  - `\bdocling\b`
  - `\btextract\b`
  - `\bmarkdownify\b`
  - `\breadability\b`

## function_labeling / `检索/向量嵌入`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `embedding`
  - `sentence[-_ ]?transformers?`
  - `\bfaiss\b`
  - `\bchroma\b`
  - `\bmilvus\b`
  - `\bpgvector\b`
  - `\bann(search)?\b`
  - `semantic[-_ ]?search`
  - `\bretrieval\b`
  - `vector[-_ ]?(db|store)`

## function_labeling / `网络流量分析/日志`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `pcap|wireshark|netflow|zeek|suricata`
  - `traffic (analysis|anomaly)`
  - `ids|ips`
  - `packet (parse|inspect)`
  - `log (ingestion|parsing|analy(sis|tics))`

## function_labeling / `网页抓取/清洗`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `crawler|scraper`
  - `playwright|selenium`
  - `\breadability\b`
  - `markdown output|result\.markdown`
  - `\btrafilatura\b`
  - `extraction pipeline`

## function_labeling / `翻译/摘要/信息抽取`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `translation`
  - `translate`
  - `summar(y|ization)`
  - `\bqa( ?system)?\b`
  - `information extraction`
  - `\bner(?!d)\b`
  - `relation extraction`

## function_labeling / `视频分析/增强`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `video (super[-_ ]?resolution|sr)`
  - `de(interlace|blur)`
  - `frame interpolation`
  - `\bvfi\b`
  - `scene detection`
  - `action recognition`
  - `video caption`
  - `video summar(y|ization)`

## function_labeling / `训练/微调/蒸馏`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `finetune|fine[-_ ]tuning`
  - `\bsft\b`
  - `\bdpo\b`
  - `\bppo\b`
  - `\blora\b`
  - `\bqlora\b`
  - `distill(ation)?`
  - `\brlhf\b`
  - `pretrain`

## function_labeling / `语音合成/语音生成(TTS)`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `\btts\b`
  - `text[-_ ]to[-_ ]speech`
  - `\bcoqui[-_ ]tts\b`
  - `\bvits\b`
  - `\bxtts\b`
  - `\brvc\b`

## function_labeling / `语音识别(ASR)/说话人`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `\bwhisper(\.cpp)?\b`
  - `\basr\b`
  - `automatic speech recognition`
  - `\bvad\b`
  - `speaker (diarization|verification)`
  - `\bwebrtcvad\b`

## function_labeling / `语音降噪/音频处理`
- Source: `benchmark/function.py`
- Kind: regex
- Note: M1 local regex over cached README
- Patterns / keywords:
  - `denoise|noise reduction`
  - `audio (enhancement|separation|source)`
  - `beamforming`
  - `dereverberation`
  - `\bnsnet\b`
  - `\bdemucs\b`

## function_llm_review_candidates / `Agent/自动化/工具调用`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `agent(?!ic)`
  - `tool[-_ ]use`
  - `function call`
  - `action graph`
  - `workflow`
  - `planner`
  - `autonomous`
  - `autogen`
  - `crew(ai)?`

## function_llm_review_candidates / `图像生成/编辑`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `stable[-_ ]diffusion`
  - `diffusers`
  - `sdxl`
  - `inpaint(ing)?`
  - `controlnet`
  - `lora`
  - `img2img`
  - `text2img`
  - `latent diffusion`

## function_llm_review_candidates / `图像识别/检测`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `image (classification|recognition|tagging)`
  - `object[-_ ]?detection`
  - `yolo(v[345678x]?)`
  - `ultralytics`
  - `mmdetection`
  - `segmentation`
  - `sam(?!ple)`
  - `detectron2`
  - `opencv(?!.*dnn_superres)`

## function_llm_review_candidates / `安全/审核/过滤`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `content (safety|moderation|filter)`
  - `red[-_ ]teaming`
  - `jailbreak detection`
  - `toxicity`
  - `nsfw`

## function_llm_review_candidates / `对话/文本生成`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `chatbot`
  - `chat[-_ ]?(gpt|bot)`
  - `llm`
  - `text[-_ ]?generation`
  - `completion`
  - `instruct`
  - `prompt[-_ ]?engine`
  - `few[-_ ]?shot`
  - `rag(?!e)`
  - `agent(?!ic)`
  - `copilot`

## function_llm_review_candidates / `推理服务/加速`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `vllm`
  - `tgi|text[-_ ]generation[-_ ]inference`
  - `tensor(rt)?`
  - `onnxruntime`
  - `gguf|llama\.cpp`
  - `quant(ization|ized|ize)`
  - `serv(er|ing)`
  - `throughput|latenc(y|ies)`

## function_llm_review_candidates / `推荐/搜索/排序`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `recommender|recommendation`
  - `ranking`
  - `ctr|cvr`
  - `search engine`
  - `bm25`
  - `elasticsearch|opensearch`

## function_llm_review_candidates / `文档解析/OCR/表格抽取`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `ocr`
  - `paddleocr`
  - `tesseract`
  - `doc(layout|parser)`
  - `layout(parser|lm|analysis)`
  - `table( ?(extraction|recognition|structure))`
  - `pdf( ?(parser|extract|miner|plumber))`
  - `documents? (parsing|extraction)`
  - `unstructured`
  - `docling`
  - `textract`
  - `markdownify`
  - `readability`

## function_llm_review_candidates / `检索/向量嵌入`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `embedding`
  - `sentence[-_ ]?transformers?`
  - `faiss`
  - `chroma`
  - `milvus`
  - `pgvector`
  - `ann(search)?`
  - `semantic[-_ ]?search`
  - `retrieval`
  - `vector[-_ ]?(db|store)`

## function_llm_review_candidates / `网络流量分析/日志`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `pcap|wireshark|netflow|zeek|suricata`
  - `traffic (analysis|anomaly)`
  - `ids|ips`
  - `packet (parse|inspect)`
  - `log (ingestion|parsing|analy(sis|tics))`

## function_llm_review_candidates / `网页抓取/清洗`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `crawler|scraper`
  - `playwright|selenium`
  - `readability`
  - `markdown output|result\.markdown`
  - `trafilatura`
  - `extraction pipeline`

## function_llm_review_candidates / `翻译/摘要/信息抽取`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `translation`
  - `translate`
  - `summar(y|ization)`
  - `qa( ?system)?`
  - `information extraction`
  - `ner(?!d)`
  - `relation extraction`

## function_llm_review_candidates / `视频分析/增强`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `video (super[-_ ]?resolution|sr)`
  - `de(interlace|blur)`
  - `frame interpolation`
  - `vfi`
  - `scene detection`
  - `action recognition`
  - `video caption`
  - `video summar(y|ization)`

## function_llm_review_candidates / `训练/微调/蒸馏`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `finetune|fine[-_ ]tuning`
  - `sft`
  - `dpo`
  - `ppo`
  - `lora`
  - `qlora`
  - `distill(ation)?`
  - `rlhf`
  - `pretrain`

## function_llm_review_candidates / `语音合成/语音生成(TTS)`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `tts`
  - `text[-_ ]to[-_ ]speech`
  - `coqui[-_ ]tts`
  - `vits`
  - `xtts`
  - `rvc`

## function_llm_review_candidates / `语音识别(ASR)/说话人`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `whisper(\.cpp)?`
  - `asr`
  - `automatic speech recognition`
  - `vad`
  - `speaker (diarization|verification)`
  - `webrtcvad`

## function_llm_review_candidates / `语音降噪/音频处理`
- Source: `tools/06_llm_review_functions.py`
- Kind: regex
- Note: Candidate function map used by LLM review prompt
- Patterns / keywords:
  - `denoise|noise reduction`
  - `audio (enhancement|separation|source)`
  - `beamforming`
  - `dereverberation`
  - `nsnet`
  - `demucs`

## loadmode_detection / `bundled`
- Source: `benchmark/loadmode.py`
- Kind: keyword
- Note: M1 local rules plus model-weight file extensions
- Patterns / keywords:
  - `weights included`
  - `ships with weights`
  - `included weights`
  - `bundled model`
  - `included model`

## loadmode_detection / `bundled_file_extension`
- Source: `benchmark/loadmode.py`
- Kind: file_ext
- Note: Model/weight file extensions treated as bundled evidence
- Patterns / keywords:
  - `.bin`
  - `.engine`
  - `.gguf`
  - `.onnx`
  - `.pt`
  - `.pth`
  - `.safetensors`
  - `.tflite`

## loadmode_detection / `cloud_api`
- Source: `benchmark/loadmode.py`
- Kind: keyword
- Note: M1 local rules over README and dependency/config files
- Patterns / keywords:
  - `openai`
  - `anthropic`
  - `claude`
  - `gemini`
  - `google.generativeai`
  - `bedrock`
  - `azure openai`
  - `api.openai.com`
  - `openrouter.ai`
  - `together.ai`
  - `replicate.com`
  - `groq`
  - `mistral`
  - `cohere`
  - `perplexity`
  - `deepseek`

## loadmode_detection / `cloud_api_regex`
- Source: `benchmark/loadmode.py`
- Kind: regex
- Note: Explicit re.search/re.findall rule in detect_loadmodes_local
- Patterns / keywords:
  - `\b(openai|anthropic|cohere|mistral|bedrock|gemini|openrouter)\b`
  - `api\.openai\.com|openrouter\.ai|bedrock`

## loadmode_detection / `local_runtime`
- Source: `benchmark/loadmode.py`
- Kind: keyword
- Note: M1 local rules over README and dependency/config files
- Patterns / keywords:
  - `llama.cpp`
  - `gguf`
  - `ggml`
  - `vllm`
  - `tgi`
  - `text-generation-inference`
  - `onnxruntime`
  - `tensorrt`
  - `tensorRT-LLM`
  - `ctransformers`
  - `torch.load`
  - `safetensors`
  - `from_pretrained(`
  - `local_files_only`
  - `quantization`

## loadmode_detection / `local_runtime_regex`
- Source: `benchmark/loadmode.py`
- Kind: regex
- Note: Explicit re.search/re.findall rule in detect_loadmodes_local
- Patterns / keywords:
  - `\b(vllm|llama\.cpp|gguf|onnxruntime|tensorrt|ctransformers|ggml)\b`
  - `torch\.load\(|local_files_only|from_pretrained\(`

## loadmode_detection / `user_configurable`
- Source: `benchmark/loadmode.py`
- Kind: keyword
- Note: M1 local rules; requires provider/backend/router terms with multiple vendors or switch verbs
- Patterns / keywords:
  - `provider`
  - `providers`
  - `backend`
  - `backends`
  - `router`
  - `registry`
  - `LLM_PROVIDER`
  - `MODEL_PROVIDER`
  - `--provider`
  - `--backend`
  - `--model-provider`
  - `OPENAI_BASE`
  - `OPENAI_API_BASE`
  - `AZURE_OPENAI_ENDPOINT`

## loadmode_detection / `user_configurable_regex`
- Source: `benchmark/loadmode.py`
- Kind: regex
- Note: Explicit re.search/re.findall rule in detect_loadmodes_local
- Patterns / keywords:
  - `\b(provider|backend|registry|router)\b`
  - `\b(openai|anthropic|gemini|bedrock|mistral|cohere|deepseek|perplexity|azure)\b`
  - `\b(switch|choose|select)\b`

## secret_detection / `placeholder_patterns`
- Source: `tools/08_llm_detect_secrets.py`
- Kind: regex
- Note: Placeholder whitelist patterns
- Patterns / keywords:
  - `(?i)YOUR[_-]?API[_-]?KEY`
  - `(?i)<API[_-]?KEY>`
  - `(?i)sk-xxxx+`
  - `(?i)DUMMY[_-]?KEY`
  - `(?i)TEST[_-]?KEY`

## secret_detection / `secret_key_patterns`
- Source: `tools/08_llm_detect_secrets.py`
- Kind: regex
- Note: High-recall local scan before LLM review
- Patterns / keywords:
  - `(?i)\bOPENAI_API_KEY\s*[:=]\s*['\"]?([A-Za-z0-9\-_=]{20,})`
  - `(?i)\bANTHROPIC_API_KEY\s*[:=]\s*['\"]?([A-Za-z0-9\-_=]{20,})`
  - `(?i)\bHUGGINGFACE(_HUB)?_TOKEN\s*[:=]\s*['\"]?([A-Za-z0-9\-_=]{20,})`
  - `(?i)\bGITHUB_TOKEN\s*[:=]\s*['\"]?([A-Za-z0-9\-_=]{20,})`
  - `(?i)\bAWS(_SECRET_ACCESS_KEY|_ACCESS_KEY_ID)?\s*[:=]\s*['\"]?([A-Za-z0-9/\+=]{18,})`
  - `(?i)\bGOOGLE_API_KEY\s*[:=]\s*['\"]?([A-Za-z0-9\-_=]{20,})`
  - `(?i)sk-[A-Za-z0-9]{16,}`
  - `(?i)AIza[0-9A-Za-z\-_]{20,}`
  - `(?i)AKIA[0-9A-Z]{16}`
  - `(?i)ghp_[0-9A-Za-z]{20,}`
  - `(?i)\bSECRET(_KEY)?\b\s*[:=]\s*['\"][^'\"]{12,}['\"]`
