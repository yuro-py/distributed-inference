# Architecture & Deployment Reference

![Banner](./banner.jpg)

## 1. System Overview

The project implements a **single-host, multi-GPU disaggregated inference architecture** for `ibm-granite/granite-4.0-h-tiny`.

It evaluates how inference performance changes when execution, KV-cache management, request routing and KV-state transfer are distributed across independent SGLang workers.

The deployment uses four NVIDIA RTX 3090 GPUs, with NVIDIA Dynamo coordinating inference requests and SGLang executing model inference.

### High-level architecture

```text
                         AIPerf / Custom DAG Workloads
                                      |
                                      | HTTP / OpenAI-compatible API
                                      v
                         +--------------------------+
                         |     NVIDIA Dynamo        |
                         |                          |
                         |  Frontend / Router       |
                         |  Worker Discovery        |
                         |  Prefix-Aware Routing    |
                         +------------+-------------+
                                      |
                           etcd      |      NATS
                         Discovery   |   Messaging /
                                     |   Infrastructure
                     +---------------+----------------+
                     |                                |
                     v                                v
              +-------------+                  +-------------+
              |  Prefill    |                  |   Decode    |
              |  SGLang     |                  |   SGLang    |
              |  Workers    |                  |   Workers   |
              +------+------+                  +------+------+
                     |                                |
                     |       KV-State Transfer        |
                     +--------------------------------+
                           NIXL / Mooncake TCP
                                      |
                         +------------+------------+
                         |                         |
                         v                         v
                   GPU / Host Memory         GPU / Host Memory
                         |                         |
                         +------------+------------+
                                      |
                              NCCL Collectives
                           (host-staged communication)

                     4 × NVIDIA RTX 3090 GPUs
```

The diagram represents the logical architecture. The actual worker topology depends on the selected experiment configuration.

## 2. Hardware and Runtime Environment

| Component | Validated Environment |
|---|---|
| Deployment | Single Vast.ai instance |
| GPUs | 4 × NVIDIA RTX 3090 |
| GPU memory | 24 GB per GPU (96 GB total) |
| GPU architecture | Ampere, SM 8.6 |
| CPU | AMD EPYC 7663 |
| Host memory | Approximately 629 GiB |
| Storage | Local NVMe |
| OS | Ubuntu 24.04.5 LTS |
| NVIDIA driver | 595.104.02 |
| CUDA toolkit | 13.2 |
| Model | `ibm-granite/granite-4.0-h-tiny` |
| Precision | BF16 |
| Inference runtime | SGLang |
| Orchestration and routing | NVIDIA Dynamo |
| Benchmarking | AIPerf 0.15.0 |

All experiments use the same model and BF16 precision to avoid introducing quantization as a confounding variable.

## 3. Component Responsibilities

| Component | Responsibility |
|---|---|
| **SGLang** | Model execution, inference scheduling, GPU memory management and KV-cache handling. |
| **NVIDIA Dynamo** | Request ingress, worker discovery, routing and prefix-aware scheduling. |
| **etcd** | Worker/service discovery and registration metadata. |
| **NATS** | Messaging infrastructure used by Dynamo. |
| **NIXL** | KV-state transfer between disaggregated inference workers. |
| **Mooncake** | Alternative KV-transfer implementation using its TCP transport. |
| **NCCL** | Multi-GPU collective communication. |
| **AIPerf** | Request generation, latency/throughput measurement and structured benchmark exports. |
| **Custom DAG workloads** | Reproducible agent-like request graphs, shared-prefix requests and concurrency testing. |

## 4. Worker Topologies

The project supports three principal worker arrangements.

### A. Aggregate inference — 4 × TP1

```text
Dynamo Frontend
      |
      +---- Worker 0 (GPU 0, TP1)
      +---- Worker 1 (GPU 1, TP1)
      +---- Worker 2 (GPU 2, TP1)
      +---- Worker 3 (GPU 3, TP1)
```

- Four independent SGLang workers.
- Each worker owns one GPU.
- Each worker runs the complete model with TP=1.
- Dynamo distributes incoming requests across available workers.
- No separate prefill/decode worker pools.

### B. Disaggregated inference — 1P1D

```text
                  Dynamo Frontend
                         |
                  Request Routing
                         |
              +----------+----------+
              |                     |
              v                     v
        Prefill Worker         Decode Worker
          (1 GPU)                (1 GPU)
              |                     ^
              +---- KV Transfer ----+
                     NIXL
```

- One prefill worker and one decode worker.
- Prefill computes prompt KV states.
- KV states are transferred to the decode worker.
- Decode generates output tokens.
- NIXL provides the KV-transfer mechanism.
- Run_05 additionally enables Dynamo prefix-aware routing.

### C. Disaggregated inference — 2P2D

