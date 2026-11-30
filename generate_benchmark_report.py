#!/usr/bin/env python3
"""Generate the InferenceX / AgentX benchmark report workbook.

Requires:
    python -m pip install openpyxl

Run:
    python generate_benchmark_report.py

The workbook is written beside this script.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


OUTPUT_FILE = (
    Path(__file__).resolve().parent
    / "benchmarks"
    / "InferenceX_AgentX_Benchmark_Report.xlsx"
)

HEADERS = [
    "Run_ID",
    "Optimization_Layer",
    "Topology_Split",
    "TTFT_P50_ms",
    "TTFT_P90_ms",
    "TTFT_P99_ms",
    "ITL_P90_ms",
    "ITL_P99_ms",
    "Prefill_Tok_Sec_GPU",
    "Decode_Tok_Sec_GPU",
    "System_RPS",
    "L1_VRAM_Hit_Pct",
    "L2_HiCache_Hit_Pct",
    "L3_Mooncake_Hit_Pct",
    "Global_Cache_Hit_Pct",
    "NIXL_Latency_ms",
    "NIXL_BW_GBps",
    "Transport_Mode",
]

WORKLOADS = [
    "Workload W1: AgentX Tool & Subagent Graph (16K-32K Context)",
    "Workload W2: 75% Shared Prefix Reuse Sweep",
    "Workload W3: Concurrency Sweep (1-32 Streams)",
]

RUN_LAYERS = [
    "Baseline (BF16, L1 VRAM Only)",
    "+ INT4 AWQ Quantization",
    "+ HiCache L2 Tiering (write_back)",
    "+ Mooncake L3 Shared Pool",
    "+ Soft-RoCE / UCX-CUDA Data Plane",
    "+ Dynamo Prefix Locality Routing",
    "+ Full Stack + Dim Feature (EP=2 / KEDA / MLA)",
]

DIMENSIONS = [
    {
        "sheet": "Dim1_Sparse_MoE",
        "target": "thinkingmachines/Inkling-2-Mini @ INT4",
        "feature": "EP=2",
    },
    {
        "sheet": "Dim2_Dense_Disagg",
        "target": "Qwen3-14B @ INT4/BF16",
        "feature": "KEDA",
    },
    {
        "sheet": "Dim3_Aggregated_MLA",
        "target": "DeepSeek-V2-Lite @ INT4/BF16",
        "feature": "MLA",
    },
]

# The three section rows are recorded here as each dimension sheet is built.
RUN06_ROWS = {}

NAVY = "17365D"
BLUE = "1F4E78"
MID_BLUE = "4472C4"
LIGHT_BLUE = "D9EAF7"
SOFT_GREEN = "E2F0D9"
GRID = "D9E1F2"
WHITE = "FFFFFF"
DARK = "1F1F1F"

thin_gray = Side(style="thin", color=GRID)
grid_border = Border(
    left=thin_gray, right=thin_gray, top=thin_gray, bottom=thin_gray
)
banner_fill = PatternFill("solid", fgColor=NAVY)
header_fill = PatternFill("solid", fgColor=BLUE)
title_fill = PatternFill("solid", fgColor=NAVY)
run06_fill = PatternFill("solid", fgColor=SOFT_GREEN)
dashboard_workload_fill = PatternFill("solid", fgColor=LIGHT_BLUE)


def style_cell(cell, *, fill=None, font=None, alignment=None, number_format=None):
    """Apply the shared cell styling and light grid border."""
    cell.border = grid_border
    if fill is not None:
        cell.fill = fill
    if font is not None:
        cell.font = font
    if alignment is not None:
        cell.alignment = alignment
    if number_format is not None:
        cell.number_format = number_format


def set_metric_format(cell, header):
    """Set the display format for one numeric metric cell."""
    if header in {
        "TTFT_P50_ms",
        "TTFT_P90_ms",
        "TTFT_P99_ms",
        "ITL_P90_ms",
        "ITL_P99_ms",
    }:
        cell.number_format = "0.0"
    elif header in {"Prefill_Tok_Sec_GPU", "Decode_Tok_Sec_GPU"}:
        cell.number_format = "#,##0"
    elif header in {
        "L1_VRAM_Hit_Pct",
        "L2_HiCache_Hit_Pct",
        "L3_Mooncake_Hit_Pct",
        "Global_Cache_Hit_Pct",
    }:
        cell.number_format = "0.0%"
    elif header in {"System_RPS", "NIXL_Latency_ms", "NIXL_BW_GBps"}:
        cell.number_format = "0.00"


def autofit_columns(ws, max_width=52):
    """Size columns from their visible cell contents, with a readable cap."""
    merged_cells = set()
    for merged_range in ws.merged_cells.ranges:
        for row_cells in ws[merged_range.coord]:
            for cell in row_cells:
                merged_cells.add(cell.coordinate)

    widths = {}
    for row_cells in ws.iter_rows():
        for cell in row_cells:
            if cell.coordinate in merged_cells or cell.value is None:
                continue
            value = str(cell.value)
            column = cell.column_letter
            widths[column] = max(widths.get(column, 0), len(value))

    for column, content_width in widths.items():
        ws.column_dimensions[column].width = min(max(content_width + 2, 12), max_width)


def build_dimension_sheet(workbook, dimension):
    ws = workbook.create_sheet(dimension["sheet"])
    ws.sheet_view.showGridLines = True
    ws.sheet_properties.tabColor = MID_BLUE

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(HEADERS))
    title = ws.cell(
        row=1,
        column=1,
        value=f'{dimension["sheet"]} | Target: {dimension["target"]}',
    )
    style_cell(
        title,
        fill=title_fill,
        font=Font(name="Aptos Display", size=14, bold=True, color=WHITE),
        alignment=Alignment(horizontal="left", vertical="center"),
    )
    ws.row_dimensions[1].height = 26

    run06_rows = []
    first_banner_rows = (3, 13, 23)
    for workload_index, (workload, banner_row) in enumerate(
        zip(WORKLOADS, first_banner_rows)
    ):
        header_row = banner_row + 1
        first_data_row = banner_row + 2
        last_data_row = first_data_row + 6
        run06_row = last_data_row
        run06_rows.append(run06_row)

        ws.merge_cells(
            start_row=banner_row,
            start_column=1,
            end_row=banner_row,
            end_column=len(HEADERS),
        )
        banner = ws.cell(row=banner_row, column=1, value=workload)
        style_cell(
            banner,
            fill=banner_fill,
            font=Font(name="Aptos", size=11, bold=True, color=WHITE),
            alignment=Alignment(horizontal="left", vertical="center"),
        )
        ws.row_dimensions[banner_row].height = 22

        for column, header in enumerate(HEADERS, start=1):
            cell = ws.cell(row=header_row, column=column, value=header)
            style_cell(
                cell,
                fill=header_fill,
                font=Font(name="Aptos", size=10, bold=True, color=WHITE),
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
            )
        ws.row_dimensions[header_row].height = 34

        for run_index, layer in enumerate(RUN_LAYERS):
            row = first_data_row + run_index
            run_id = f"Run_{run_index:02d}"
            ws.cell(row=row, column=1, value=run_id)
            ws.cell(row=row, column=2, value=layer)

            # The dimension-specific feature is recorded for the full-stack run.
            if run_index == 6:
                ws.cell(row=row, column=3, value=dimension["feature"])
            # The transport optimization is metadata; measured metrics stay blank.
            if run_index == 4:
                ws.cell(row=row, column=18, value="Soft-RoCE / UCX-CUDA")

            # Formula-based cache total; metric inputs L:N remain blank.
            ws.cell(row=row, column=15, value=f"=SUM(L{row}:N{row})")

            for column, header in enumerate(HEADERS, start=1):
                cell = ws.cell(row=row, column=column)
                if column not in (1, 2, 3, 18) and column != 15:
                    cell.value = None
                style_cell(
                    cell,
                    fill=run06_fill if run_index == 6 else None,
                    font=Font(name="Aptos", size=10, color=DARK),
                    alignment=Alignment(
                        horizontal="left" if column in (1, 2, 3, 18) else "right",
                        vertical="center",
                    ),
                )
                set_metric_format(cell, header)

            if run_index == 6:
                # Keep the full-stack row visually distinct across all columns.
                for column in range(1, len(HEADERS) + 1):
                    ws.cell(row=row, column=column).fill = run06_fill

        if workload_index < len(WORKLOADS) - 1:
            ws.row_dimensions[last_data_row + 1].height = 8

    RUN06_ROWS[dimension["sheet"]] = run06_rows

    autofit_columns(ws)
    ws.sheet_view.zoomScale = 85
    ws.freeze_panes = "D5"
    return ws


def build_summary_sheet(workbook):
    ws = workbook.active
    ws.title = "Summary_Dashboard"
    ws.sheet_view.showGridLines = True
    ws.sheet_properties.tabColor = NAVY
    ws.merge_cells("A1:E1")
    title = ws["A1"]
    title.value = "InferenceX / AgentX Benchmark Report — Run_06 Full Stack Comparison"
    style_cell(
        title,
        fill=title_fill,
        font=Font(name="Aptos Display", size=15, bold=True, color=WHITE),
        alignment=Alignment(horizontal="left", vertical="center"),
    )
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:E2")
    subtitle = ws["A2"]
    subtitle.value = "Live links to the Full Stack row in each dimension and workload section."
    style_cell(
        subtitle,
        fill=PatternFill("solid", fgColor=LIGHT_BLUE),
        font=Font(name="Aptos", size=10, italic=True, color=DARK),
        alignment=Alignment(horizontal="left", vertical="center"),
    )
    ws.row_dimensions[2].height = 22

    dimension_headers = [
        f'{dimension["sheet"]} | {dimension["target"]}' for dimension in DIMENSIONS
    ]
    summary_headers = ["Workload_Scenario", "Metric", *dimension_headers]
    for column, header in enumerate(summary_headers, start=1):
        cell = ws.cell(row=4, column=column, value=header)
        style_cell(
            cell,
            fill=header_fill,
            font=Font(name="Aptos", size=10, bold=True, color=WHITE),
            alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
        )
    ws.row_dimensions[4].height = 48

    metric_headers = HEADERS[3:15] + HEADERS[15:17]
    row = 5
    for workload_index, workload in enumerate(WORKLOADS):
        for metric in metric_headers:
            ws.cell(row=row, column=1, value=workload)
            ws.cell(row=row, column=2, value=metric)

            for dimension_index, dimension in enumerate(DIMENSIONS, start=3):
                source_row = RUN06_ROWS[dimension["sheet"]][workload_index]
                source_column = HEADERS.index(metric) + 1
                source_cell = (
                    f"'{dimension['sheet']}'!"
                    f"{get_column_letter(source_column)}{source_row}"
                )
                # Keep the dashboard empty until an empirical value is entered.
                # A direct link to a blank Excel cell would display as zero.
                ws.cell(
                    row=row,
                    column=dimension_index,
                    value=f'=IF({source_cell}="","",{source_cell})',
                )
                set_metric_format(ws.cell(row=row, column=dimension_index), metric)

            for column in range(1, 6):
                cell = ws.cell(row=row, column=column)
                style_cell(
                    cell,
                    fill=dashboard_workload_fill if workload_index % 2 == 0 else None,
                    font=Font(name="Aptos", size=10, color=DARK),
                    alignment=Alignment(
                        horizontal="left" if column <= 2 else "right",
                        vertical="center",
                        wrap_text=column <= 2,
                    ),
                )
            row += 1

    autofit_columns(ws)
    ws.freeze_panes = "C5"
    ws.auto_filter.ref = f"A4:E{row - 1}"
    ws.sheet_view.zoomScale = 85
    return ws


def main():
    workbook = Workbook()
    for dimension in DIMENSIONS:
        build_dimension_sheet(workbook, dimension)
    build_summary_sheet(workbook)

    # Ask Excel and compatible spreadsheet apps to refresh formulas on open.
    if hasattr(workbook, "calculation"):
        workbook.calculation.fullCalcOnLoad = True
        workbook.calculation.forceFullCalc = True
        workbook.calculation.calcMode = "auto"

    workbook.active = 0
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT_FILE)
    print(f"Created: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
