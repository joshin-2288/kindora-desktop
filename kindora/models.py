"""Local model catalogue.

Eleven Hugging Face Transformers models, grouped by how much computer memory
they need. Each one runs on the CPU after it is downloaded, so the words never
leave the machine. `recommend()` picks the strongest model this computer can
run without swapping.
"""
from __future__ import annotations

import ctypes
import os
import re
import sys
from pathlib import Path

from . import settings

# ram_gb is the smallest amount of memory the model runs comfortably in,
# counting the app and the rest of the system. size_mb is what has to download.
CATALOG: dict[str, dict] = {
    "smol135": {
        "id": "smol135",
        "name": "SmolLM2 135M",
        "family": "Smol",
        "repo": "HuggingFaceTB/SmolLM2-135M-Instruct",
        "size_mb": 260,
        "need_gb": 2,
        "cores": 1,
        "params": "135M",
        "licence": "Apache 2.0",
        "quality": 1,
        "speed": 5,
        "note": "Tiny and instant. Good for a first try on a very old computer.",
        "good_at": "Quick hellos, one-line answers and keeping the app snappy.",
    },
    "smol360": {
        "id": "smol360",
        "name": "SmolLM2 360M",
        "family": "Smol",
        "repo": "HuggingFaceTB/SmolLM2-360M-Instruct",
        "size_mb": 693,
        "need_gb": 2,
        "cores": 1,
        "params": "360M",
        "licence": "Apache 2.0",
        "quality": 2,
        "speed": 5,
        "note": "The friendliest fit for 2 GB of memory. Small but chatty.",
        "good_at": "Short chats and simple questions, with near-instant replies.",
    },
    "light": {
        "id": "light",
        "name": "Kindora Light",
        "family": "Qwen",
        "repo": "Qwen/Qwen2.5-0.5B-Instruct",
        "size_mb": 953,
        "need_gb": 3,
        "cores": 1,
        "params": "0.5B",
        "licence": "Apache 2.0",
        "quality": 2,
        "speed": 4,
        "note": "Smallest and fastest. Good for short chats on older computers.",
        "good_at": "Everyday small talk and short answers without a long wait.",
    },
    "tinyllama": {
        "id": "tinyllama",
        "name": "TinyLlama 1.1B",
        "family": "TinyLlama",
        "repo": "TinyLlama/TinyLlama-1.1B-Chat-v1.0",
        "size_mb": 2100,
        "need_gb": 4,
        "cores": 2,
        "params": "1.1B",
        "licence": "Apache 2.0",
        "quality": 2,
        "speed": 3,
        "note": "Fits a 4 GB computer and speaks in full sentences.",
        "good_at": "Gentle back-and-forth when memory is tight.",
    },
    "standard": {
        "id": "standard",
        "name": "Kindora Standard",
        "family": "Qwen",
        "repo": "Qwen/Qwen2.5-1.5B-Instruct",
        "size_mb": 2955,
        "need_gb": 5,
        "cores": 2,
        "params": "1.5B",
        "licence": "Apache 2.0",
        "quality": 3,
        "speed": 3,
        "note": "Balanced answers and speed. A good fit for most laptops.",
        "good_at": "Homework help, explanations and normal conversations.",
    },
    "smol17": {
        "id": "smol17",
        "name": "SmolLM2 1.7B",
        "family": "Smol",
        "repo": "HuggingFaceTB/SmolLM2-1.7B-Instruct",
        "size_mb": 3268,
        "need_gb": 6,
        "cores": 2,
        "params": "1.7B",
        "licence": "Apache 2.0",
        "quality": 3,
        "speed": 2,
        "note": "A newer small model with tidy, careful writing.",
        "good_at": "Rewriting a message kindly and explaining things simply.",
    },
    "plus": {
        "id": "plus",
        "name": "Kindora Plus",
        "family": "Qwen",
        "repo": "Qwen/Qwen2.5-3B-Instruct",
        "size_mb": 5897,
        "need_gb": 9,
        "cores": 2,
        "params": "3B",
        "licence": "Apache 2.0",
        "quality": 4,
        "speed": 2,
        "note": "Better explanations and homework help. Needs more memory.",
        "good_at": "Step-by-step maths, longer answers and study questions.",
    },
    "phi35": {
        "id": "phi35",
        "name": "Phi-3.5 Mini",
        "family": "Phi",
        "repo": "microsoft/Phi-3.5-mini-instruct",
        "size_mb": 7290,
        "need_gb": 11,
        "cores": 4,
        "params": "3.8B",
        "licence": "MIT",
        "quality": 4,
        "speed": 2,
        "note": "Microsoft's small model. Strong at reading and reasoning.",
        "good_at": "Careful reading, reasoning puzzles and tidy summaries.",
    },
    "qwen3-4b": {
        "id": "qwen3-4b",
        "name": "Qwen3 4B",
        "family": "Qwen",
        "repo": "Qwen/Qwen3-4B-Instruct-2507",
        "size_mb": 7687,
        "need_gb": 11,
        "cores": 4,
        "params": "4B",
        "licence": "Apache 2.0",
        "quality": 5,
        "speed": 1,
        "note": "The best all-rounder that still fits a normal laptop.",
        "good_at": "Study help, longer chats and understanding messy feelings.",
    },
    "max": {
        "id": "max",
        "name": "Kindora Max",
        "family": "Qwen",
        "repo": "Qwen/Qwen2.5-7B-Instruct",
        "size_mb": 14537,
        "need_gb": 16,
        "cores": 4,
        "params": "7B",
        "licence": "Apache 2.0",
        "quality": 5,
        "speed": 1,
        "note": "Best answers of the Qwen group. Needs a lot of memory.",
        "good_at": "Deep explanations and long conversations.",
    },
    "mistral": {
        "id": "mistral",
        "name": "Mistral 7B Instruct",
        "family": "Mistral",
        "repo": "mistralai/Mistral-7B-Instruct-v0.3",
        "size_mb": 13825,
        "need_gb": 16,
        "cores": 6,
        "params": "7B",
        "licence": "Apache 2.0",
        "quality": 4,
        "speed": 1,
        "note": "A strong 7B model with a warm, natural writing style.",
        "good_at": "Story writing, gentle advice and longer letters.",
    },
}

