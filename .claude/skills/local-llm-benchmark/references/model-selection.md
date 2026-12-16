# Hardware-aware selection

Use purpose and memory capacity jointly. Start with smallest useful model, then move up only after measuring. Approximate Q4 weight bytes = parameters × 0.5 plus metadata/other higher precision tensors; actual tag size and runtime overhead matter. Allow space for context/KV cache and OS. These candidate bands are not guarantees.

| Dedicated VRAM | Initial dense Q4 candidate |
|---|---|
| 4 GiB | 0.5–3B |
| 6 GiB | 1–4B |
| 8 GiB | 3–8B |
| 12 GiB | 4–14B (upper boundary may offload) |
| 16 GiB | 7–14B |
| 24 GiB | 14–32B (check headroom) |
| 32 GiB | 14–32B |
| 48+ GiB | 32B; 70B selectively, size/context permitting |

Unified memory: use OS memory pressure, actual available RAM and model overhead. For 8 GiB Apple Silicon start 0.5–3B; for 16 GiB start 3–8B Q4. CPU-only: start 0.5–3B and test; speed depends on memory bandwidth. Do not assume shared Windows memory is equivalent to dedicated VRAM.

Select candidates by workload: general multilingual chat, coding, or reasoning. Disable thinking where supported for comparable throughput tests. Choose specific families, sizes and tags based on the current user’s hardware, intended workload, existing installations and verified model metadata; do not prescribe a historical model shortlist. Use installed models and verify tag metadata via ollama show, /api/show, and official model pages. Avoid cloud variants and unknown remote models. Record digest and quantization. For MoE distinguish total stored weights from active parameters. Fine-tuning memory is separate from inference; do not claim training fits.

Check free disk on model volume before each download; include estimated download size, headroom, possible temporary files and Windows pagefile. Do not keep overlapping models solely for testing. Suggest cleanup only after reporting and explicit user approval.
