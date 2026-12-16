#!/usr/bin/env python3
"""Local Ollama benchmark. Python 3.9+, no third-party packages."""
import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:11434"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
GIB = 1024**3
MIB = 1024**2


def api(path, payload=None, timeout=20):
    req = urllib.request.Request(BASE + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    with OPENER.open(req, timeout=timeout) as response:
        result = json.load(response)
    if result.get("error"):
        raise RuntimeError(result["error"])
    return result


def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=8)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def available_ram():
    try:
        if sys.platform.startswith("linux"):
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
        elif sys.platform == "win32":
            import ctypes
            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (k, ctypes.c_ulonglong) for k in
                    ("total", "available", "page", "page_available", "virtual",
                     "virtual_available", "extended_available")]
            status = Status()
            status.length = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status.available
        elif sys.platform == "darwin":
            # macOS pressure and compressible memory cannot be reduced reliably
            # to Linux MemAvailable. Leave null; review Activity Monitor manually.
            return None
    except (OSError, ValueError):
        pass
    return None


def gpu_sample():
    raw = command(["nvidia-smi",
        "--query-gpu=index,memory.used,memory.total,temperature.gpu,power.draw,utilization.gpu",
        "--format=csv,noheader,nounits"])
    if not raw:
        return None
    keys = ("index", "used_mib", "total_mib", "temp_c", "power_w", "util_percent")
    out = []
    for line in raw.splitlines():
        fields = line.split(",")
        if len(fields) != len(keys):
            continue
        row = {}
        for key, val in zip(keys, fields):
            try:
                row[key] = float(val.strip())
            except ValueError:
                row[key] = None
        out.append(row)
    return out or None


def check_headroom(volumes, floor):
    for path in volumes:
        if shutil.disk_usage(path).free < floor:
            raise RuntimeError("Disk headroom below configured floor; stop and review.")
    free = available_ram()
    if free is not None and free < GIB:
        raise RuntimeError("Available RAM below 1 GiB; stop and review.")


def poll_samples(stop, samples):
    while not stop.is_set():
        ram = available_ram()
        samples.append({"timestamp": datetime.now(timezone.utc).isoformat(),
                        "available_ram_bytes": ram, "gpu": gpu_sample()})
        if stop.wait(1):
            break


def rate(count, ns):
    return count * 1e9 / ns if isinstance(count, (int, float)) and isinstance(ns, (int, float)) and ns > 0 else None


def local_metadata(entry, detail):
    name = entry.get("name") or entry.get("model") or ""
    if not name or "cloud" in name.lower() or detail.get("remote_host") or detail.get("remote_model") or entry.get("remote_host"):
        raise ValueError("Remote/cloud or ambiguous model prohibited: " + name)
    if not entry.get("size", 0) or not detail.get("model_info"):
        raise ValueError("Local weights or metadata not verifiable for " + name)
    return name


def max_context(detail):
    info = detail.get("model_info") or {}
    arch = info.get("general.architecture")
    value = info.get(str(arch) + ".context_length")
    return value if isinstance(value, int) and value > 0 else None


def placement(entry):
    size, gpu = entry.get("size"), entry.get("size_vram")
    if not isinstance(size, int) or size <= 0 or not isinstance(gpu, int) or not 0 <= gpu <= size:
        return None
    return 100 * gpu / size


def summarize(runs):
    rates = [r["decode_rate"] for r in runs if r["phase"] == "warm" and r["decode_rate"] is not None]
    return {"warm_runs": len(rates), "warm_median_decode_rate": statistics.median(rates) if rates else None,
            "warm_sd_decode_rate": statistics.stdev(rates) if len(rates) > 1 else None}


def unload(name):
    api("/api/generate", {"model": name, "keep_alive": 0, "stream": False})