ORDER = ["smol135", "smol360", "light", "tinyllama", "standard", "smol17", "plus", "phi35", "qwen3-4b", "max", "mistral"]
TIERS = [2, 4, 8, 12, 16]
MIN_SIZE = 10 * 1024 * 1024
REQUIRED_FILES = ("config.json", "tokenizer_config.json")
MARKER = ".installed"
_SHARD = re.compile(r"-of-\d+\.safetensors$")


def entry(model_id: str) -> dict | None:
    return CATALOG.get(model_id)


def url(item: dict) -> str:
    return f"https://huggingface.co/{item['repo']}"


def folder_name(item: dict) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "--", item["repo"])


def directory() -> Path:
    folder = settings.APP_DIR / "models"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def path_for(item: dict) -> Path:
    return directory() / folder_name(item)


def is_installed(item: dict) -> bool:
    target = path_for(item)
    if not target.is_dir() or not all((target / name).is_file() for name in REQUIRED_FILES):
        return False
    try:
        if not any(file.stat().st_size >= MIN_SIZE for file in target.glob("*.safetensors")):
            return False
    except OSError:
        return False
    # Half-written files and a missing marker both mean "not ready yet". The
    # downloader writes the marker only after every file has landed.
    if not (target / MARKER).is_file():
        return False
    return not any(target.rglob("*.part"))


def mark_installed(target: Path) -> None:
    """Say that a model folder is complete. Called by the downloader last."""
    try:
        (target / MARKER).write_text("ready\n", encoding="utf-8")
    except OSError:
        pass


def unmark_installed(target: Path) -> None:
    """Take the marker back when a finished folder turns out to be incomplete."""
    try:
        (target / MARKER).unlink()
    except OSError:
        pass


