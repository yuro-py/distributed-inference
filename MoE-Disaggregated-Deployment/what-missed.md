# Project Postmortem

## 1. Scope Changes

The original deployment plan was broader than what could be reliably implemented and validated on the available 4× RTX 3090 environment.

The project was revised to a **single-container, non-Kubernetes deployment** with host-staged communication.

The following components were deferred rather than treated as completed work:

- Kubernetes, KEDA, Multus, MacVLAN and NV-IPAM.
- Direct CUDA P2P and UCX-CUDA communication.
- Soft-RoCE/RDMA.
- The original 21-run validation matrix.
- A full NIXL/UCX transport comparison.

The validated scope focused on distributed inference, prefill/decode disaggregation, KV caching, prefix-aware routing, multi-GPU/EP inference and end-to-end benchmarking.

## 2. Implementation Issues and Corrections

### Deployment and orchestration

- The deployment architecture was simplified to avoid introducing Kubernetes and unrelated infrastructure into a single-machine experiment.
- Dynamo, etcd and NATS were kept running between experiment stages unless a failure or configuration change required a restart.
- An HTTP health-check failure on port `30000` was initially misleading: the SGLang worker was registered with Dynamo, but its request plane was handled through Dynamo. The port check alone was not evidence of a failed deployment.
- Aggregate TP=4 inference successfully loaded the BF16 model across all four GPUs and registered with Dynamo.

### Prefix-aware routing

- Enabling the relevant routing configuration alone does not establish that prefix-aware routing is actually being exercised.
- Run_05 required SGLang KV-event publishing so Dynamo could receive KV events and perform KV-aware/prefix-aware routing instead of falling back to FIFO routing.
- The required worker configuration was:

  `--kv-events-config '{"publisher":"zmq","topic":"kv-events","endpoint":"tcp://*:5558"}'`

### Workload generation

- The initial W2 dataset generator produced only **31.72% tokenized shared-prefix coverage** because the generated suffixes were too large.
- That dataset was discarded.
- W2 was regenerated using a 3,200-token shared prefix and bounded suffixes. Validation confirmed approximately **83.63% shared-prefix coverage** (3,203 of 3,830 tokens).
- W3 was then generated and validated with 128 sessions.

## 3. Benchmark Matrix Changes

The final validated configurations were:

| Configuration | Description |
|---|---|
| Baseline (4× TP1) | Four independent TP1 workers |
| HiCache DRAM | HiCache with DRAM write-back |
| NIXL P/D Disaggregation (1P1D) | One prefill and one decode worker |
| Dynamo Prefix-Aware Routing (1P1D) | 1P1D with prefix-aware routing |
| Multi-GPU EP Disaggregation (2P2D, TP2, EP2) | Two prefill and two decode workers |
| Mooncake TCP (2P2D, TP2, EP2) | Alternative TCP-based KV-transfer configuration; W1 only |

Two planned configurations were excluded from the validated matrix:

- **Run_01 — INT4/AWQ:** excluded from the final validated comparison.
- **Run_03 — L3 shared-memory cache:** excluded from the final validated comparison.

The final workload design was:

- **W1 — Tool & Subagent Graph:** 16 sessions, 52 requests, concurrency 4.
- **W2 — Shared-Prefix:** 64 sessions, 64 requests, concurrency 8.
- **W3 — Concurrency Burst:** 128 sessions and 128 requests per configuration, with concurrency from 1 to 32.

W1 and W2 are fixed-concurrency workloads; W3 is a concurrency sweep. Their results should not be interpreted as identical test conditions.

## 4. Benchmark and Reporting Issues

- AIPerf completion status alone was not sufficient to establish that every inference response was valid. Response-level validation was also necessary.
- In **Run_04, W3 at concurrency 4**, 127 of 128 responses were valid. One response produced an `InvalidInferenceResultError` because no parsed content response was available, despite AIPerf reporting `is_complete=true`.
- This run should be treated as having one invalid inference response, not as a completely clean 128/128 run.
- Cache-read percentage represents actual cache-read tokens divided by prompt tokens. It is not interchangeable with the workload's configured shared-prefix percentage.
- For example, W2's validated workload had approximately 83.63% shared-prefix coverage, while the Baseline run's actual cache-read ratio was approximately 59.69%.

## 5. Important Results and Limitations

The experiments did not establish that every additional inference component improves performance.

- **HiCache DRAM:** did not consistently improve performance across workloads.
- **NIXL P/D (1P1D):** showed substantial throughput and latency regressions compared with the aggregate baseline in these tests.
- **Dynamo Prefix-Aware Routing (1P1D):** performed particularly well on W1 and at high W3 concurrency, but did not outperform the baseline on W2.
- **Multi-GPU EP Disaggregation (2P2D):** completed functionally, but did not consistently outperform simpler serving configurations.
- **Mooncake TCP:** produced a valid W1 result, but its comparison against the NIXL configuration is indicative rather than a controlled transport-only comparison.

### Mooncake comparison caveat

The NIXL W1 configuration used NATS for the request plane, while Mooncake TCP used TCP for the request plane. Therefore, differences cannot be attributed exclusively to the KV-transfer backend.

Mooncake TCP was measured for W1 only; it should not be represented as having W2 or W3 results.

### NVIDIA Dynamo Sidecar Integration — Deferred

The Dynamo sidecar integration was investigated but excluded from the final deployment due to a protocol compatibility mismatch.

- Dynamo 1.7.1 documents its SGLang sidecar integration as experimental.
- Its compatibility documentation identifies the legacy `sglang.runtime.v1` protocol for Dynamo 1.7.0–1.7.1.
- The newer SGLang Rust server uses `sglang.api.v1`, introducing a breaking protocol change.

Rather than force an incompatible integration or introduce an unvalidated compatibility workaround, the project used the standard Dynamo frontend and worker integration.

**Status:** Investigated, not included in the validated benchmark architecture.

## 6. Final Status

The project produced a working multi-GPU inference test environment and a validated benchmark matrix covering aggregate serving, hierarchical caching, NIXL prefill/decode disaggregation, prefix-aware routing, multi-GPU EP disaggregation and a Mooncake TCP alternative.

The results are workload-specific. They demonstrate both the potential benefits and the overheads of distributed inference rather than establishing that disaggregation or additional infrastructure is universally faster.
