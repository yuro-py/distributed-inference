#!/usr/bin/env python3
"""
Plot all Experiment 1 and Experiment 2 results of the B300 / DeepSeek-V4 repo.

Run from the directory that CONTAINS the unzipped repo folder
(e.g. the folder holding B300-DeepSeek-V4-Optimization-main/), not from inside it:

    python plot_results.py

PNGs are written to the current directory. Requires: matplotlib, numpy.
"""
import csv
import glob
import json
import os
import re
import sys
import zipfile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import NullFormatter, ScalarFormatter

OUT = os.getcwd()
plt.rcParams.update({
    "figure.dpi": 100, "savefig.dpi": 150, "font.size": 9,
    "axes.grid": True, "grid.alpha": 0.3, "axes.axisbelow": True,
})

# ----------------------------------------------------------------------------
# Locate results/
# ----------------------------------------------------------------------------
def find_results():
    cands = [os.path.join(OUT, "results")]
    cands += sorted(glob.glob(os.path.join(OUT, "*", "results")))
    cands += sorted(glob.glob(os.path.join(OUT, "*", "*", "results")))
    for c in cands:
        if os.path.isdir(os.path.join(c, "exp1")) or os.path.isdir(os.path.join(c, "exp2")):
            return c
    sys.exit("Could not find a results/ directory (with exp1/ or exp2/) under " + OUT)


RES = find_results()
print(f"[info] results dir : {RES}")
print(f"[info] output dir  : {OUT}")


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"[saved] {name}")


def note_figure(text, name, title=""):
    fig, ax = plt.subplots(figsize=(8, 3))
    ax.axis("off")
    ax.set_title(title, fontsize=11)
    ax.text(0.5, 0.5, text, ha="center", va="center", fontsize=10, wrap=True)
    save(fig, name)


# ----------------------------------------------------------------------------
# Experiment 1 configs / styling
# ----------------------------------------------------------------------------
CFG_RE = re.compile(r"block(\d+)_topk(\d+)_(default|gvr)$")
RUN_RE = re.compile(r"(prefill|decode)_isl(\d+)_c(\d+)$")
PLANNED = [(b, k, p) for b in (128, 256) for k in (512, 1024, 2048) for p in ("default", "gvr")]
ISL_ALL = [2048, 8192, 16384, 32768]


def parse_cfg(name):
    m = CFG_RE.match(name)
    return (int(m.group(1)), int(m.group(2)), m.group(3)) if m else None


def cfg_label(c):
    return f"block{c[0]} | topk{c[1]} | {c[2]}"


def cfg_style(c):
    idx = PLANNED.index(c) if c in PLANNED else len(PLANNED)
    return dict(color=plt.get_cmap("tab20")(idx % 20),
                marker="o" if c[0] == 128 else "s",
                linestyle="-" if c[2] == "gvr" else "--")


def isl_lbl(isl):
    return f"{isl // 1024}K"


def load_exp1():
    data, meta = {}, {}
    for cdir in sorted(glob.glob(os.path.join(RES, "exp1", "block*"))):
        cfg = parse_cfg(os.path.basename(cdir))
        if not cfg or not os.path.isdir(cdir):
            continue
        data.setdefault(cfg, {})
        cj = os.path.join(cdir, "configuration.json")
        if os.path.isfile(cj) and not meta:
            try:
                meta = json.load(open(cj))
            except Exception:
                pass
        for rdir in glob.glob(os.path.join(cdir, "*")):
            m = RUN_RE.match(os.path.basename(rdir))
            jf = os.path.join(rdir, "profile_export_aiperf.json")
            if not m or not os.path.isfile(jf):
                continue
            try:
                data[cfg][(m.group(1), int(m.group(2)), int(m.group(3)))] = json.load(open(jf))
            except Exception as e:
                print(f"[warn] could not read {jf}: {e}")
    return data, meta


def metric(j, name, stat="avg"):
    v = j.get(name)
    if isinstance(v, dict) and v.get(stat) is not None:
        return float(v[stat])
    return None


