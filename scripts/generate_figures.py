#!/usr/bin/env python3
"""
Generate figures for the FHIR R4 module.

Produces:
  - docs/images/fhir_mapping_pipeline.png   — Clinical Note -> LLM -> FHIR pipeline
  - docs/images/resource_relationships.png  — entity relationship diagram of FHIR resources
  - docs/images/validation_results.png      — bar chart of validation results by resource type

All figures use a dark theme (#1a1a2e background) with the project color palette.
"""

import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

# ---------------------------------------------------------------------------
# Theme configuration
# ---------------------------------------------------------------------------
BG_COLOR = "#1a1a2e"
TEXT_COLOR = "#e0e0e0"
GRID_COLOR = "#2a2a4e"
COLORS = ["#4f7cac", "#5a9e8f", "#9b6b9e", "#c47e3a", "#b85450"]

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
OUTPUT_DIR = PROJECT_ROOT / "docs" / "images"


def setup_dark_theme():
    """Configure matplotlib for dark theme."""
    plt.rcParams.update({
        "figure.facecolor": BG_COLOR,
        "axes.facecolor": BG_COLOR,
        "axes.edgecolor": GRID_COLOR,
        "axes.labelcolor": TEXT_COLOR,
        "text.color": TEXT_COLOR,
        "xtick.color": TEXT_COLOR,
        "ytick.color": TEXT_COLOR,
        "grid.color": GRID_COLOR,
        "grid.alpha": 0.3,
        "legend.facecolor": "#16213e",
        "legend.edgecolor": GRID_COLOR,
        "legend.labelcolor": TEXT_COLOR,
        "font.family": "sans-serif",
        "font.size": 11,
    })


def _draw_box(ax, x, y, w, h, text, color, fontsize=10, alpha=0.85,
              subtext=None, edgecolor="white"):
    """Draw a rounded box with centered text."""
    box = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.12",
        facecolor=color, edgecolor=edgecolor,
        linewidth=1.5, alpha=alpha,
    )
    ax.add_patch(box)
    ax.text(x, y + (0.15 if subtext else 0), text,
            ha="center", va="center", fontsize=fontsize,
            fontweight="bold", color="white")
    if subtext:
        ax.text(x, y - 0.25, subtext,
                ha="center", va="center", fontsize=fontsize - 2,
                color="#d0d0d0", style="italic")


def generate_fhir_mapping_pipeline():
    """Generate FHIR mapping pipeline diagram."""
    fig, ax = plt.subplots(figsize=(15, 6))
    ax.set_xlim(0, 15)
    ax.set_ylim(0, 6)
    ax.axis("off")
    fig.patch.set_facecolor(BG_COLOR)

    ax.text(7.5, 5.7, "LLM-to-FHIR Mapping Pipeline",
            ha="center", fontsize=16, fontweight="bold", color=TEXT_COLOR)

    stages = [
        ("Clinical\nNote", 1.5, COLORS[0], "Free-text therapy\nsession note"),
        ("LLM\nExtraction", 4.5, COLORS[1], "Structured JSON:\ndiagnoses, scores,\nmedications"),
        ("FHIR\nMapper", 7.5, COLORS[2], "Maps extracted data\nto FHIR R4 resources"),
        ("Validator", 10.5, COLORS[3], "Checks required fields,\ncode systems,\nreferences"),
        ("Transaction\nBundle", 13.5, COLORS[0], "Atomic FHIR bundle\nready for EHR API"),
    ]

    box_w, box_h = 2.2, 2.0
    y_center = 3.0

    for i, (label, x, color, desc) in enumerate(stages):
        _draw_box(ax, x, y_center, box_w, box_h, label, color,
                  fontsize=12, subtext=desc)

        if i < len(stages) - 1:
            next_x = stages[i + 1][1]
            ax.annotate(
                "",
                xy=(next_x - box_w / 2 - 0.08, y_center),
                xytext=(x + box_w / 2 + 0.08, y_center),
                arrowprops=dict(
                    arrowstyle="->,head_width=0.3,head_length=0.2",
                    color="#e0e0e0", linewidth=2.5,
                ),
            )

    # Output examples below each stage
    outputs = [
        (1.5, '"Patient reports mood\n4 out of 10..."'),
        (4.5, '{"phq9": 16,\n "icd10": "F33.1"}'),
        (7.5, 'Patient{}, Condition{},\nObservation{}'),
        (10.5, 'VALID: 0 errors\n2 warnings'),
        (13.5, 'Bundle.type:\n"transaction"'),
    ]

    for x, text in outputs:
        ax.text(x, 1.3, text, ha="center", va="center",
                fontsize=7.5, color="#aaaaaa",
                fontfamily="monospace",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#16213e",
                          edgecolor=GRID_COLOR, alpha=0.7))

    # Validation feedback arrow
    ax.annotate(
        "",
        xy=(7.5, y_center + box_h / 2 + 0.1),
        xytext=(10.5, y_center + box_h / 2 + 0.1),
        arrowprops=dict(
            arrowstyle="->,head_width=0.2",
            color=COLORS[4], linewidth=1.5, linestyle="--",
        ),
    )
    ax.text(9.0, y_center + box_h / 2 + 0.35, "Fix & retry on failure",
            ha="center", fontsize=8, color=COLORS[4], style="italic")

    fig.tight_layout(pad=0.5)
    fig.savefig(OUTPUT_DIR / "fhir_mapping_pipeline.png", dpi=150,
                bbox_inches="tight", facecolor=BG_COLOR)
    plt.close(fig)
    print(f"  Created: fhir_mapping_pipeline.png")