```text
                    Dynamo Frontend
                           |
                  +--------+--------+
                  |                 |
                  v                 v
             Prefill Pool       Decode Pool
                  |                 |
            +-----+-----+     +-----+-----+
            |           |     |           |
           P0          P1    D0          D1
          TP2         TP2   TP2         TP2
          EP2         EP2   EP2         EP2
            |           |     |           |
            +-----------+-----+-----------+
                         |
                  KV-State Transfer
                    NIXL / Mooncake
```

- Two prefill workers and two decode workers.
- Each worker uses TP=2 and EP=2.
- Each worker occupies two GPUs.
- Two independent GPU pairs are used for the prefill and decode pools.
- NIXL or Mooncake TCP provides the KV-transfer backend.
- NCCL handles the multi-GPU collectives through the available host-staged communication path.

**Important:** TP=2 and EP=2 describe the worker's tensor-parallel and expert-parallel configuration. They are not four separate GPUs per worker.

## 5. Configuration Compatibility Matrix

| Configuration | Worker topology | KV transfer | Routing / caching | Status |
|---|---|---|---|---|
| Baseline (4× TP1) | 4 independent TP1 | None between P/D pools | Standard Dynamo routing, L1 | Benchmarked |
| HiCache DRAM | 4 independent TP1 | None between P/D pools | L1 + L2 DRAM | Benchmarked |
| NIXL P/D (1P1D) | 1 Prefill + 1 Decode | NIXL | Standard Dynamo routing | Benchmarked |
| Dynamo Prefix-Aware (1P1D) | 1 Prefill + 1 Decode | NIXL | KV-event-based prefix-aware routing | Benchmarked |
| Multi-GPU EP (2P2D) | 2 Prefill + 2 Decode, TP2/EP2 | NIXL | Multi-GPU execution | Benchmarked |
| Mooncake TCP (2P2D) | 2 Prefill + 2 Decode, TP2/EP2 | Mooncake TCP | Alternative transfer backend | W1 only |

### Compatibility constraints

- All validated configurations use the same BF16 model.
- The aggregate baseline uses independent TP1 workers rather than a single TP4 worker.
- The 1P1D topology uses separate prefill and decode workers.
- The 2P2D topology requires TP=2 and EP=2 per worker.
- NIXL and Mooncake TCP are alternative KV-transfer configurations, not interchangeable command-line flags for an otherwise identical deployment.
- Prefix-aware routing requires KV-event publishing from SGLang workers.
- HiCache DRAM is an L2 host-memory cache tier; the intended L3 shared-memory cache is excluded.
- Mooncake TCP was evaluated only on W1.

## 6. KV-Cache Architecture

The validated cache hierarchy contains two tiers.

```text
              SGLang Worker
                    |
                    v
          +--------------------+
          | L1: GPU VRAM       |
          | Active KV Cache    |
          +---------+----------+
                    |
              HiCache Eviction
                 write_back
                    |
                    v
          +--------------------+
          | L2: Host DRAM      |
          | HiCache Storage    |
          +--------------------+
```

| Tier | Storage | Implementation | Purpose |
|---|---|---|---|
| L1 | GPU VRAM | SGLang KV cache | Active inference KV states |
| L2 | Host DRAM | SGLang HiCache | Offload and reuse of KV pages |
| L3 | Shared host memory | Excluded | No validated functional implementation for the intended shared pool |

The cache hierarchy and P/D KV transfer solve different problems:

- **HiCache** manages KV-cache storage and reuse across memory tiers.
- **NIXL/Mooncake** transfer KV states between independent inference workers.
- **Dynamo prefix-aware routing** directs requests toward workers with reusable prefix state.

They should not be treated as interchangeable optimizations.

## 7. Communication Architecture

| Communication path | Technology | Role |
|---|---|---|
| Client → Dynamo | HTTP | Inference request ingress |
| Dynamo → workers | Request plane | Worker request dispatch |
| Dynamo → etcd | etcd client | Worker discovery |
| Dynamo ↔ NATS | NATS messaging | Infrastructure messaging |
| SGLang → Dynamo | ZMQ KV events | Prefix/cache awareness |
| Prefill → Decode | NIXL | KV-state transfer |
| Prefill → Decode | Mooncake TCP | Alternative KV-state transfer |
| GPU ↔ GPU | NCCL | Multi-GPU collectives |
| Worker ↔ Host memory | HiCache | KV offload/reload |

### Hardware compatibility limitations

The available instance did not expose a direct CUDA P2P path between the RTX 3090 GPUs. The validated multi-GPU communication path therefore used host-staged NCCL communication.

The project does not claim to validate:

- Direct CUDA P2P transfers.
- RDMA or InfiniBand.
- Soft-RoCE.
- UCX-CUDA direct GPU communication.
- Multi-node distributed inference.

Mooncake TCP is a TCP-based KV-transfer configuration; it is not evidence of RDMA or direct GPU-to-GPU transport.

## 8. Service Endpoints and Ports

