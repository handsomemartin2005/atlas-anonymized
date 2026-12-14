"""Pinned source locators for cross-helper features and configuration examples.

Each tuple names a file and literal fragments at exact lines. Links are verified
against the Git blob before the architecture observation is exported.
"""
AGENT="SamuelSchmidgall/AgentLaboratory"
AUTO="ResearAI/AutoFigure-Edit"
MOA="togethercomputer/MoA"
AMAI="SHITIANYU-hue/amai_ocl"
VISION="Osilly/Vision-R1"
HIDREAM="HiDream-ai/HiDream-O1-Image"
DUAL="aydinnyunus/ai-captcha-bypass"
PHONE="zai-org/Open-AutoGLM"
TEXT="bravekingzhang/text2video"
GRAPH="severian42/GraphRAG-Local-UI"

# The same feature is joined only when a source path connects it or two
# entry points implement the same named operation and produce the same output.
FEATURE_LINKS={
 (AGENT,"query_model"): {"inference.py":{35:"def query_model(",43:"OPENAI_API_KEY",50:"gpt-4o-mini",67:"OpenAI()",69:"client.chat.completions.create",76:"gemini-2.0-pro",77:"genai.configure",78:"genai.GenerativeModel",79:"model.generate_content",97:"claude-3.5-sonnet",98:"anthropic.Anthropic",99:"client.messages.create",128:"deepseek-chat",136:"OpenAI(",138:"api.deepseek.com",141:"deepseek_client.chat.completions.create"}},
 (AUTO,"text generation"): {"autofigure2.py":{100:"api.bianxie.ai",140:"BIANXIE_BASE_URL",154:"openai_response",155:"api.openai.com",196:"def call_llm_text(",222:'"bianxie", "custom"',223:"_call_openai_compatible_text",224:'"gemini"',225:"_call_gemini_text",226:"openai_response",227:"_call_openai_response_text",337:"OpenAI(",339:"client.chat.completions.create",502:"OpenAI(",503:"client.responses.create",1066:"from google import genai",1071:"genai.Client",1154:"_get_gemini_client",1155:"client.models.generate_content",3251:"PROVIDER_CONFIGS[provider]",3257:'config["base_url"]'}},
 (AUTO,"multimodal generation"): {"autofigure2.py":{231:"def call_llm_multimodal(",256:'"bianxie", "custom"',257:"_call_openai_compatible_multimodal",258:'"gemini"',259:"_call_gemini_multimodal",260:"openai_response",261:"_call_openai_response_multimodal",364:"OpenAI(",379:"client.chat.completions.create",527:"OpenAI(",528:"client.responses.create",1071:"genai.Client",1175:"_get_gemini_client",1176:"client.models.generate_content",2445:"call_llm_multimodal(",2449:"base_url=base_url",2450:"provider=provider",3251:"PROVIDER_CONFIGS[provider]",3257:'config["base_url"]',3423:"generate_svg_template(",3430:"base_url=base_url",3431:"provider=provider"}},
 (MOA,"reference-conditioned generation"): {"generate_for_mt_bench.py":{88:"openai",89:"generate_fn = generate_openai",121:"generate_with_references(",127:"generate_fn=generate_fn"}, "bot.py":{187:"generate_with_references(",193:"generate_fn=generate_together_stream"}, "utils.py":{77:"def generate_together_stream",83:"api.together.xyz",84:"openai.OpenAI(",88:"client.chat.completions.create",99:"def generate_openai",106:"openai.OpenAI(",107:"OPENAI_API_KEY",118:"client.chat.completions.create",163:"def generate_with_references(",176:"return generate_fn("}},
 (AMAI,"profile generation"): {"generate_adversarial_buyers.py":{45:"Generate adversarial buyer profiles",46:"configs/adversarial_buyers.json",50:"gemini-2.5-flash",54:"GEMINI_API_KEY",59:"genai.Client",86:"client.models.generate_content"}, "generate_adversarial_buyers_qwen.py":{44:"Generate adversarial buyer profiles",45:"configs/adversarial_buyers.json",49:"qwen-plus",53:"DASHSCOPE_API_KEY",58:"OpenAI(",60:"dashscope.aliyuncs.com",88:"client.chat.completions.create"}},
 (HIDREAM,"prompt rewriting"): {"prompt_agent.py":{144:"def build_local_agent",145:"from transformers import",148:"AutoModelForCausalLM.from_pretrained",157:"def rewrite_prompt_local",174:"model.generate(",190:"OpenAI(",191:"client.chat.completions.create",217:"--model_id",223:"--base_url",231:'args.backend == "local"',232:"build_local_agent(",233:"rewrite_prompt_local(",244:"rewrite_prompt_api(",246:"base_url=args.base_url"}},
 (DUAL,"provider-selected text request"): {"main.py":{231:"provider ==",232:"chatgpt",234:"gemini"}, "ai_utils.py":{14:"GOOGLE_API_KEY",15:"genai.Client(",24:"OPENAI_API_KEY",28:"chat.completions.create",232:"gemini",237:"gemini_client.models.generate_content"}},
}
# Configuration provenance is feature-specific. A README vendor list for
# another feature is never evidence for the sampled generation call.
DOC_LINKS={
 ("GoogleCloudPlatform/localllm","querylocal.py"):({6:"llama-cpp-python's webserver",215:"8000"},["llama-cpp-python"]),
 ("wilpel/caveman-compression","caveman_compress.py"):({61:"requires OpenAI API",69:"OpenAI API key"},["OpenAI"]),
 (TEXT,"draw_prompt.py"):({44:"https://api.moonshot.cn"},["Moonshot"]),
 (PHONE,"main.py"):({176:"open.bigmodel.cn",183:"api-inference.modelscope.cn",191:"--base-url",194:"--base-url"},["BigModel","ModelScope"]),
 (HIDREAM,"prompt_agent.py"):({219:"Azure, vLLM, SGLang, DeepSeek",224:"https://api.openai.com/v1"},["OpenAI","Azure","vLLM","SGLang","DeepSeek"]),
 (VISION,"vllm_inference.py"):({247:"vllm serve"},["vLLM"]),
 (GRAPH,"app.py"):({13:"compatibility with Ollama"},["Ollama"]),
}