def run_case(name, context, prompt, detail, runs, timeout, volumes, floor):
    result = {"model": name, "requested_context": context, "status": "running", "runs": []}
    loaded = False
    try:
        for i in range(runs + 1):
            check_headroom(volumes, floor)
            active = api("/api/ps").get("models", [])
            if any((m.get("name") or m.get("model")) != name for m in active):
                raise RuntimeError("Another model became active; stop test.")
            if i == 0 and active:
                raise RuntimeError("Model already active; cannot measure cold start.")
            if i > 0 and not active:
                raise RuntimeError("Model expired or unloaded before warm pass.")
            phase = "cold" if i == 0 else "warm"
            body = {"model": name, "prompt": prompt, "stream": False, "keep_alive": "5m",
                    "options": {"num_ctx": context, "temperature": 0, "num_predict": 512, "seed": 42}}
            if "thinking" in detail.get("capabilities", []):
                body["think"] = False
            stop, samples = threading.Event(), []
            monitor = threading.Thread(target=poll_samples, args=(stop, samples), daemon=True)
            monitor.start()
            loaded = True
            try:
                start = time.monotonic()
                response = api("/api/generate", body, timeout)
                wall = time.monotonic() - start
            finally:
                stop.set()
                monitor.join(timeout=10)
            active = api("/api/ps").get("models", [])
            entry = next((m for m in active if (m.get("name") or m.get("model")) == name), {})
            actual = entry.get("context_length")
            run = {k: response.get(k) for k in (
                "total_duration", "load_duration", "prompt_eval_count", "prompt_eval_duration",
                "eval_count", "eval_duration", "done", "done_reason")}
            run.update(phase=phase,
                wall_seconds=wall, actual_context=actual, working_bytes=entry.get("size"),
                gpu_allocated_bytes=entry.get("size_vram"), gpu_placement_percent=placement(entry),
                decode_rate=rate(response.get("eval_count"), response.get("eval_duration")),
                reported_prefill_rate=rate(response.get("prompt_eval_count"), response.get("prompt_eval_duration")),
                cache_tokens=None, output=response.get("response"), thinking_present=bool(response.get("thinking")),
                samples=samples, sampled_after_gpu=gpu_sample())
            result["runs"].append(run)
            if actual != context:
                raise RuntimeError("Actual context missing or different; comparison invalid.")
            if not response.get("done"):
                raise RuntimeError("Incomplete API response.")
            if any(s["available_ram_bytes"] is not None and s["available_ram_bytes"] < GIB for s in samples):
                raise RuntimeError("Low available RAM sampled; stop.")
            check_headroom(volumes, floor)
        result["status"] = "ok"
    except Exception as exc:
        result["status"] = "error"
        result["error"] = str(exc)
    finally:
        if loaded:
            try:
                unload(name)
            except Exception as exc:
                result["cleanup_error"] = str(exc)
                result["status"] = "error"
        result["summary"] = summarize(result["runs"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", required=True, help="Exact installed local tags")
    parser.add_argument("--contexts", nargs="+", type=int, default=[4096])
    parser.add_argument("--runs", type=int, default=3, help="Warm repetitions, plus one cold pass")
    parser.add_argument("--workload", choices=["coding", "general"], default="coding")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--min-free-gib", type=float, default=20)
    parser.add_argument("--allow-hybrid", action="store_true")
    parser.add_argument("--cpu-only", action="store_true")
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    if not 1 <= args.runs <= 10 or not 1 <= len(args.models) <= 10 or not 1 <= len(args.contexts) <= 10 or any(c < 1024 or c > 262144 for c in args.contexts) or not 1 <= args.min_free_gib <= 10000 or not 10 <= args.timeout <= 3600:
        parser.error("Invalid bounded test configuration.")
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Output must be a new file in an existing directory.")
    model_dir = args.model_dir or Path(os.environ.get("OLLAMA_MODELS") or Path.home()/".ollama/models")
    if not model_dir.is_dir():
        parser.error("Verify actual server model directory; pass --model-dir.")
    system_dir = Path(os.environ.get("SystemDrive", "C:") + "\\") if sys.platform == "win32" else Path("/")
    volumes = [model_dir, system_dir, args.output.parent]
    floor = args.min_free_gib * GIB
    check_headroom(volumes, floor)
    version = api("/api/version")
    if api("/api/ps").get("models"):
        parser.error("Active models exist. Stop them yourself if appropriate before running.")
    inventory = {m.get("name") or m.get("model"): m for m in api("/api/tags").get("models", [])}
    selections = []
    for name in dict.fromkeys(args.models):
        if name not in inventory:
            parser.error("Not installed: " + name + ". No automatic download.")
        detail = api("/api/show", {"model": name})
        local_metadata(inventory[name], detail)
        if max_context(detail) is None:
            parser.error("Native context limit unknown for " + name + "; use manual mode.")
        selections.append((name, detail))
    prompts = json.loads((ROOT/"assets/benchmark-prompts.json").read_text())
    report = {"schema_version":"1.0", "created_at":datetime.now(timezone.utc).isoformat(),
              "host":{"os":platform.platform(), "machine":platform.machine(), "cpu":platform.processor(),
                      "available_ram_bytes":available_ram(), "gpu_baseline":gpu_sample(),
                      "ollama_version":version.get("version")},
              "config":{"contexts":sorted(set(args.contexts)), "warm_runs":args.runs,
                        "prompt_id":args.workload, "prompt_version":prompts["version"], "prompt":prompts[args.workload],
                        "temperature":0, "num_predict":512, "seed":42, "sample_interval_seconds_approx":1,
                        "min_free_gib":args.min_free_gib,"allow_hybrid":args.allow_hybrid,"cpu_only":args.cpu_only},
              "models":[{"name":n,"digest":inventory[n].get("digest"),"details":inventory[n].get("details"),
                         "size_bytes":inventory[n].get("size"),"max_context":max_context(d),
                         "capabilities":d.get("capabilities")} for n,d in selections], "results":[]}
    def save(initial=False):
        if initial:
            with args.output.open("x", encoding="utf-8") as f:
                json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
        else:
            tmp = args.output.with_name(args.output.name + ".tmp")
            with tmp.open("x",encoding="utf-8") as f:
                json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
            tmp.replace(args.output)
    save(True)
    for name, detail in selections:
        stopped = None
        for context in sorted(set(args.contexts)):
            if stopped or context > max_context(detail):
                row = {"model":name,"requested_context":context,"status":"skipped","reason": stopped or "Above native context limit","runs":[]}
            else:
                print(f"Testing {name} @ {context}...", flush=True)
                row = run_case(name, context, prompts[args.workload], detail, args.runs, args.timeout, volumes, floor)
                if row["status"] != "ok":
                    stopped = "Previous case failed"
                elif not args.allow_hybrid and not args.cpu_only:
                    p = row["runs"][-1]["gpu_placement_percent"]
                    if p is None or p < 99.5:
                        stopped = "GPU placement partial or unknown; escalation stopped"
            report["results"].append(row)
            save()
            print(row["status"], flush=True)
            if row.get("cleanup_error") or row["status"] == "error":
                # Preserve report and do not start further resource-heavy work.
                return 1
    print("Saved", args.output)
    return 1 if any(r["status"]=="error" for r in report["results"]) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Interrupted. Check ollama ps; completed cases remain saved.", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print("Stopped:", exc, file=sys.stderr)
        sys.exit(1)
