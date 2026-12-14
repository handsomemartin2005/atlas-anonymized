"""Extend the frozen attribute-refinement protocol to all scorable deployment cases."""
import json
import os
from pathlib import Path
import sys
import tomllib
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "round16_attribute_pilot"
sys.path.insert(0, str(PILOT))
import pilot
from gpt_run import BASE as previous_api_base


def configure_endpoint():
    local = tomllib.loads((Path.home() / ".codex/config.toml").read_text(encoding="utf-8-sig"))
    provider = urlsplit(local["model_providers"][local["model_provider"]]["base_url"])
    replay = urlsplit(previous_api_base)
    if not (provider.scheme == replay.scheme == "https" and provider.netloc == replay.netloc):
        raise RuntimeError("The local GPT provider and the replay API host differ")
    os.environ["ATLAS_GPT_BASE"] = previous_api_base


def main():
    rows = pilot.read(pilot.DATA / "benchmark_reference.csv")
    eligible = sorted((r for r in rows if r["is_llm"] == "1" and r["load"]), key=lambda r: r["repo"])
    cases = pilot.build_attribute_cases(eligible)
    previous = {r["key"]: r for r in json.loads((PILOT / "predictions.json").read_text(encoding="utf8"))
                if r["task"] == "attributes"}
    assert len({c["key"] for c in cases}) == len(cases) == 46
    assert len(previous) == 16 and previous.keys() <= {c["key"] for c in cases}
    assert sum(len(c["ref"]["load"]) for c in cases) == 105
    design = {"model": pilot.MODEL, "prompt": pilot.ATTR_PROMPT, "selection": []}
    for c in cases:
        digest = pilot.digest(pilot.MODEL + c["prompt"] + c["packet"])
        design["selection"].append([c["key"], c["sha"], digest])
        if c["key"] in previous:
            old = previous[c["key"]]
            assert (old["input_hash"], old["sha"], old["model"]) == (digest, c["sha"], pilot.MODEL)
            assert old["ref"] == c["ref"] and old["rules"] == c["rules"]
    design_path = HERE / "design.json"
    if design_path.exists():
        assert json.loads(design_path.read_text(encoding="utf8")) == design
    else:
        design_path.write_text(json.dumps(design, indent=2), encoding="utf8")
    configure_endpoint()
    output = []
    for i, c in enumerate(cases, 1):
        cached = c["key"] in previous
        result = previous[c["key"]] if cached else pilot.run_one(c, HERE / "cache")
        assert result["input_hash"] == design["selection"][i-1][2]
        assert result["sha"] == c["sha"] and result["key"] == c["key"]
        assert result["ref"] == c["ref"] and result["rules"] == c["rules"]
        output.append({"key": c["key"], "commit": c["sha"], "input_hash": result["input_hash"],
                       "group": "pilot16" if cached else "additional30", "model": result["model"],
                       "reference": c["ref"]["load"], "rules": result["rules"]["load"],
                       "refined": result["prediction"]["load"], "usage": result["usage"]})
        print(f'{i}/46 {"reused pilot" if cached else "extension"}', flush=True)
    (HERE / "decisions.json").write_text(json.dumps(output, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
