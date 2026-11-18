
import psutil
import time
import subprocess

print("Monitoring LiteRT-LM benchmark processes...")

while True:
    for proc in psutil.process_iter(
        ["pid", "name", "cmdline", "cpu_percent"]
    ):
        try:
            cmd = " ".join(proc.info["cmdline"] or [])

            if "litert-lm" in cmd or "python" in proc.info["name"].lower():
                memory = proc.memory_info()

                print(
                    f"PID: {proc.pid} | "
                    f"CPU: {proc.cpu_percent():.1f}% | "
                    f"RSS: {memory.rss / 1024**2:.1f} MB | "
                    f"VMS: {memory.vms / 1024**2:.1f} MB"
                )

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    print("-" * 70)
    time.sleep(1)
