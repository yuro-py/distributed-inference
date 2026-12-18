# Project Specification: 4× RTX 3090 LLM Distributed Inference Platform

## 1. Project Scope & Hardware Constraints

This specification defines a single-node, production-patterned LLM distributed serving platform across **4× NVIDIA RTX 3090 GPUs** (96 GB total VRAM) and **128–256 GB Host DRAM**. The system benchmarks three core technologies: **Hierarchical KV Cache Offloading**, **Pod-Native Disaggregated Prefill/Decode (P/D) State Transport**, and **KEDA Dynamic Autoscaling**.

### Target Hardware Adaptations
* **Precision Policy:** Native FP8 execution is removed due to lack of hardware support on Ampere (SM 8.6). All models, weights, activations, and KV caches use **INT4 (High Priority / AWQ)** or **BF16**.
* **Software-Based NIXL Data Plane:** Enterprise GPUDirect RDMA and NVSwitch hardware are replaced by a three-tier transport stack over pod-native secondary interfaces (`hostNetwork: false` via Multus CNI, MacVLAN, and NV-IPAM):
  1. **UCX-CUDA:** Primary high-speed intra-node GPU-to-GPU shared-memory/PCIe transport.
  2. **Soft-RoCE (`rdma_rxe`):** CPU-based software RDMA to validate RDMA control plane, GID mapping, and UCX verbs paths.
  3. **TCP/IP:** Reliable fallback transport.

---

## 2. Workload & Parallelism Topologies

The platform executes and profiles three distinct architectural dimensions:

| Dimension | Target Model | Primary Precision | Hardware Topologies | Core Architectural Focus |
| :--- | :--- | :--- | :--- | :--- |
| **1. Sparse MoE Disaggregation** | `thinkingmachines/Inkling-2-Mini` | **INT4** | 1P1D, 2P2D, 1P1D with **EP=2** | Unified NIXL P-to-D transfer of standard KV caches and SSM/Mamba linear recurrent states without latency spikes or generation corruption. |
| **2. Dense Disagg & Autoscaling** | `Qwen3-14B` | **INT4** / BF16 | 2P2D, 1P3D / 3P1D, Elastic 1→3 Workers | Multi-worker KV prefix routing, asymmetric P/D ratio tuning, and KEDA queue-depth autoscaling without pod deadlocks. |
| **3. Aggregated TP=4 vs. MLA** | `DeepSeek-V2-Lite` | **INT4** / BF16 | Aggregated **TP=4** vs. 1P1D (TP=1/2) | Low-rank latent KV compression ($c_t^{KV}$) impact on NIXL transport payload size and PCIe AllReduce overhead vs. standard GQA. |

---

## 3. Subsystem Architecture

### 3.1 Distributed Control Plane & Containerization
* **NVIDIA Dynamo:** Serves as the unified entry router for request lifecycle management, prefix cache tracking, and deterministic worker routing.
* **SGLang Engine:** Serves as the single backend execution engine for GQA, MLA, and MoE state extraction.
* **Container Delivery:** Standardized single reproducible base image containing CUDA runtime, SGLang, NVIDIA Dynamo runtime, NIXL/UCX libraries, and Mooncake client bindings.

### 3.2 Three-Tier KV Memory Hierarchy
1. **L1 VRAM Tier:** Active, high-speed per-GPU memory pool (`layer_first` layout).
2. **L2 HiCache DRAM Tier:** Local host RAM pool using **`write_back`** eviction (offloading cold pages over PCIe only upon L1 eviction) with GPU-assisted I/O kernels (`page_first_direct`).
3. **L3 Mooncake Cluster Pool:** Contiguous shared host memory pool enabling cross-worker prefix lookup and TP-rank consensus prefetching.

### 3.3 Kubernetes Orchestration & KEDA Autoscaling
* **Pod Networking:** Secondary pod interfaces using Multus CNI + MacVLAN + NV-IPAM with `hostNetwork: false`.
* **KEDA Autoscaling:** Scaled Object bound to custom Prometheus `PodMonitor` active queue-depth metrics, scaling workers elastically up to the physical 4-GPU ceiling (`maxReplicaCount`).
* **Checkpoint Cache:** Read-only local NVMe volume mounted across worker pods to eliminate checkpoint redownload delays during scale-out.