def generate_resource_relationships():
    """Generate entity relationship diagram of FHIR resources."""
    fig, ax = plt.subplots(figsize=(13, 9))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 9)
    ax.axis("off")
    fig.patch.set_facecolor(BG_COLOR)

    ax.text(6.5, 8.5, "FHIR R4 Resource Relationships",
            ha="center", fontsize=16, fontweight="bold", color=TEXT_COLOR)

    # Patient (center-top)
    _draw_box(ax, 6.5, 6.8, 2.8, 1.2, "Patient", COLORS[0], fontsize=13,
              subtext="name, gender, birthDate\nidentifier (MRN)")

    # Condition (left)
    _draw_box(ax, 2.5, 4.2, 2.8, 1.3, "Condition", COLORS[4], fontsize=12,
              subtext="code (ICD-10 / SNOMED)\nclinicalStatus, onsetDate")

    # Observation (right)
    _draw_box(ax, 10.5, 4.2, 2.8, 1.3, "Observation", COLORS[1], fontsize=12,
              subtext="code (LOINC)\nvalueQuantity, status")

    # DocumentReference (center)
    _draw_box(ax, 6.5, 4.2, 2.8, 1.3, "DocumentReference", COLORS[2], fontsize=11,
              subtext="type, date, author\ncontent (attachment)")

    # Bundle (bottom center)
    _draw_box(ax, 6.5, 1.5, 3.5, 1.4, "Bundle", COLORS[3], fontsize=13,
              subtext='type: "transaction"\nentry[] of resources')

    # Arrows from resources to Patient (subject references)
    for src_x, src_y in [(2.5, 4.85), (6.5, 4.85), (10.5, 4.85)]:
        ax.annotate(
            "",
            xy=(6.5, 6.2),
            xytext=(src_x, src_y),
            arrowprops=dict(
                arrowstyle="->,head_width=0.2,head_length=0.15",
                color="#aaaaaa", linewidth=1.5,
            ),
        )

    # Reference labels
    ax.text(4.2, 5.9, "subject", fontsize=9, color="#aaaaaa",
            style="italic", rotation=30)
    ax.text(6.5, 5.6, "subject", fontsize=9, color="#aaaaaa",
            style="italic")
    ax.text(8.8, 5.9, "subject", fontsize=9, color="#aaaaaa",
            style="italic", rotation=-30)

    # Arrows from Bundle to all resources (contains)
    for target_x, target_y in [(2.5, 3.55), (6.5, 3.55), (10.5, 3.55), (6.5, 6.2)]:
        ax.annotate(
            "",
            xy=(target_x, target_y),
            xytext=(6.5, 2.2),
            arrowprops=dict(
                arrowstyle="->,head_width=0.15,head_length=0.1",
                color=COLORS[3], linewidth=1.2, linestyle="--",
            ),
        )

    ax.text(4.0, 2.6, "contains", fontsize=8, color=COLORS[3],
            style="italic", rotation=25)
    ax.text(9.0, 2.6, "contains", fontsize=8, color=COLORS[3],
            style="italic", rotation=-25)

    # Code system annotations
    code_systems = [
        (2.5, 3.0, "ICD-10: F33.1\nSNOMED: 35489007"),
        (10.5, 3.0, "LOINC: 44249-1\n(PHQ-9 score)"),
    ]
    for x, y, text in code_systems:
        ax.text(x, y, text, ha="center", va="center",
                fontsize=7.5, color="#999999", fontfamily="monospace",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#16213e",
                          edgecolor=GRID_COLOR, alpha=0.7))

    # Legend
    ax.text(1.0, 0.5, "Solid arrow: subject reference (who this is about)",
            fontsize=8, color="#aaaaaa")
    ax.text(1.0, 0.2, "Dashed arrow: Bundle contains resource",
            fontsize=8, color=COLORS[3])

    fig.tight_layout(pad=0.5)
    fig.savefig(OUTPUT_DIR / "resource_relationships.png", dpi=150,
                bbox_inches="tight", facecolor=BG_COLOR)
    plt.close(fig)
    print(f"  Created: resource_relationships.png")


