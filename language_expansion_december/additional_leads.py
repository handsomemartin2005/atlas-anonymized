"""Screen remaining frozen-frame repositories with application and modality search terms."""
from concurrent.futures import ThreadPoolExecutor
import os
import re
import subprocess
import expand


if __name__ == "__main__":
    previous = {r["repo_id"] for r in expand.rows(expand.OUT / "candidate_queue.csv")}
    expand.TERMS = re.compile(r"\bRAG\b|retrieval.augmented.generation|AI.assistant|AI.chatbot|AI.copilot|AI.agent|chat.bot|智能助手|人工智能助手|检索增强|生成式人工智能|openrouter|bedrockruntime|semantic.kernel|智谱|通义|chat.completion|chatmodel|chatclient|one.api|text.generation|model.inference.engine|aigc|gpt4all|RWKV|\bgemma\b|\bGenAI\b|\bOpenAPI.Compatible\b", re.I)
    jobs = [r for r in expand.candidates() if r["repo_id"] not in previous]
    expand.write(expand.OUT / "additional_queue.csv", jobs)
    expand.TOKEN = os.getenv("GITHUB_TOKEN") or subprocess.check_output(
        ["gh", "auth", "token", "--hostname", "github.com"], text=True).strip()
    with ThreadPoolExecutor(16) as pool:
        results = list(pool.map(lambda r: expand.inspect(r, 28), jobs))
    print("additional leads", len(results), "witnesses", sum(bool(r["hit"]) for r in results))