def parse_dmon(path):
    """nvidia-smi dmon log -> dict of lists (pwr, sm, mem, fb)."""
    cols = {"pwr": [], "sm": [], "mem": [], "fb": []}
    if not os.path.isfile(path):
        return cols
    for line in open(path, errors="replace"):
        if line.startswith("#") or not line.strip():
            continue
        p = line.split()
        if len(p) < 13:
            continue
        def f(i):
            try:
                return float(p[i])
            except ValueError:
                return np.nan
        cols["pwr"].append(f(1)); cols["sm"].append(f(4))
        cols["mem"].append(f(5)); cols["fb"].append(f(12))
    return cols


# ----------------------------------------------------------------------------
# Generic plotting helpers (Experiment 1)
# ----------------------------------------------------------------------------
def line_panels(data, panels, suptitle, fname, normalize=False, ncols=None):
    """panels: list of (phase, conc, metric, stat, ylabel). x = ISL, one line per config."""
    n = len(panels)
    ncols = ncols or min(n, 3)
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(5.2 * ncols, 3.9 * nrows), squeeze=False)
    handles = {}
    for ax in axes.flat[n:]:
        ax.axis("off")
    for ax, (phase, c, mname, stat, ylabel) in zip(axes.flat, panels):
        for cfg in sorted(data):
            pts = sorted((isl, metric(j, mname, stat)) for (ph, isl, cc), j in data[cfg].items()
                         if ph == phase and cc == c and metric(j, mname, stat) is not None)
            if not pts:
                continue
            xs, ys = zip(*pts)
            if normalize:
                base = dict(pts).get(2048)
                if not base:
                    continue
                ys = [y / base for y in ys]
            h, = ax.plot(xs, ys, label=cfg_label(cfg), **cfg_style(cfg))
            handles[cfg_label(cfg)] = h
        ax.set_xscale("log", base=2)
        ax.set_xticks(ISL_ALL)
        ax.set_xticklabels([isl_lbl(i) for i in ISL_ALL])
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_xlabel("input sequence length (ISL)")
        ax.set_ylabel(("x vs ISL=2K  " if normalize else "") + ylabel if not normalize else f"{ylabel} (x vs ISL=2K)")
        ax.set_title(f"{phase}, concurrency c={c}")
        if normalize:
            ax.axhline(1.0, color="k", lw=0.6)
    fig.suptitle(suptitle, fontsize=12)
    if handles:
        fig.legend(handles.values(), handles.keys(), loc="lower center",
                   ncol=min(len(handles), 4), bbox_to_anchor=(0.5, -0.06), frameon=False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.96])
    save(fig, fname)


def grouped_bars(ax, data, cfgs, phase, mname, stat, ylabel, ref_map):
    groups = sorted({(isl, c) for cfg in cfgs for (ph, isl, c) in data[cfg] if ph == phase},
                    key=lambda t: (t[1], t[0]))
    groups = sorted(groups, key=lambda t: (t[0], t[1]))
    if not groups:
        ax.axis("off")
        return
    w = 0.8 / max(len(cfgs), 1)
    x = np.arange(len(groups))
    vals = {}
    for k, cfg in enumerate(cfgs):
        v = []
        for (isl, c) in groups:
            j = data[cfg].get((phase, isl, c))
            y = metric(j, mname, stat) if j else None
            v.append(np.nan if y is None else y)
        vals[cfg] = v
        ax.bar(x + (k - (len(cfgs) - 1) / 2) * w, v, w, label=cfg_label(cfg),
               color=cfg_style(cfg)["color"], edgecolor="k", linewidth=0.4)
    for cfg, ref in ref_map.items():
        if cfg not in vals or ref not in vals:
            continue
        k = cfgs.index(cfg)
        for gi in range(len(groups)):
            a, b = vals[cfg][gi], vals[ref][gi]
            if not (np.isnan(a) or np.isnan(b)) and b:
                ax.text(gi + (k - (len(cfgs) - 1) / 2) * w, a, f"{(a - b) / b * 100:+.1f}%",
                        ha="center", va="bottom", fontsize=6.5, rotation=90)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{isl_lbl(i)}\nc{c}" for i, c in groups])
    ax.set_ylabel(ylabel)
    ax.set_title(f"{phase}: {mname} ({stat})")