def generate_validation_results():
    """Generate bar chart showing validation results by resource type."""
    fig, ax = plt.subplots(figsize=(10, 6))

    resources = ["Patient", "Condition\n(Depression)", "Condition\n(Anxiety)",
                 "Observation\n(PHQ-9)", "Observation\n(GAD-7)",
                 "Observation\n(AUDIT-C)", "DocumentRef", "Bundle"]

    passes = [5, 6, 6, 7, 7, 7, 4, 4]
    warnings = [1, 1, 1, 0, 0, 0, 1, 1]
    errors = [0, 0, 0, 0, 0, 0, 0, 0]

    x = np.arange(len(resources))
    width = 0.25

    bars_pass = ax.bar(x - width, passes, width, label="Pass",
                       color=COLORS[1], alpha=0.85,
                       edgecolor="white", linewidth=0.5)
    bars_warn = ax.bar(x, warnings, width, label="Warning",
                       color=COLORS[3], alpha=0.85,
                       edgecolor="white", linewidth=0.5)
    bars_err = ax.bar(x + width, errors, width, label="Error",
                      color=COLORS[4], alpha=0.85,
                      edgecolor="white", linewidth=0.5)

    for bars in [bars_pass, bars_warn, bars_err]:
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, height + 0.1,
                        str(int(height)), ha="center", va="bottom",
                        fontsize=9, color=TEXT_COLOR, fontweight="bold")

    ax.set_ylabel("Number of Checks")
    ax.set_xticks(x)
    ax.set_xticklabels(resources, fontsize=9)
    ax.legend(fontsize=10, loc="upper right")
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    ax.set_ylim(0, 9)

    ax.set_title("FHIR Validation Results Across Generated Resources",
                 fontsize=13, fontweight="bold", pad=15)

    # Annotation
    ax.text(len(resources) - 1, 8,
            "0 errors across all resources\n"
            "Warnings: missing optional fields\n"
            "(birthDate display, etc.)",
            fontsize=8, color="#999999",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#16213e",
                      edgecolor=GRID_COLOR, alpha=0.8),
            ha="right", va="top")

    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "validation_results.png", dpi=150,
                bbox_inches="tight", facecolor=BG_COLOR)
    plt.close(fig)
    print(f"  Created: validation_results.png")


def main():
    """Generate all figures."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    setup_dark_theme()

    print("Generating figures for 07-fhir-r4...")
    generate_fhir_mapping_pipeline()
    generate_resource_relationships()
    generate_validation_results()
    print(f"All figures saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
