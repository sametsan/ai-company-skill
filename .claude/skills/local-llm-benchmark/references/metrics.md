# Metric interpretation

| Field | Meaning |
|---|---|
| total_duration | Server request duration, not exact network/client latency |
| load_duration | Runtime model load/setup; warm loads usually small |
| prompt_eval_count | Input tokens as reported by runner; cache semantics depend on version |
| prompt_eval_duration | Prefill duration |
| prompt_eval_rate | Reported input count / prefill seconds; cache-eligible, not necessarily uncached rate |
| eval_count | Generated tokens including reasoning when present |
| eval_duration | Decode duration |
| eval_rate | eval_count / eval_duration in seconds |
| context_length | Actual allocated token window; includes input and output budget |
| size / size_vram | Ollama reported total and GPU allocated bytes; ratio estimates placement |
| GPU utilization | Sampled active compute percentage, not placement |
| VRAM | Total device memory consumption, includes other apps |
| available RAM | System memory available for use, not GPU memory |
| TTFT | Client time to first streamed token; not measured by non-streaming script |
| done_reason | Stop/length/other; length flags potential truncation |

Missing value = null, never zero. API nanoseconds / 1e9 = seconds. MiB = bytes / 1048576. GiB = bytes / 1073741824. Percentage slowdown = 100 × (old-new)/old. Use sample standard deviation only with >=2 comparable readings. A 100% GPU allocation does not mean 100% active GPU. Faster decoding does not prove quality. Context allocation is not evidence that large documents were processed accurately. 
