# Sparse MoE Disaggregated Serving Benchmark — Core Spec

Single-instance distributed inference benchmark on **4× NVIDIA RTX 3090 (96 GB VRAM, SM 8.6)**, **128–256 GB Host DRAM**, and local NVMe. Scope is strictly **Sparse MoE disaggregated serving** (`Granite-4.0-H-Tiny`), isolating four mechanics: **P/D KV-state handoff, prefix-aware routing, 3-tier KV caching, and multi-GPU worker orchestration**.

---

## 1. Model, Precision & Topologies

* **Target Model:** `Granite-4.0-H-Tiny`
* **Precision:** **INT4 (AWQ)** primary, **BF16** baseline (no FP8 on Ampere SM 8.6)
* **Topologies:** `1P1D`, `2P2D`, `1P1D (EP=2)`, and worker allocation across all 4 GPUs
* **Runtime Stack:** Single container image bundling CUDA, **SGLang** (execution + KV-cache management), **NVIDIA Dynamo** (router + prefix tracking), **NCCL** (multi-GPU collectives), and local TCP/shared-memory communication.

---

## 2. Core Architecture

### P/D KV-State Handoff

Transfers intermediate KV states from Prefill to Decode workers running as independent local processes:

1. **TCP/IP (Primary):** Localhost socket-based KV-state transfer.
2. **Host Shared Memory:** Shared-memory data exchange between local worker processes.
3. **NCCL:** Multi-GPU collective communication using the available host-staged path.

### Prefix-Aware Routing (NVIDIA Dynamo)

* Unified ingress router handling request lifecycle, prefix-cache metadata, and deterministic routing to workers holding reusable L1/L2/L3 KV state.

### 3-Tier KV Cache Hierarchy

1. **L1 VRAM:** Per-GPU active KV pool (`layer_first` layout).
2. **L2 HiCache DRAM:** Host RAM pool with `write_back` eviction and host-memory staging for cold-page offload and reload.
3. **L3 Shared Host Memory:** Shared host RAM pool for cross-worker prefix lookup and prefetching, implemented using shared memory or memory-mapped files.

### Worker Orchestration

* **Process Management:** Independent local worker processes with explicit GPU assignment and lifecycle management.
* **Communication:** Local TCP sockets, host shared memory, and NCCL host-staged collectives.
* **Storage:** Local NVMe for model weights and checkpoints.
* **Monitoring:** Worker health, active requests, queue depth, GPU allocation, and process startup/shutdown metrics.

---

## 3. Workloads (AgentX Suite)

| ID | Workload | Stress Profile |
| --- | --- | --- |
| **W1** | Tool & Subagent Graph | 16K–32K context, nested tool calls, subagent branches, dynamic response delays |
| **W2** | 75% Shared Prefix Sweep | High-density prompt prefix reuse across multi-turn agent loops |
| **W3** | Concurrency Burst Sweep | 1 → 32 concurrent streams stressing VRAM, host-memory caching, worker queues, and P/D communication |

---

## 4. Incremental Experiment Matrix (7 Runs × 3 Workloads = 21 Runs)

Each workload (`W1`, `W2`, `W3`) executes the same 7-step additive ablation:

| Run | Configuration Added | Optimization Isolated |
| --- | --- | --- |
| **Run_00** | Baseline (BF16, L1 VRAM only) | Unoptimized reference |
| **Run_01** | + INT4 AWQ Quantization | VRAM footprint & throughput baseline |
| **Run_02** | + L2 HiCache DRAM (`write_back`) | Host-memory tiering & cold-page offload |
| **Run_03** | + L3 Shared Host-Memory Pool | Cross-worker prefix sharing & prefetch |
| **Run_04** | + P/D KV-State Handoff (TCP / Shared Memory) | Disaggregated KV transfer |
| **Run_05** | + Dynamo Prefix-Aware Routing | Cache-locality routing gain |
| **Run_06** | + EP=2 & NCCL Host-Staged Communication | Expert-parallel execution and distributed worker performance |

---

## 5. Telemetry & Reporting

All 21 runs log to a single workbook (`SparseMoE_Benchmark_Report.xlsx` — `Summary` + `Runs` tabs stacked by W1/W2/W3):

* **Latency:** TTFT (`P50`, `P90`, `P99` ms), ITL (`P90`, `P99` ms), P/D handoff latency (ms).
* **Throughput:** Prefill tok/s/GPU, Decode tok/s/GPU, system RPS, handoff bandwidth (GB/s).
* **Cache Efficiency:** L1, L2, L3 hit rates (%) and Global Hit Rate (deduplicated lookup-level hits / total cache lookups × 100).
* **Communication:** Handoff latency, bandwidth, transfer size, active mode (`TCP` / `Shared Memory`), NCCL collective latency, and communication mode (`Host-Staged`).
* **Worker Orchestration:** Active worker processes, GPU allocation, queue depth, worker startup/shutdown latency, and request distribution.

---

## 6. Acceptance Criteria

1. **Zero-Corruption Handoff:** `Granite-4.0-H-Tiny` (INT4) completes multi-turn disaggregated P/D inference with zero generation corruption across TCP and host shared-memory KV-state transfers.
2. **Cache Hit Target:** L2 HiCache DRAM (`write_back`) + L3 Shared Host-Memory Pool achieves **>80% global cache hit rate** on W2 with measurable TTFT reduction over Run_01.
3. **Distributed Execution:** EP=2 and multi-GPU worker configurations complete correctly using NCCL host-staged communication, with communication mode and performance overhead explicitly recorded.
4. **Worker Stability:** Local worker processes support all tested configurations without request loss, scheduling deadlocks, or repeated model-weight downloads.
5. **Complete Data Capture:** All 21 experiment combinations (3 Workloads × 7 Runs) populated in `SparseMoE_Benchmark_Report.xlsx`, with unsupported metrics marked N/A.