def compare_figure(data, cfgs, ref_map, suptitle, fname):
    if len(cfgs) < 2:
        note_figure("Not enough configs with data for this comparison.", fname, suptitle)
        return
    fig, axes = plt.subplots(2, 2, figsize=(15, 8.5))
    grouped_bars(axes[0, 0], data, cfgs, "prefill", "time_to_first_token", "avg", "TTFT avg (ms)  [lower = better]", ref_map)
    grouped_bars(axes[0, 1], data, cfgs, "decode", "inter_token_latency", "avg", "ITL avg (ms)  [lower = better]", ref_map)
    grouped_bars(axes[1, 0], data, cfgs, "prefill", "input_token_throughput", "avg", "input tokens/s  [higher = better]", ref_map)
    grouped_bars(axes[1, 1], data, cfgs, "decode", "output_token_throughput", "avg", "output tokens/s  [higher = better]", ref_map)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=min(len(l), 4), bbox_to_anchor=(0.5, -0.02), frameon=False)
    fig.suptitle(suptitle + "\n(% labels = change vs. reference config of the pair)", fontsize=12)
    fig.tight_layout(rect=[0, 0.04, 1, 0.94])
    save(fig, fname)


# ----------------------------------------------------------------------------
# EXPERIMENT 1
# ----------------------------------------------------------------------------
def exp1():
    data, meta = load_exp1()
    if not any(data.values()):
        print("[warn] no Experiment 1 aiperf results found")
        return
    sub = f"{meta.get('served_model', 'DeepSeek-V4')} on {meta.get('gpu', 'B300')}"
    pconc = sorted({c for d in data.values() for (ph, _, c) in d if ph == "prefill"})
    dconc = sorted({c for d in data.values() for (ph, _, c) in d if ph == "decode"})

    # --- coverage matrix: all planned configs x all planned points
    points = [("prefill", i, c) for i in ISL_ALL for c in (1, 4)] + \
             [("decode", i, c) for i in (2048, 8192, 32768) for c in (1, 8, 32)]
    cfgs = PLANNED + [c for c in data if c not in PLANNED]
    mat = np.array([[1.0 if (p in data.get(cfg, {})) else 0.0 for p in points] for cfg in cfgs])
    fig, ax = plt.subplots(figsize=(13, 5.8))
    ax.imshow(mat, cmap="RdYlGn", vmin=-0.3, vmax=1.3, aspect="auto")
    for r in range(mat.shape[0]):
        for c in range(mat.shape[1]):
            ax.text(c, r, "✓" if mat[r, c] else "·", ha="center", va="center", fontsize=9)
    ax.set_xticks(range(len(points)))
    ax.set_xticklabels([f"{ph[:3]} {isl_lbl(i)}\nc{c}" for ph, i, c in points], fontsize=7)
    ax.set_yticks(range(len(cfgs)))
    ax.set_yticklabels([cfg_label(c) + ("" if any(data.get(c, {}).values()) else "  (not run)") for c in cfgs])
    ax.grid(False)
    ax.set_title(f"Experiment 1 - result availability per config and benchmark point\n{sub}  (✓ = aiperf result present)")
    save(fig, "exp1_00_coverage_matrix.png")

    # --- 1a: Top-K dispatcher (default vs GVR)
    b128 = sorted(c for c in data if c[0] == 128 and data[c])
    ref = {c: (c[0], c[1], "default") for c in b128 if c[2] == "gvr" and (c[0], c[1], "default") in data}
    compare_figure(data, b128, ref, f"Exp 1a - Decode Top-K dispatcher: default vs GVR (block128)\n{sub}",
                   "exp1_a_topk_dispatcher.png")

    # --- 1b: KV block geometry 128 vs 256
    pairs = sorted({(c[1], c[2]) for c in data if (128, c[1], c[2]) in data and (256, c[1], c[2]) in data
                    and data[(128, c[1], c[2])] and data[(256, c[1], c[2])]})
    bcfgs = [(b, k, p) for (k, p) in pairs for b in (128, 256)]
    bref = {(256, k, p): (128, k, p) for (k, p) in pairs}
    compare_figure(data, bcfgs, bref, f"Exp 1b - KV block geometry: tokens_per_block 128 vs 256\n{sub}",
                   "exp1_b_block_geometry.png")

    # --- 1c: ISL scaling (normalised to ISL=2K) for prefill + decode
    panels = [("prefill", c, "time_to_first_token", "avg", "TTFT avg") for c in pconc] + \
             [("decode", c, "inter_token_latency", "avg", "ITL avg") for c in dconc]
    line_panels(data, panels, f"Exp 1c - context-length scaling, normalised to ISL=2K (TTFT for prefill, ITL for decode)\n{sub}",
                "exp1_c_isl_scaling_normalized.png", normalize=True, ncols=3)

    # --- 1d: pure prefill
    for stat in ("avg", "p99"):
        line_panels(data, [("prefill", c, "time_to_first_token", stat, f"TTFT {stat} (ms)") for c in pconc],
                    f"Exp 1d - pure prefill (OSL=1): TTFT {stat} vs ISL\n{sub}", f"exp1_d_prefill_ttft_{stat}.png")
    line_panels(data, [("prefill", c, "input_token_throughput", "avg", "input tokens/s") for c in pconc],
                f"Exp 1d - pure prefill (OSL=1): input-token throughput vs ISL\n{sub}", "exp1_d_prefill_input_throughput.png")
    line_panels(data, [("prefill", c, "request_latency", "avg", "request latency avg (ms)") for c in pconc],
                f"Exp 1d - pure prefill (OSL=1): request latency vs ISL\n{sub}", "exp1_d_prefill_request_latency.png")

    # --- 1e: pure decode
    for stat in ("avg", "p99"):
        line_panels(data, [("decode", c, "inter_token_latency", stat, f"ITL {stat} (ms)") for c in dconc],
                    f"Exp 1e - pure decode (OSL=256): inter-token latency {stat} vs ISL\n{sub}", f"exp1_e_decode_itl_{stat}.png")
    line_panels(data, [("decode", c, "output_token_throughput", "avg", "output tokens/s") for c in dconc],
                f"Exp 1e - pure decode: aggregate output throughput vs ISL\n{sub}", "exp1_e_decode_output_throughput.png")
    line_panels(data, [("decode", c, "output_token_throughput_per_user", "avg", "tokens/s/user") for c in dconc],
                f"Exp 1e - pure decode: per-user output throughput vs ISL\n{sub}", "exp1_e_decode_per_user_throughput.png")
    line_panels(data, [("decode", c, "time_to_first_token", "avg", "TTFT avg (ms)") for c in dconc],
                f"Exp 1e - decode runs: TTFT vs ISL (prefill cost inside decode runs)\n{sub}", "exp1_e_decode_ttft_avg.png")

    # --- GPU telemetry (nvidia-smi dmon) per config
    fig, axes = plt.subplots(4, 1, figsize=(12, 10), sharex=False)
    any_tel = False
    for cfg in sorted(data):
        d = parse_dmon(os.path.join(RES, "exp1", f"block{cfg[0]}_topk{cfg[1]}_{cfg[2]}", "nvidia_smi_dmon.log"))
        if not d["sm"]:
            continue
        any_tel = True
        for ax, key in zip(axes, ("pwr", "sm", "mem", "fb")):
            ax.plot(d[key], lw=0.9, label=cfg_label(cfg), color=cfg_style(cfg)["color"],
                    linestyle=cfg_style(cfg)["linestyle"])
    if any_tel:
        for ax, yl in zip(axes, ("power (W)", "SM util (%)", "mem util (%)", "framebuffer used (MB)")):
            ax.set_ylabel(yl)
        axes[-1].set_xlabel("dmon sample index (~1 s/sample)")
        axes[0].legend(ncol=2, fontsize=8)
        fig.suptitle(f"Exp 1 - GPU telemetry (nvidia-smi dmon) per config\n{sub}", fontsize=12)
        fig.tight_layout(rect=[0, 0, 1, 0.95])
        save(fig, "exp1_f_gpu_telemetry.png")
    else:
        plt.close(fig)


