## Technical Rationale Behind Key Decisions

### 1. Why Run_03 (L3 Shared-Memory Cache) Was Excluded

The intended L3 shared-memory cache could not be implemented using the available SGLang `shm` backend. Its implementation was effectively a dummy allocator: reads returned `None`, existence checks returned `false`, and writes stored no data. The available `file` and Mooncake backends did not provide the intended shared host-memory L3 pool either.

Including this run would have produced misleading cache-performance results rather than a valid L3 comparison.

### 2. Why AIPerf + Custom DAG Workloads Instead of AgentX

We faced incompatibility with agentx's own aiperf fork and our own aiperf in the current environment.

AIPerf provided standardized serving-performance measurements, while custom DAG workloads allowed explicit control over nested agent-like execution graphs, branches, joins, shared prefixes and concurrency.

This separated workload orchestration from inference-server measurement and made comparisons across deployment configurations more reproducible.

### 3. Why Mooncake TCP Instead of Raw TCP

The objective was to evaluate a real KV-transfer implementation, not build and benchmark a custom socket-based transfer mechanism.

Mooncake provides an established KV-transfer system with a TCP transport option, allowing the experiment to evaluate an actual transfer backend while avoiding the need to implement memory management, transfer coordination and protocol handling from scratch.

Mooncake TCP was therefore retained as an alternative to the NIXL-based configuration. Its results are indicative, not a transport-only comparison, because the request-plane transport also differed.

### 4. Why the Final Scope Was Narrowed

The project prioritized experimentally verifiable inference infrastructure over implementing every originally proposed component.

Features without a working implementation or a valid measurement path were excluded rather than reported as successful experiments.
