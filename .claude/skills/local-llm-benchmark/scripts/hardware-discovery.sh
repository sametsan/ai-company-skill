#!/usr/bin/env bash
# Read-only inspection, no serial numbers or process listing.
set -u
echo '=== OS ==='
uname -srm
case "$(uname -s)" in
 Darwin) sw_vers; sysctl -n machdep.cpu.brand_string; sysctl hw.memsize; system_profiler SPDisplaysDataType ;;
 Linux) cat /etc/os-release; lscpu; free -h; if command -v lspci >/dev/null; then lspci | grep -Ei 'VGA|3D|Display' || true; fi ;;
 *) echo 'Unsupported OS; use manual discovery.' ;;
esac
echo '=== Disk ==='
df -h /
if command -v nvidia-smi >/dev/null; then
  nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu --format=csv
fi
if command -v ollama >/dev/null; then
  ollama --version; ollama list; ollama ps
else
  echo 'Ollama not found'
fi