The following endpoints distinguish the stable client-facing services from worker-internal communication.

| Service | Endpoint / Port | Purpose |
|---|---|---|
| Dynamo frontend | `127.0.0.1:8000` | Client-facing inference gateway |
| Dynamo model discovery | `GET /v1/models` | Verify registered model availability |
| SGLang worker HTTP | `:30000` | Worker HTTP service in the aggregate launch |
| Dynamo system/control port | `8081` | Configured system port |
| etcd client | `:2379` | Service discovery |
| NATS client | `:4222` | Messaging |
| SGLang KV-event publisher | `tcp://*:5558` | ZMQ KV-event publishing in Run_05 |

### Verified Dynamo endpoint

```bash
curl http://127.0.0.1:8000/v1/models
```

The registered model was:

```text
ibm-granite/granite-4.0-h-tiny
```

### Inference request endpoint

The Dynamo frontend is the client-facing gateway. The OpenAI-compatible chat-completions route is:

```text
POST http://127.0.0.1:8000/v1/chat/completions
```

Example:

```bash
curl http://127.0.0.1:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "ibm-granite/granite-4.0-h-tiny",
    "messages": [
      {"role": "user", "content": "Explain distributed inference briefly."}
    ],
    "max_tokens": 128
  }'
```

### Dynamic worker endpoints

Worker request-plane and bootstrap endpoints are dynamically allocated during worker startup. One observed registration advertised:

```text
Request plane: 172.17.0.3:40339
Bootstrap:     172.17.0.3:41381
```

These are observed runtime addresses, not fixed ports. They must be obtained from the active worker registration/logs rather than hardcoded into deployment documentation.

The same applies to internal endpoints when worker topology changes.

## 9. Prefix-Aware Routing Requirements

Run_05 requires SGLang workers to publish KV events so Dynamo can maintain cache-awareness information.

Required worker argument:

```bash
--kv-events-config '{"publisher":"zmq","topic":"kv-events","endpoint":"tcp://*:5558"}'
```

Without this configuration, the intended KV-aware routing behavior is not established; the router can fall back to FIFO-style worker selection.

The KV-event publisher is therefore a functional dependency of the prefix-aware experiment, not an optional monitoring feature.

## 10. Deployment and Lifecycle Model

The deployment is managed as independent local processes within one container.

```text
Instance Startup
      |
      v
Infrastructure Services
  - etcd
  - NATS
      |
      v
Dynamo Frontend
      |
      v
SGLang Worker Pool
      |
      v
Model Registration / Health Validation
      |
      v
AIPerf Workload Execution
      |
      v
Results Export
```

Infrastructure services and the Dynamo frontend should remain running between experiment stages unless a failure or configuration change requires a restart.

Only the relevant worker processes should be replaced when switching worker configurations.

There is no Kubernetes control plane, KEDA autoscaling layer, or multi-node orchestration in the validated deployment.

## 11. Benchmark Workloads

| Workload | Purpose | Execution |
|---|---|---|
| W1 — Tool & Subagent Graph | Agent-like DAG execution and long-context requests | 16 sessions, 52 requests, concurrency 4 |
| W2 — Shared-Prefix | Prefix reuse and cache-aware routing | 64 sessions, 64 requests, concurrency 8 |
| W3 — Concurrency Burst | Throughput and latency under increasing load | 128 sessions, 128 requests, concurrency 1–32 |

Custom DAG datasets provide deterministic, repeatable request graphs without requiring real external tool execution.

AIPerf measures serving behavior independently of the DAG workload-generation layer.

## 12. Explicitly Out of Scope

The following originally planned elements are not part of the validated architecture:

- Kubernetes deployment and orchestration.
- KEDA-based autoscaling.
- Multus, MacVLAN and NV-IPAM networking.
- Multi-node inference.
- Direct GPU P2P or RDMA-based KV transfer.
- UCX-CUDA direct communication.
- L3 shared-memory KV caching.
- FP8 and INT4/AWQ quantization.
- GPU kernel profiling and Nsight-based performance analysis.

These are not silently assumed to be supported merely because the underlying software ecosystem offers them.

---

## Architecture Summary

The project evaluates a four-GPU, single-host inference system built around SGLang and NVIDIA Dynamo.

Its central engineering dimensions are:

1. **Worker topology:** independent TP1 workers versus 1P1D and 2P2D disaggregation.
2. **KV-cache hierarchy:** GPU VRAM and host DRAM through HiCache.
3. **KV-state handoff:** NIXL versus Mooncake TCP.
4. **Request scheduling:** standard routing versus KV-event-driven prefix-aware routing.
5. **Multi-GPU execution:** TP2/EP2 workers using the available host-staged NCCL path.

The architecture is intentionally constrained to configurations that could be deployed and evaluated on the available hardware. The benchmark results measure the trade-offs between these configurations rather than assuming that greater distribution automatically produces better inference performance.
