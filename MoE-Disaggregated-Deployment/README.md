# Final Benchmark Results

## **Final Benchmark Results**

All latency values are in milliseconds (ms). Throughput is measured in requests/s and tokens/s.

### **W1 — Tool & Subagent Graph**

16 sessions · 52 requests · Concurrency 4

| Configuration                                | Req/s    | Output tok/s | TTFT Avg | TTFT P50 | TTFT P90 | Request Latency Avg | Latency P50  | Latency P90 | ITL Avg | ITL P50 | Cache Read % |
| -------------------------------------------- | -------- | ------------ | -------- | -------- | -------- | ------------------- | ------------ | ----------- | ------- | ------- | ------------ |
| Baseline (4× TP1)                            | 4.35     | 208.64       | 729.76   | 678.27   | 1,128.16 | 1,862.76            | 1,546.73     | 3,095.73    | 24.11   | 19.39   | 13.31%       |
| HiCache DRAM                                 | 2.48     | 119.09       | 1,460.83 | 687.16   | 3,666.92 | 2,993.07            | 1,367.34     | 9,814.34    | 32.60   | 7.73    | 12.62%       |
| NIXL P/D Disaggregation (1P1D)               | 1.37     | 65.84        | 5,883.02 | 5,650.48 | 9,984.36 | 6,151.12            | 5,913.20     | 10,249.14   | 5.71    | 5.59    | 1.55%        |
| Dynamo Prefix-Aware Routing (1P1D)           | **4.82** | **230.66**   | 783.90   | 712.83   | 1,163.50 | **1,553.43**        | **1,437.04** | 2,386.54    | 16.55   | 10.69   | 26.51%       |
| Multi-GPU EP Disaggregation (2P2D, TP2, EP2) | 1.61     | 77.36        | 4,892.32 | 5,473.48 | 7,364.31 | 5,209.60            | 5,796.15     | 7,687.30    | 6.75    | 6.47    | **52.42%**   |
| Mooncake TCP (2P2D, TP2, EP2)                | 2.41     | 115.49       | 3,405.28 | 3,942.33 | 5,530.13 | 3,730.73            | 4,252.00     | 5,846.87    | 6.92    | 6.69    | 52.30%       |

### **W2 — Shared-Prefix Workload**

64 sessions · 64 requests · Concurrency 8

| Configuration                                | Req/s     | Output tok/s | TTFT Avg   | TTFT P50   | TTFT P90 | Request Latency Avg | Latency P50 | Latency P90 | ITL Avg  | ITL P50  | Cache Read % |
| -------------------------------------------- | --------- | ------------ | ---------- | ---------- | -------- | ------------------- | ----------- | ----------- | -------- | -------- | ------------ |
| Baseline (4× TP1)                            | **12.83** | **611.52**   | **148.00** | **112.99** | 332.03   | **595.17**          | 564.71      | 737.46      | 9.60     | 9.61     | 69.64%       |
| HiCache DRAM                                 | 11.67     | 549.04       | 190.90     | 138.45     | 474.49   | 661.29              | 595.05      | 867.40      | 10.18    | 9.76     | 64.66%       |
| NIXL P/D Disaggregation (1P1D)               | 4.64      | 222.03       | 1,295.83   | 1,231.53   | 1,445.02 | 1,643.19            | 1,578.42    | 1,763.94    | **7.41** | **7.48** | **72.02%**   |
| Dynamo Prefix-Aware Routing (1P1D)           | 11.98     | 575.18       | 283.08     | 222.45     | 496.55   | 654.90              | **592.61**  | 858.33      | 7.91     | 7.75     | 59.69%       |
| Multi-GPU EP Disaggregation (2P2D, TP2, EP2) | 5.10      | 241.67       | 1,117.35   | 914.73     | 2,030.93 | 1,499.21            | 1,305.50    | 2,406.42    | 8.23     | 8.34     | 71.71%       |

### **W3 — Concurrency Burst Sweep**

128 sessions · 128 requests per configuration · Concurrency 1, 2, 4, 8, 16, 32

**Request throughput and output token throughput**

Each cell: `Request throughput (req/s) / Output throughput (tok/s)`.