# ----------------------------------------------------------------------------
# EXPERIMENT 2
# ----------------------------------------------------------------------------
def read_csv_after(path, starts):
    """Skip tool-log preamble, return DictReader rows starting at the header line."""
    if not os.path.isfile(path):
        return []
    lines = open(path, errors="replace").read().splitlines()
    for i, l in enumerate(lines):
        if l.startswith(starts):
            return list(csv.DictReader(lines[i:]))
    return []


def fnum(x):
    try:
        return float(str(x).replace(",", ""))
    except Exception:
        return None


def short_kernel(name, n=64):
    s = re.sub(r"<.*>", "<…>", name) if len(name) > n else name
    s = s.strip() or name
    return s if len(s) <= n else s[: n - 1] + "…"


CATS = [
    ("Sparse attention / MLA / indexer", r"fmha|attention|mla|sparse|hca|indexer"),
    ("Top-K / sort", r"topk|top_k|radix|insertion|gvr|sort"),
    ("MoE / GEMM", r"bmm|gemm|nvjet|cutlass|blockwise|moe|expert|e2m1|grouped"),
    ("Norm / RoPE / quant", r"norm|rope|quant|fp8|fp4"),
    ("Communication (NCCL/AllReduce)", r"nccl|allreduce|all_reduce|allgather|reducescatter|oneshot|twoshot"),
    ("Memory / elementwise", r"copy|memcpy|memset|elementwise|fill|cat|transpose|index|scatter|gather"),
]