def installed_mb(item: dict) -> int:
    """How much disk the downloaded model takes, or 0 when it is not here."""
    target = path_for(item)
    if not target.is_dir():
        return 0
    total = 0
    try:
        for file in target.rglob("*"):
            if file.is_file() and not file.name.endswith(".part"):
                total += file.stat().st_size
    except OSError:
        return 0
    return round(total / 1048576)


def installed_ids() -> list[str]:
    return [mid for mid in ORDER if is_installed(CATALOG[mid])]


def tier_split() -> list[dict]:
    """The catalogue grouped as 2 GB, 4 GB, 8 GB, 12 GB and 16 GB computers."""
    out = []
    for tier in TIERS:
        fits = [mid for mid in ORDER if CATALOG[mid]["need_gb"] <= tier]
        out.append({"tier": tier, "ids": fits})
    return out


def remove(item: dict) -> bool:
    import shutil

    target = path_for(item)
    if not target.exists():
        return False
    shutil.rmtree(target, ignore_errors=True)
    return True


def chosen(settings_dict: dict) -> dict | None:
    """Return the downloaded model that Settings point at, with its folder."""
    model_id = str(settings_dict.get("local_model") or "")
    item = CATALOG.get(model_id)
    if item and is_installed(item):
        return {**item, "path": str(path_for(item))}
    custom = str(settings_dict.get("local_model_path") or "")
    if custom and Path(custom).is_dir() and (Path(custom) / "config.json").is_file():
        return {
            "id": "custom",
            "name": Path(custom).name,
            "family": "Yours",
            "repo": Path(custom).name,
            "size_mb": int(sum(f.stat().st_size for f in Path(custom).glob("*.safetensors")) / 1048576)
            if any(Path(custom).glob("*.safetensors"))
            else 0,
            "need_gb": 0,
            "path": custom,
        }
    return None


def system_specs() -> dict:
    """Total memory in GB and the CPU core count."""
    mem_gb = 0
    try:
        if sys.platform == "win32":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                mem_gb = round(status.ullTotalPhys / 1073741824)
        else:
            mem_gb = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1073741824)
    except Exception:
        mem_gb = 0
    return {"mem_gb": mem_gb or 8, "cores": os.cpu_count() or 2}


def _fits(item: dict, mem_gb: int, cores: int) -> bool:
    return item["need_gb"] <= mem_gb and cores >= item["cores"]


def sizes_for(mem_gb: int, cores: int | None = None) -> list[dict]:
    """Every model this computer can run, best first, with a `fits` flag."""
    cores = cores if cores is not None else (os.cpu_count() or 2)
    rows = []
    for model_id in ORDER:
        item = CATALOG[model_id]
        rows.append({**item, "fits": _fits(item, mem_gb, cores)})
    return rows


def recommend(specs: dict | None = None) -> dict:
    """The strongest model that fits, with a reason a person can read."""
    specs = specs or system_specs()
    mem_gb = max(1, int(specs.get("mem_gb") or 8))
    cores = max(1, int(specs.get("cores") or 2))
    fits = [CATALOG[mid] for mid in ORDER if _fits(CATALOG[mid], mem_gb, cores)]
    if not fits:
        item = CATALOG["smol135"]
        return {
            "id": item["id"],
            "mem_gb": mem_gb,
            "cores": cores,
            "reason": f"With {mem_gb} GB of memory and {cores} CPU cores, {item['name']} is the safe pick. It needs the least.",
        }
    # Best answers first, then the faster model when two are equally good.
    best = max(fits, key=lambda item: (item["quality"], item["speed"], -item["need_gb"]))
    slow = best["speed"] <= 1
    reason = (
        f"You have {mem_gb} GB of memory and {cores} CPU cores, so {best['name']} fits best."
        + (" It will think slowly on this CPU, but it works." if slow else "")
    )
    return {"id": best["id"], "mem_gb": mem_gb, "cores": cores, "reason": reason, "fits_count": len(fits)}