---

## 4. Workload Profiling & Metric Specification

### Shared Workload Scenarios (AgentX Suite)
* **W1 (AgentX Tool & Subagent Graph):** 16K–32K context windows, nested tool calls, subagent branches, and dynamic response delays.
* **W2 (75% Shared Prefix Reuse Sweep):** High-density prompt prefix sharing across multi-turn agent iterations.
* **W3 (Concurrency Burst Sweep):** Concurrency 1 to 32 streams under VRAM and bandwidth pressure.

### Shared Core Performance Telemetry

```
├── Latency Metrics
│   ├── TTFT (Time-to-First-Token): P50, P90, P99 (ms)
│   └── ITL (Inter-Token Latency): P90, P99 (ms)
├── Throughput Metrics
│   ├── Prefill Throughput: Prefill Tokens / sec / GPU
│   ├── Decode Throughput: Output Tokens / sec / GPU
│   └── System Output: Requests Per Second (RPS)
├── Cache Efficiency Metrics
│   ├── L1 VRAM Hit Rate (%)
│   ├── L2 HiCache DRAM Hit Rate (%)
│   ├── L3 Mooncake Shared Pool Hit Rate (%)
│   └── Global Cache Hit Rate (%): SUM(L1:L3)
└── NIXL Transport Telemetry
    ├── Transfer Latency (ms)
    ├── Bandwidth (GB/s)
    └── Active Mode (UCX-CUDA / Soft-RoCE / TCP)
```

---

## 5. Benchmark Reporting Architecture

All results log directly to a single flat workbook file: `InferenceX_AgentX_Benchmark_Report.xlsx`.

```
InferenceX_AgentX_Benchmark_Report.xlsx
├── Tab 1: Summary_Dashboard           <-- Full-stack comparisons across Dim 1-3
├── Tab 2: Dim1_Sparse_MoE             <-- Inkling-2-Mini (INT4)
├── Tab 3: Dim2_Dense_Disagg           <-- Qwen3-14B (INT4/BF16)
└── Tab 4: Dim3_Aggregated_MLA         <-- DeepSeek-V2-Lite (INT4/BF16)
```

### Standard Sheet Layout (Stacked Vertically Per Tab)
Each dimension sheet stacks three sections vertically for **W1**, **W2**, and **W3**. Each section tracks 7 incremental A/B runs:

* **Run_00:** Baseline (BF16, L1 VRAM Only)
* **Run_01:** + INT4 AWQ Quantization
* **Run_02:** + HiCache L2 Tiering (`write_back`)
* **Run_03:** + Mooncake L3 Shared Pool
* **Run_04:** + Soft-RoCE / UCX-CUDA Data Plane
* **Run_05:** + Dynamo Prefix Locality Routing
* **Run_06:** + Full Stack + Dimension Feature (`EP=2` / `KEDA` / `MLA`)

---

## 6. System Acceptance Criteria

1. **MoE Hybrid Handoff:** `Inkling-2-Mini` (INT4) serves multi-turn requests in disaggregated P/D mode with zero text corruption across Soft-RoCE/UCX state handoffs.
2. **Hierarchical KV Gain:** SGLang HiCache (`write_back`) + Mooncake L3 demonstrates >80% global cache hit rates under 75% prefix reuse stress, significantly reducing TTFT.
3. **MLA Payload Reduction:** Side-by-side profiling proves `DeepSeek-V2-Lite` (MLA) achieves lower NIXL transfer latency and smaller bandwidth usage than `Qwen3-14B` (GQA) over PCIe.
4. **Networking & Scaling Stability:** Disaggregated workers communicate exclusively over Multus/MacVLAN secondary interfaces using UCX/Soft-RoCE, while KEDA auto-scales replicas up to hardware limits without pod scheduling deadlocks or model re-downloads.
5. **Telemetry Artifacts:** Empirical metric data for all 63 experiment combinations (3 Dimensions × 3 Workloads × 7 Runs) is fully logged to `InferenceX_AgentX_Benchmark_Report.xlsx`.