def categorize(name):
    low = name.lower()
    for label, rx in CATS:
        if re.search(rx, low):
            return label
    return "Other"


def exp2():
    e2 = os.path.join(RES, "exp2")
    if not os.path.isdir(e2):
        print("[warn] no exp2 dir")
        return
    nsys_dir = os.path.join(e2, "nsys") if os.path.isdir(os.path.join(e2, "nsys")) else e2

    # ---------------- load data
    kern = read_csv_after(os.path.join(nsys_dir, "cuda_gpu_kern_sum.csv"), "Time (%)")
    kern = [r for r in kern if fnum(r.get("Total Time (ns)")) is not None]
    api = [r for r in read_csv_after(os.path.join(nsys_dir, "cuda_api_sum.csv"), "Time (%)")
           if fnum(r.get("Total Time (ns)")) is not None]
    nvtx = [r for r in read_csv_after(os.path.join(nsys_dir, "nvtx_sum.csv"), "Time (%)")
            if fnum(r.get("Total Time (ns)")) is not None]
    dmon = parse_dmon(os.path.join(nsys_dir, "nvidia_smi_dmon.log"))

    ncu_files = {
        "smoke_ncu.csv (default clock control)": os.path.join(RES, "smoke", "smoke_ncu.csv"),
        "smoke_ncu_clock_none.csv (--clock-control none)": os.path.join(RES, "smoke", "smoke_ncu_clock_none.csv"),
        "exp2/ncu/app_replay_check.csv": os.path.join(e2, "ncu", "app_replay_check.csv"),
    }
    ncu_rows = {k: [r for r in read_csv_after(v, ('"ID"', "ID,")) if "Metric Name" in r]
                for k, v in ncu_files.items()}

    # ---------------- Exp 2 status matrix (computed from files)
    def text_of(path):
        return open(path, errors="replace").read() if os.path.isfile(path) else ""

    smoke_log = text_of(os.path.join(e2, "run_smoke.log"))
    ncu_log = text_of(os.path.join(e2, "run_ncu.log"))
    nsys_smoke = text_of(os.path.join(e2, "smoke", "nsys_smoke.log"))
    repz = os.path.join(e2, "ncu", "exp2_roofline_prefill.ncu-repz")
    repz_ok = os.path.isfile(repz) and zipfile.is_zipfile(repz)
    ncu_smoke_n = sum(len(v) for k, v in ncu_rows.items() if k.startswith("smoke"))
    kineto = [p for p in glob.glob(os.path.join(RES, "**", "*"), recursive=True)
              if re.search(r"kineto|\.pt\.trace|torch_trace", os.path.basename(p), re.I)]
    dcgm = [p for p in glob.glob(os.path.join(RES, "**", "*"), recursive=True)
            if re.search(r"dcgm", os.path.basename(p), re.I)]
    roof = [p for p in glob.glob(os.path.join(RES, "**", "*"), recursive=True)
            if re.search(r"roofline", os.path.basename(p), re.I) and not p.endswith(".ncu-repz")]

    G, O, R = "#a6d96a", "#fdae61", "#f46d43"
    rows = [
        ("A  Smoke test", "nsys on GEMM", "Yes" if "Generated" in nsys_smoke else "No", G if "Generated" in nsys_smoke else R,
         "nsys_smoke.log: .nsys-rep generated" if "Generated" in nsys_smoke else "no report generated"),
        ("A  Smoke test", "ncu on GEMM", "Partial" if ncu_smoke_n else "No", O if ncu_smoke_n else R,
         f"{ncu_smoke_n} metric rows" + ("; ERR_NVGPUCTRPERM flagged in run_smoke.log" if "ERR_NVGPUCTRPERM" in smoke_log else "")),
        ("B  nsys on server", "kernel / API / NVTX summaries", "Yes" if kern else "No", G if kern else R,
         f"{len(kern)} kernels, {len(api)} API rows, {len(nvtx)} NVTX ranges; .nsys-rep not in repo"),
        ("C  Scoped ncu", "roofline capture", "No", R,
         ("run_ncu.log: CalledProcessError; " if "CalledProcessError" in ncu_log else "") +
         f".ncu-repz {'valid' if repz_ok else 'not a valid archive'}; app_replay_check rows: {len(ncu_rows[list(ncu_files)[2]])}"),
        ("D  Fallback", "nsys kernel durations", "Yes" if kern else "No", G if kern else R, "same data as step B"),
        ("D  Fallback", "NVML / dmon telemetry", "Yes" if dmon["sm"] else "No", G if dmon["sm"] else R,
         f"{len(dmon['sm'])} dmon samples (exp2) + exp1 dmon logs"),
        ("D  Fallback", "DCGM telemetry", "Yes" if dcgm else "No", G if dcgm else R, "no DCGM files" if not dcgm else f"{len(dcgm)} files"),
        ("D  Fallback", "Kineto traces", "Yes" if kineto else "No", G if kineto else R,
         "no trace files saved (/start_profile returned 200 in nsys_server.log)" if not kineto else f"{len(kineto)} files"),
        ("D  Fallback", "analytical roofline", "Yes" if roof else "No", G if roof else R, "no output in results/" if not roof else f"{len(roof)} files"),
    ]
    fig, ax = plt.subplots(figsize=(14, 4.6))
    ax.axis("off")
    tbl = ax.table(cellText=[[a, b, c, d] for a, b, c, _, d in rows],
                   colLabels=["Step", "Component", "Results", "Detail"], cellLoc="left", loc="center",
                   colWidths=[0.15, 0.22, 0.08, 0.55])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.5)
    tbl.scale(1, 1.7)
    for i, r in enumerate(rows, start=1):
        tbl[i, 2].set_facecolor(r[3])
    for j in range(4):
        tbl[0, j].set_facecolor("#dddddd")
    ax.set_title("Experiment 2 - result availability per step (computed from files in results/exp2)", fontsize=11)
    save(fig, "exp2_00_status_matrix.png")

    # ---------------- 2A smoke ncu
    entries = []
    for label, rws in ncu_rows.items():
        for r in rws:
            v = fnum(r.get("Metric Value"))
            if v is not None:
                entries.append((label, r.get("Kernel Name", "?"), r["Metric Name"], v, r.get("Metric Unit", "")))
    if entries:
        metrics = sorted({e[2] for e in entries})
        series = sorted({(e[0], e[1]) for e in entries})
        fig, ax = plt.subplots(figsize=(9.5, 4.8))
        w = 0.8 / len(series)
        x = np.arange(len(metrics))
        for k, (lab, kn) in enumerate(series):
            vals = [next((e[3] for e in entries if e[0] == lab and e[1] == kn and e[2] == m), np.nan) for m in metrics]
            bars = ax.bar(x + (k - (len(series) - 1) / 2) * w, vals, w, label=f"{lab}\n{short_kernel(kn, 40)}",
                          edgecolor="k", linewidth=0.4)
            for b, v in zip(bars, vals):
                if not np.isnan(v):
                    ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.1f}", ha="center", va="bottom", fontsize=8)
        ax.set_xticks(x)
        ax.set_xticklabels([m.replace("__", "\n").replace(".pct_of_peak_sustained_elapsed", "") for m in metrics])
        ax.set_ylabel("% of peak sustained")
        ax.set_ylim(0, 105)
        empty = [k for k, v in ncu_rows.items() if not v and k.startswith("smoke")]
        ax.set_title("Exp 2a - ncu smoke test (GEMM kernel) on B300" +
                     (f"\nno metric rows (ncu failed): {', '.join(e.split(' ')[0] for e in empty)}" if empty else ""))
        ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=1, frameon=False)
        save(fig, "exp2_a_smoke_ncu.png")
    else:
        note_figure("No ncu metric rows were parsed from the smoke CSVs.", "exp2_a_smoke_ncu.png", "Exp 2a - ncu smoke test")

    # ---------------- 2B nsys plots
    if kern:
        tot = sum(fnum(r["Total Time (ns)"]) for r in kern)
        top = sorted(kern, key=lambda r: -fnum(r["Total Time (ns)"]))[:20]
        fig, ax = plt.subplots(figsize=(13, 7.5))
        ys = np.arange(len(top))[::-1]
        ax.barh(ys, [fnum(r["Total Time (ns)"]) / 1e6 for r in top], color="#4575b4", edgecolor="k", linewidth=0.4)
        ax.set_yticks(ys)
        ax.set_yticklabels([short_kernel(r["Name"]) for r in top], fontsize=7.5)
        for y, r in zip(ys, top):
            ax.text(fnum(r["Total Time (ns)"]) / 1e6, y,
                    f"  {fnum(r['Total Time (ns)']) / tot * 100:.1f}%  |  {int(fnum(r['Instances']))} calls  |  avg {fnum(r['Avg (ns)']) / 1e3:.1f} us",
                    va="center", fontsize=7)
        ax.set_xlabel("total GPU kernel time (ms)")
        ax.set_title(f"Exp 2b - top 20 GPU kernels by total time (nsys, captured window; {len(kern)} distinct kernels, {tot / 1e6:.1f} ms total)")
        ax.set_xlim(0, ax.get_xlim()[1] * 1.35)
        save(fig, "exp2_b_nsys_top_kernels.png")

        cat = {}
        for r in kern:
            c = categorize(r["Name"])
            cat[c] = cat.get(c, 0.0) + fnum(r["Total Time (ns)"])
        items = sorted(cat.items(), key=lambda kv: kv[1])
        fig, ax = plt.subplots(figsize=(9, 4.2))
        ax.barh([k for k, _ in items], [v / tot * 100 for _, v in items], color="#74add1", edgecolor="k", linewidth=0.4)
        for i, (_, v) in enumerate(items):
            ax.text(v / tot * 100, i, f" {v / tot * 100:.1f}%", va="center")
        ax.set_xlabel("% of total GPU kernel time")
        ax.set_title("Exp 2b - GPU time by kernel category (heuristic grouping by kernel name)")
        ax.set_xlim(0, max(v for _, v in items) / tot * 100 * 1.15)
        save(fig, "exp2_b_nsys_kernel_categories.png")

        fig, ax = plt.subplots(figsize=(9, 6))
        xs = [fnum(r["Instances"]) for r in kern]
        ys_ = [fnum(r["Avg (ns)"]) / 1e3 for r in kern]
        sz = [max(fnum(r["Total Time (ns)"]) / tot * 3000, 6) for r in kern]
        ax.scatter(xs, ys_, s=sz, alpha=0.6, edgecolor="k", linewidth=0.3)
        ax.set_xscale("log"); ax.set_yscale("log")
        for r in top[:8]:
            ax.annotate(short_kernel(r["Name"], 34), (fnum(r["Instances"]), fnum(r["Avg (ns)"]) / 1e3), fontsize=6.5,
                        xytext=(4, 4), textcoords="offset points")
        ax.set_xlabel("instances (launch count)")
        ax.set_ylabel("avg kernel duration (us)")
        ax.set_title("Exp 2b - kernel launch count vs. avg duration (bubble size = share of total GPU time)")
        save(fig, "exp2_b_nsys_launches_vs_duration.png")

    if api:
        top = sorted(api, key=lambda r: -fnum(r["Total Time (ns)"]))[:12]
        fig, ax = plt.subplots(figsize=(10, 5))
        ys = np.arange(len(top))[::-1]
        ax.barh(ys, [fnum(r["Total Time (ns)"]) / 1e6 for r in top], color="#d73027", edgecolor="k", linewidth=0.4)
        ax.set_yticks(ys)
        ax.set_yticklabels([r["Name"] for r in top])
        for y, r in zip(ys, top):
            ax.text(fnum(r["Total Time (ns)"]) / 1e6, y, f"  {r['Time (%)']}% | {int(fnum(r['Num Calls']))} calls", va="center", fontsize=7.5)
        ax.set_xlabel("total CPU-side API time (ms)")
        ax.set_title("Exp 2b - top CUDA API calls by total time (launch / scheduling overhead view)")
        ax.set_xlim(0, ax.get_xlim()[1] * 1.25)
        save(fig, "exp2_b_nsys_cuda_api.png")

    if nvtx:
        top = sorted(nvtx, key=lambda r: -fnum(r["Total Time (ns)"]))[:15]
        fig, ax = plt.subplots(figsize=(11, 6))
        ys = np.arange(len(top))[::-1]
        ax.barh(ys, [fnum(r["Total Time (ns)"]) / 1e6 for r in top], color="#1a9850", edgecolor="k", linewidth=0.4)
        ax.set_yticks(ys)
        ax.set_yticklabels([short_kernel(r["Range"], 55) for r in top], fontsize=8)
        for y, r in zip(ys, top):
            ax.text(fnum(r["Total Time (ns)"]) / 1e6, y,
                    f"  {r['Time (%)']}% | {int(fnum(r['Instances']))}x | avg {fnum(r['Avg (ns)']) / 1e6:.2f} ms", va="center", fontsize=7.5)
        ax.set_xlabel("total NVTX range time (ms)")
        ax.set_title("Exp 2b - top NVTX ranges (TensorRT-LLM executor loop)")
        ax.set_xlim(0, ax.get_xlim()[1] * 1.35)
        save(fig, "exp2_b_nsys_nvtx_ranges.png")

    # ---------------- 2C ncu roofline (status only: capture failed)
    note = ("ncu roofline capture produced no usable metrics.\n"
            + ("run_ncu.log ended with CalledProcessError (ncu exit status 9).\n" if "CalledProcessError" in ncu_log else "")
            + f"exp2_roofline_prefill.ncu-repz is {'a valid archive' if repz_ok else 'NOT a valid archive'}.\n"
            + "Roofline coordinates (TFLOP/s vs TB/s) cannot be plotted from the repo contents.")
    if not repz_ok:
        note_figure(note, "exp2_c_ncu_roofline_status.png", "Exp 2c - scoped ncu roofline capture")

    # ---------------- 2D fallback: NVML telemetry
    if dmon["sm"]:
        fig, axes = plt.subplots(4, 1, figsize=(11, 8.5), sharex=True)
        for ax, key, yl in zip(axes, ("pwr", "sm", "mem", "fb"),
                               ("power (W)", "SM util (%)", "mem util (%)", "framebuffer used (MB)")):
            ax.plot(dmon[key], lw=1)
            ax.set_ylabel(yl)
        axes[-1].set_xlabel("dmon sample index (~1 s/sample)")
        fig.suptitle("Exp 2d - NVML / nvidia-smi dmon telemetry during nsys-profiled server run", fontsize=12)
        fig.tight_layout(rect=[0, 0, 1, 0.96])
        save(fig, "exp2_d_fallback_nvml_telemetry.png")


if __name__ == "__main__":
    exp1()
    exp2()
    print("[done]")