| Concurrency | Baseline (4× TP1) | HiCache DRAM     | NIXL P/D Disaggregation (1P1D) | Dynamo Prefix-Aware Routing (1P1D) | Multi-GPU EP Disaggregation (2P2D, TP2, EP2) |
| ----------- | ----------------- | ---------------- | ------------------------------ | ---------------------------------- | -------------------------------------------- |
| 1           | 2.06 / 128.73     | 2.00 / 126.71    | 1.55 / 97.85                   | 1.97 / 124.41                      | 1.40 / 87.62                                 |
| 2           | 4.08 / 256.82     | 4.27 / 269.73    | 2.75 / 173.71                  | 4.24 / 263.94                      | 2.38 / 150.24                                |
| 4           | 8.02 / 501.51     | 8.58 / 538.40    | 4.37 / 272.88\*                | 8.23 / 519.82                      | 4.66 / 292.99                                |
| 8           | 10.31 / 644.72    | 11.41 / 721.22   | 5.56 / 350.71                  | 10.78 / 679.31                     | 7.45 / 472.84                                |
| 16          | 13.70 / 871.41    | 15.26 / 956.55   | 5.50 / 347.12                  | 15.03 / 948.74                     | 9.26 / 586.76                                |
| 32          | 14.79 / 918.31    | 17.19 / 1,080.64 | 4.98 / 314.30                  | **20.08 / 1,258.40**               | 5.58 / 350.06                                |

**Request latency**

Each cell: `Average / P50 / P90` (ms).

| Concurrency | Baseline (4× TP1)     | HiCache DRAM          | NIXL P/D Disaggregation (1P1D) | Dynamo Prefix-Aware Routing (1P1D) | Multi-GPU EP Disaggregation (2P2D, TP2, EP2) |
| ----------- | --------------------- | --------------------- | ------------------------------ | ---------------------------------- | -------------------------------------------- |
| 1           | 482 / 490 / 493       | 496 / 500 / 508       | 641 / 642 / 661                | 505 / 509 / 519                    | 709 / 723 / 730                              |
| 2           | 485 / 490 / 494       | 463 / 468 / 472       | 723 / 737 / 754                | 467 / 466 / 502                    | 837 / 825 / 844                              |
| 4           | 489 / 492 / 497       | 457 / 458 / 469       | 900 / 888 / 989                | 477 / 489 / 499                    | 849 / 872 / 941                              |
| 8           | 756 / 759 / 908       | 687 / 686 / 757       | 1,403 / 1,374 / 1,450          | 724 / 730 / 792                    | 1,047 / 1,032 / 1,143                        |
| 16          | 1,136 / 1,143 / 1,319 | 1,015 / 1,023 / 1,204 | 2,740 / 2,746 / 2,916          | 1,026 / 1,018 / 1,211              | 1,645 / 1,602 / 1,815                        |
| 32          | 1,984 / 1,954 / 2,695 | 1,638 / 1,642 / 2,295 | 5,637 / 5,850 / 6,789          | **1,446 / 1,293 / 2,141**          | 5,378 / 5,992 / 7,169                        |

**TTFT and inter-token latency**

Each cell: `TTFT average / ITL average` (ms).

| Concurrency | Baseline (4× TP1) | HiCache DRAM   | NIXL P/D Disaggregation (1P1D) | Dynamo Prefix-Aware Routing (1P1D) | Multi-GPU EP Disaggregation (2P2D, TP2, EP2) |
| ----------- | ----------------- | -------------- | ------------------------------ | ---------------------------------- | -------------------------------------------- |
| 1           | 139.62 / 5.55     | 153.18 / 5.50  | 298.56 / 5.51                  | 159.83 / 5.54                      | 313.46 / 6.43                                |
| 2           | 139.11 / 5.57     | 119.28 / 5.53  | 318.02 / 6.51                  | 128.07 / 5.49                      | 362.08 / 7.63                                |
| 4           | 139.43 / 5.69     | 109.76 / 5.62  | 358.77 / 8.80                  | 130.81 / 5.56                      | 329.00 / 8.39                                |
| 8           | 153.97 / 9.73     | 121.40 / 9.13  | 803.86 / 9.65                  | 170.06 / 8.93                      | 441.91 / 9.68                                |
| 16          | 246.56 / 14.22    | 179.25 / 13.52 | 2,141.79 / 9.64                | 195.29 / 13.40                     | 995.19 / 10.41                               |
| 32          | 1,087.83 / 14.71  | 875.77 / 12.31 | 5,046.75 / 9.49                | 636.48 / 13.12                     | 4,814.25 / 9.13                              |

**Notes:**

- `Cache Read %` = cache-read tokens / prompt tokens × 100.
- Mooncake TCP was benchmarked only on W1; W2 and W3 are not available.
- NIXL P/D concurrency 4 had one invalid inference response (127/128 valid responses), despite the benchmark export reporting completion.
- Mooncake TCP and Run_06 use different request planes; their comparison is indicative, not a controlled transfer-backend-only comparison.
- Bold values highlight the best observed result within the respective workload/metric.
