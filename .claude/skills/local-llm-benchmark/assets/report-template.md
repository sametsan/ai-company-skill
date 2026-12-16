# Local LLM Benchmark — [date / device]

## Hardware & environment
OS, CPU, GPU(s), dedicated/unified memory, RAM, model and system volumes/free space, Ollama version, driver, backend (if known), test options, prompt ID and version.

## Results
| Model/digest/quantization | Requested/actual context | Cold load s | Warm median token/s | Warm SD | Output token count | Completion reason | GPU placement | Sample max VRAM MiB | Min available RAM MiB | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|

Include comparisons or charts only across the current machine’s tested model/context combinations for speed, memory, placement; preserve missing cells and failed/skipped rows. Highlight model/context pairs with verified full GPU placement. Separate cold, warm and cache effects. State whether readings are manual or API, sample count and monitoring limitations.

## Recommendations
Suggest model/context by workload, observed limits, storage management and whether further tests are necessary. Do not rank model quality from speed. Explicitly distinguish measured vs estimated. Include safe unload commands, deletion commands only if requested/approved. State that long-context accuracy and fine-tuning were not tested.
