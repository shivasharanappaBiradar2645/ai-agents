
import subprocess
import time
import csv
import re
import os
from datetime import datetime
from pathlib import Path

# ---------------- CONFIGURATION ----------------

MODEL = "gemma4-e2b"

PREFILL_TOKENS = 2048
DECODE_TOKENS = 512

CONTEXT_SIZES = [4096, 8192, 16384]

RUNS = 2
SAMPLE_INTERVAL = 1

OUTPUT_DIR = Path("litert_memory_experiment")
OUTPUT_DIR.mkdir(exist_ok=True)

# ------------------------------------------------


def read_memory():
    """Read system RAM and swap information from Linux."""

    values = {}

    with open("/proc/meminfo") as f:
        for line in f:
            key, value = line.split(":", 1)
            values[key] = int(value.strip().split()[0])

    return {
        "ram_total_mb": values["MemTotal"] / 1024,
        "ram_available_mb": values["MemAvailable"] / 1024,
        "ram_used_mb": (
            values["MemTotal"] - values["MemAvailable"]
        ) / 1024,
        "swap_total_mb": values["SwapTotal"] / 1024,
        "swap_free_mb": values["SwapFree"] / 1024,
        "swap_used_mb": (
            values["SwapTotal"] - values["SwapFree"]
        ) / 1024,
    }


def read_swap_activity():
    """Read cumulative Linux swap-in and swap-out counters."""

    counters = {}

    with open("/proc/vmstat") as f:
        for line in f:
            parts = line.split()

            if parts[0] in ("pswpin", "pswpout"):
                counters[parts[0]] = int(parts[1])

    return counters


def read_gpu():
    """Read NVIDIA GPU statistics."""

    command = [
        "nvidia-smi",
        "--query-gpu=memory.used,memory.total,"
        "utilization.gpu,utilization.memory",
        "--format=csv,noheader,nounits"
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode != 0:
            return {}

        parts = [
            x.strip()
            for x in result.stdout.strip().split(",")
        ]

        return {
            "gpu_used_mb": float(parts[0]),
            "gpu_total_mb": float(parts[1]),
            "gpu_util_percent": float(parts[2]),
            "gpu_memory_util_percent": float(parts[3]),
        }

    except Exception:
        return {}


def collect_metrics(context_size, benchmark_process):
    """Monitor resources while benchmark is running."""

    samples = []

    swap_start = read_swap_activity()

    print("\nMonitoring resources...")

    while benchmark_process.poll() is None:

        timestamp = datetime.now().isoformat(
            timespec="seconds"
        )

        gpu = read_gpu()
        memory = read_memory()
        swap = read_swap_activity()

        sample = {
            "timestamp": timestamp,
            "context_size": context_size,
            **gpu,
            **memory,
            "swap_in_pages": (
                swap.get("pswpin", 0)
                - swap_start.get("pswpin", 0)
            ),
            "swap_out_pages": (
                swap.get("pswpout", 0)
                - swap_start.get("pswpout", 0)
            ),
        }

        samples.append(sample)

        gpu_text = (
            f"{gpu['gpu_used_mb']:.0f} MB VRAM"
            if gpu else "GPU unavailable"
        )

        print(
            f"\rContext: {context_size:5} | "
            f"{gpu_text} | "
            f"RAM: {memory['ram_used_mb']:.0f} MB | "
            f"Swap: {memory['swap_used_mb']:.0f} MB",
            end="",
            flush=True
        )

        time.sleep(SAMPLE_INTERVAL)

    print()

    return samples


def run_benchmark(context_size):

    print("\n" + "=" * 60)
    print(f"STARTING {context_size} TOKEN BENCHMARK")
    print("=" * 60)

    command = [
        "litert-lm",
        "benchmark",
        MODEL,
        "--backend", "gpu",
        "--prefill-tokens", str(PREFILL_TOKENS),
        "--decode-tokens", str(DECODE_TOKENS),
        "--max-num-tokens", str(context_size),
        "--runs", str(RUNS),
    ]

    print("Command:", " ".join(command))

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    samples = collect_metrics(context_size, process)

    output, _ = process.communicate()

    print("\nBENCHMARK OUTPUT:")
    print(output)

    if process.returncode != 0:
        print(f"Benchmark failed with exit code {process.returncode}")

    return samples, output, process.returncode


def save_samples(all_samples):

    if not all_samples:
        return

    filename = OUTPUT_DIR / "resource_metrics.csv"

    fieldnames = sorted({
        key
        for sample in all_samples
        for key in sample
    })

    with open(filename, "w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames
        )
        writer.writeheader()
        writer.writerows(all_samples)

    print(f"\nResource measurements saved: {filename}")


def extract_result(output, pattern):

    match = re.search(
        pattern,
        output,
        re.IGNORECASE
    )

    return float(match.group(1)) if match else None


def main():

    all_samples = []
    summaries = []

    print("LiteRT-LM Memory Experiment")
    print("Model:", MODEL)
    print("GPU monitoring:", "nvidia-smi")
    print("RAM monitoring:", "/proc/meminfo")
    print("Swap monitoring:", "/proc/vmstat")

    print("\nIMPORTANT: Stop your inference server before testing.")

    input("\nPress ENTER to begin...")

    for context_size in CONTEXT_SIZES:

        samples, output, returncode = run_benchmark(
            context_size
        )

        all_samples.extend(samples)

        summaries.append({
            "context_size": context_size,
            "prefill_speed": extract_result(
                output, r"Prefill speed:\s*([\d.]+)"
            ),
            "decode_speed": extract_result(
                output, r"Decode speed:\s*([\d.]+)"
            ),
            "init_time": extract_result(
                output, r"Init time:\s*([\d.]+)"
            ),
            "time_to_first_token": extract_result(
                output, r"Time to first token:\s*([\d.]+)"
            ),
            "peak_gpu_mb": max(
                (s.get("gpu_used_mb", 0) for s in samples),
                default=0
            ),
            "peak_ram_used_mb": max(
                (s["ram_used_mb"] for s in samples),
                default=0
            ),
            "peak_swap_used_mb": max(
                (s["swap_used_mb"] for s in samples),
                default=0
            ),
            "samples": len(samples),
            "exit_code": returncode,
        })

        # Save measurements after every benchmark
        save_samples(all_samples)

        if returncode != 0:
            print("Stopping experiment because a benchmark failed.")
            break

        time.sleep(3)

    # Save summary
    summary_file = OUTPUT_DIR / "benchmark_summary.csv"

    if summaries:
        with open(summary_file, "w", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=summaries[0].keys()
            )
            writer.writeheader()
            writer.writerows(summaries)

    print("\n" + "=" * 65)
    print("EXPERIMENT SUMMARY")
    print("=" * 65)

    for result in summaries:
        print(
            f"\nContext: {result['context_size']}"
            f"\n  Prefill: {result['prefill_speed']} tokens/s"
            f"\n  Decode: {result['decode_speed']} tokens/s"
            f"\n  TTFT: {result['time_to_first_token']} seconds"
            f"\n  Peak VRAM: {result['peak_gpu_mb']:.0f} MB"
            f"\n  Peak RAM used: {result['peak_ram_used_mb']:.0f} MB"
            f"\n  Peak swap used: {result['peak_swap_used_mb']:.0f} MB"
        )

    print("\nFiles saved in:", OUTPUT_DIR.resolve())


if __name__ == "__main__":
    main()
