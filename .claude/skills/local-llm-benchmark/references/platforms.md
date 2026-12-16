# Platform discovery and execution

Use automatic execution on a verified target shell. Ask target OS only if no verified local shell and OS is not explicitly known for this target. Do not infer OS from prior conversations or browser metadata. Never collect user identities, MAC addresses or serial numbers. No IDE, Python, WSL or CUDA Toolkit is needed for basic Ollama usage.

## Select the shell and OS

- On a verified Windows shell, use PowerShell `[System.Environment]::OSVersion.Platform` and `Get-CimInstance Win32_OperatingSystem | Select Caption,Version,OSArchitecture`. A POSIX shell on Windows may instead report MSYS/MINGW; use the native PowerShell executable for Windows discovery.
- On a verified POSIX shell run `uname -s` (Darwin = macOS, Linux = Linux); check WSL/VM/container indicators and whether Ollama runs on the intended host. A cloud sandbox's OS result is not user hardware.
- Resolve the skill directory from the loaded skill path and invoke scripts by absolute path, not from the current project directory. Read the output with the same terminal tool. If script execution policy blocks the Windows file, use the individual read-only native commands directly in the terminal with existing permissions. Do not bypass policy.
- Verify available Python with `python --version`, `python3 --version`, or `py -3 --version` on Windows as appropriate. Prefer an installed Python 3.9+. The script is standard-library only; no pip packages needed. For missing prerequisites and consent-controlled setup, follow [prerequisites](prerequisites.md).

## Windows
PowerShell:
```powershell
Get-CimInstance Win32_OperatingSystem | Select Caption,Version,OSArchitecture,FreePhysicalMemory
Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select TotalPhysicalMemory
Get-CimInstance Win32_VideoController | Select Name,DriverVersion
Get-PSDrive -PSProvider FileSystem | Select Name,Used,Free
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu --format=csv
ollama --version
ollama list
ollama ps
```
Use nvidia-smi only for NVIDIA. Do not use Win32_VideoController.AdapterRAM to infer >4 GiB VRAM (32-bit limitation). For AMD/Intel try available native vendor tools; if unavailable record dedicated VRAM as unknown or request Task Manager data only when essential; shared memory is not dedicated VRAM. WSL2 is not necessary for native Windows inference. Discovery script: `scripts/hardware-discovery.ps1`, run with `& .\scripts\hardware-discovery.ps1`. If script policy blocks it, use manual commands instead of bypassing policy.

## macOS
```sh
sw_vers
sysctl -n machdep.cpu.brand_string
sysctl hw.memsize
system_profiler SPDisplaysDataType
df -h /
ollama --version
ollama list
ollama ps
```
Apple Silicon uses unified memory; do not add reported GPU memory and RAM. Avoid SPHardwareDataType output containing serial numbers. Use Activity Monitor memory pressure and system memory; NVIDIA-style VRAM percentages may be unavailable or misleading.

## Linux
```sh
cat /etc/os-release
lscpu
free -h
lspci | grep -Ei 'VGA|3D|Display'
df -h /
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu --format=csv
ollama --version
ollama list
ollama ps
```
For AMD use installed supported ROCm/AMD tools if available, otherwise record unavailable metrics. Discovery for macOS/Linux: `bash scripts/hardware-discovery.sh`.

## Model storage
Check configured OLLAMA_MODELS for the actual server (service environment may differ from shell); default user model location is ~/.ollama/models, but Linux service users may have different paths. Determine actual disk and free space before downloading. Check OS disk/pagefile separately. Do not delete blobs directly. `ollama rm exact-tag` only after approval; shared layers can reduce reclaimed space. `ollama stop exact-tag` frees model memory, not disk.

## Manual benchmark
Start exact installed model: `ollama run MODEL` (add `--think=false` only if supported).
Inside chat, run separate lines:
```text
/clear
/set verbose
/set parameter num_ctx 4096
/set parameter temperature 0
/set parameter num_predict 512
```
For thinking-capable models use `/set nothink` if supported. Paste exact fixed coding or general prompt from assets. Capture verbose metrics, `ollama ps` and GPU query above while active or immediately after. Use `/clear` between repeats, noting it does not guarantee cache removal. For new context repeat; check actual context. `/bye` exits chat. If CLI directives differ by version, check `/?` or use API. Prefer sanitized text exports over screenshot if possible.

## Automatic benchmark (Python 3.9+, standard library)
From extracted skill folder on target computer:
```powershell
python scripts/benchmark.py --models MODEL_TAG_A MODEL_TAG_B --contexts 4096 8192 --output results.json
```
Replace MODEL_TAG_A and MODEL_TAG_B with exact installed model tags selected for the current machine (one tag is also valid). macOS/Linux: replace python with python3. Specify `--workload general` for general chat test. Specify `--allow-hybrid` only for an intentional CPU/GPU boundary test; default stops escalation if a dedicated GPU model is split. Use `--cpu-only` for an explicitly CPU-only machine and lower contexts. Use `--min-free-gib` only after reviewing storage. `--model-dir` should point to confirmed server model directory; if omitted uses shell OLLAMA_MODELS or ~/.ollama/models if present. `--runs 3` is default; choose 1 for smoke test. Existing output files are not overwritten.

Run discovery first; script refuses nonempty /api/ps at startup. If a pre-existing model is loaded, request one approval before stopping it, otherwise report the blocker. Do not stop unrelated models automatically. It loads only local installed models and unloads its selected model between context configurations. It records partial results after each case. In automatic mode read results.json directly via the permitted local tools; in manual mode ask for one upload for interpretation. Check `ollama ps` after an interrupted run; unload only the model loaded by this benchmark if still loaded. Do not require Python for a CLI-only manual benchmark; if the user wants the automatic runner and Python is missing, follow the consent-controlled prerequisite workflow.

Official installation: https://ollama.com/download. API docs: https://docs.ollama.com/api/generate and https://docs.ollama.com/api/ps.
