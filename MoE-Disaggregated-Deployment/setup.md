GPUs:-
4×3090
96 GB aggregate VRAM

Host memory:-
629 GB
AMD EPYC 7663

Model
ibm-granite/granite-4.0-h-tiny

Precision
BF16

Runtime architecture
- SGLang -> inference execution and KV management.
- NVIDIA Dynamo -> frontend and request routing.
- NIXL / Mooncake TCP -> P/D KV-state transfer.
- NCCL -> multi-GPU collectives.
- etcd, NATS and ZMQ -> component discovery, message sending and event publishing
- NVIDIA AIPerf 0.15.0 — benchmarking.
  
Ubuntu 24.04.5 · NVIDIA driver 595.104.02 · CUDA 13.2
