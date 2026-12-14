import argparse, yaml
from rich import print
from adapters.io import ensure_dirs
from stages.s00_import_md_legacy import ImportMDLegacyStage
from stages.s01_manifest_missing import ManifestMissingStage

def load_cfg(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def orchestrate(stages: list, cfg: dict, from_step: int, to_step: int) -> dict:
    ensure_dirs(cfg["paths"]["artifacts_dir"], cfg["paths"]["intermediate_dir"], cfg["paths"]["reports_dir"])
    inputs: dict = {}
    logical_steps = [0, 1]  # S00, S01
    for stage, step_no in zip(stages, logical_steps):
        if step_no < from_step or step_no > to_step:
            continue
        out = stage.run(cfg, inputs)
        inputs.update(out)
    return inputs

def build_stages(cfg: dict) -> list:
    return [ImportMDLegacyStage(), ManifestMissingStage()]

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="from_step", type=int, default=0)
    p.add_argument("--to", dest="to_step", type=int, default=99)
    p.add_argument("--cfg", type=str, default="configs/atlas.yaml")
    args = p.parse_args()

    cfg = load_cfg(args.cfg)
    print(f"[bold cyan]ATLAS running from {args.from_step} to {args.to_step}[/bold cyan]")
    results = orchestrate(build_stages(cfg), cfg, args.from_step, args.to_step)
    print("[bold cyan]Done.[/bold cyan]", results)
