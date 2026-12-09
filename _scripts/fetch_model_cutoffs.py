#!/usr/bin/env python3
"""fetch_model_cutoffs.py — refresh the runtime knowledge-cutoff cache.

Layer 2 of the knowledge-cutoff design (see
_skills/cursor-agent-team-search/references/model-knowledge-cutoffs.yaml,
the layer-1 static registry). This script is OPTIONAL machinery:

  - It fetches community-aggregated cutoff dates (models.dev api.json as the
    primary source, OpenRouter /api/v1/models as a cross-check) and merges
    them into a runtime cache under ai_workspace/temp/ — NOT into the
    product tree and NOT into any install layer.
  - Community values are hints, not evidence: entries carry a data-grade
    (official / community). Community values must not be the basis of a
    factual assertion; they only help you aim the "search first" habit at
    post-cutoff claims.
  - No network / proxy missing / sources down → this script stays silent and
    exits 0 (falling back to the static registry is a normal path, not an
    error). The static registry plus its fallback rules remain authoritative.

Usage:
    python3 cursor-agent-team/_scripts/fetch_model_cutoffs.py [--max-age 90]
        [--no-proxy] [--json]

Consume the cache at:
    <ai_workspace>/temp/model-cutoffs-cache.json

Data sources and licensing are governed by the sources themselves; verify the
license of models.dev data before any commercial redistribution.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

PRODUCT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(PRODUCT_ROOT, "ai_workspace", "temp",
                          "model-cutoffs-cache.json")

# The six vendor families the fleet actually runs (owner's ruling 2026-12-09);
# anything else present in the sources is kept but not required.
PRIORITY_PROVIDERS = {
    # models.dev provider keys
    "anthropic": "Anthropic", "google": "Google", "openai": "OpenAI",
    "deepseek": "DeepSeek", "zai": "Zhipu/Z.AI", "moonshotai": "Moonshot/Kimi",
}

MODELS_DEV_URL = "https://models.dev/api.json"
OPENROUTER_URL = "https://openrouter.ai/api/v1/models"

UA = ("Mozilla/5.0 (compatible; cursor-agent-team/"
      "fetch_model_cutoffs)")


def _fetch(url: str, timeout: float = 20.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def fetch_models_dev() -> dict:
    """provider -> list of {model, knowledge} entries."""
    out = {}
    data = json.loads(_fetch(MODELS_DEV_URL))
    for prov, pv in data.items():
        rows = []
        for mid, mv in pv.get("models", {}).items():
            k = mv.get("knowledge")
            if k:
                rows.append({"model": mid, "knowledge_cutoff": str(k),
                             "source": MODELS_DEV_URL})
        if rows:
            out[prov] = rows
    return out


def fetch_openrouter() -> dict:
    """openrouter id prefix -> list of {model, knowledge_cutoff} entries."""
    out = {}
    data = json.loads(_fetch(OPENROUTER_URL))["data"]
    for m in data:
        k = m.get("knowledge_cutoff")
        if not k:
            continue
        prov = m["id"].split("/", 1)[0]
        out.setdefault(prov, []).append(
            {"model": m["id"], "knowledge_cutoff": str(k),
             "source": OPENROUTER_URL})


def merge(models_dev: dict, openrouter: dict | None) -> list:
    """Union of both sources, one row per (provider, model, value).

    Conflicting values for the same model are kept as separate values — the
    cache is a hint layer, and the disagreement itself is information.
    """
    rows = {}
    for src in (models_dev, openrouter or {}):
        for prov, entries in src.items():
            for e in entries:
                key = (prov, e["model"])
                rows.setdefault(key, []).append(e)
    merged = []
    for (prov, model), entries in sorted(rows.items()):
        values = sorted({e["knowledge_cutoff"] for e in entries})
        merged.append({
            "provider": prov,
            "model": model,
            "knowledge_cutoff": values[0] if len(values) == 1 else values,
            "sources": [e["source"] for e in entries],
        })
    return merged


def cache_is_fresh(max_age_days: int) -> bool:
    try:
        with open(CACHE_PATH, encoding="utf-8") as f:
            meta = json.load(f).get("_meta", {})
    except (OSError, ValueError):
        return False
    age = time.time() - meta.get("fetched_at", 0)
    return age < max_age_days * 86400


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--max-age", type=int, default=90,
                    help="skip fetching if the cache is younger than this "
                         "many days (default 90, the owner's cadence)")
    ap.add_argument("--force", action="store_true",
                    help="fetch even if the cache is fresh")
    ap.add_argument("--no-proxy", action="store_true",
                    help="do not honour http(s)_proxy from the environment")
    ap.add_argument("--json", action="store_true",
                    help="print the merged cache as JSON on success")
    args = ap.parse_args()

    if not args.force and cache_is_fresh(args.max_age):
        print(f"cache fresh (age < {args.max_age}d): {CACHE_PATH}")
        return 0

    if args.no_proxy:
        os.environ.pop("http_proxy", None)
        os.environ.pop("https_proxy", None)
        os.environ.pop("HTTP_PROXY", None)
        os.environ.pop("HTTPS_PROXY", None)

    parts, errors = [], []
    for name, fn in (("models.dev", fetch_models_dev),
                     ("openrouter", fetch_openrouter)):
        try:
            parts.append(fn())
        except Exception as exc:  # network/proxy failures are normal offline
            errors.append(f"{name}: {exc}")

    if not parts:  # both sources unreachable → silent fallback, exit 0
        print("offline (sources unreachable); keeping the static registry "
              "as the authority — this is a normal fallback, not an error")
        return 0

    merged = merge(*parts) if len(parts) == 2 else merge(parts[0], {})
    cache = {
        "_meta": {
            "fetched_at": int(time.time()),
            "fetched_at_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "sources": [MODELS_DEV_URL, OPENROUTER_URL],
            "fetch_errors": errors,
            "grade": "community",
            "note": "unverified community data — a hint layer, not a basis "
                    "for factual assertions; the static registry "
                    "(_skills/cursor-agent-team-search/references/"
                    "model-knowledge-cutoffs.yaml) with its fallback rules "
                    "remains authoritative",
            "priority_providers": sorted(
                PRIORITY_PROVIDERS[v] for v in PRIORITY_PROVIDERS),
        },
        "models": merged,
    }
    Path(CACHE_PATH).parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=1, sort_keys=False)
    os.replace(tmp, CACHE_PATH)

    priority = [r for r in merged if r["provider"] in PRIORITY_PROVIDERS]
    print(f"cache written: {CACHE_PATH}")
    print(f"rows: {len(merged)} total, {len(priority)} in the six priority "
          "families")
    if errors:
        print("partial fetch: " + "; ".join(errors))
    if args.json:
        print(json.dumps(cache, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
