# Mooncake TCP — W1

## Configuration
- Model: ibm-granite/granite-4.0-h-tiny
- Topology: 2 prefill + 2 decode workers
- TP=2, EP=2 per worker
- KV transfer: Mooncake TCP (`mooncake_tcp`)
- Request plane: TCP
- Workload: W1, 16 sessions / 52 requests
- AIPerf concurrency: 4
- GPU telemetry: disabled

## Results

| Metric | Result |
|---|---:|
| Completed requests | 52 / 52 |
| Request errors | 0 |
| Request throughput | 2.41 req/s |
| Input throughput | 27,402.67 tok/s |
| Output throughput | 115.49 tok/s |
| TTFT avg | 3,405.28 ms |
| TTFT p50 | 3,942.33 ms |
| TTFT p90 | 5,530.13 ms |
| Request latency avg | 3,730.73 ms |
| Request latency p50 | 4,252.00 ms |
| ITL avg | 6.92 ms |
| ITL p50 | 6.69 ms |
| Cache read | 309,756 tokens (52.30%) |
| Completion tokens | 2,496 |
| Benchmark duration | 21.61 sec |

## Comparison caveat

The historical Run_06 NIXL W1 baseline used the NATS request plane,
whereas this Mooncake TCP run used the TCP request plane to match
the active frontend. Treat the comparison as indicative, not as
a perfectly controlled transfer-backend-only comparison.

Raw AIPerf exports and run logs are preserved in this directory.
