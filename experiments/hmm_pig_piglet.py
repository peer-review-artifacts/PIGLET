#!/usr/bin/env python3
"""Run the PIG/PIGLET HMM experiments.

REQUIREMENTS
    Python 3.9+ (standard library only); a C++ compiler such as g++ on PATH;
    original C++ sources under SourceCode/Code/; ALL PIG fingering annotations
    for pieces 001-150; and all 155 PIGLET fingering files. The PIG dataset is
    REQUIRED even for the PIGLET-only training condition because PIG supplies
    the test pieces and ground-truth fingerings. No pip packages are needed.

DOWNLOAD THE REQUIRED DATA
    1. Get the PIG dataset from:
       https://beam.kisarazu.ac.jp/research/PianoFingeringDataset/
       Follow its download/registration instructions. Download the PIG
       fingering annotation text files for every piece 001-150. PIG pieces
       001-030 are used for testing; pieces 031-150 are used only in the
       PIG+PIGLET training condition. The dataset page permits nonprofit
       academic use.
    2. Add all 155 PIGLET fingering annotation text files (Czerny-Germer,
       scales, and arpeggios) from the PIGLET dataset.
    3. Put all PIG and PIGLET *_fingering.txt files together directly in
       pig_piglet/ as shown below. Do not put them in nested folders.

KEEP THESE ITEMS TOGETHER when moving this script:
    hmm_pig_piglet.py, SourceCode/Code/, and the data folder.

DATA FILES
    Put every PIG and PIGLET annotation .txt file directly inside one folder
    named pig_piglet (do not split them into subfolders). Example:

        experiments/
          hmm_pig_piglet.py
          SourceCode/Code/             # Original C++ source files
          pig_piglet/
            001-1_fingering.txt        # PIG test annotation
            031-1_fingering.txt        # PIG training annotation
            C1_001_fingering.txt       # PIGLET Czerny-Germer
            C2_001_fingering.txt       # PIGLET Czerny-Germer
            SC_001_fingering.txt       # PIGLET scale
            AR_001_fingering.txt       # PIGLET arpeggio

    PIG files must cover every piece ID 001-150 and retain their original
    names, such as 001-1_fingering.txt and 031-1_fingering.txt. PIGLET files
    must total 155 and retain names such as C1_001_fingering.txt,
    SC_001_fingering.txt, and AR_001_fingering.txt. By default, pig_piglet/
    is beside this script; alternatively, use --data to specify its location.

ORIGINAL WORK AND SOURCE
    Nakamura, E., Saito, Y., & Yoshii, K. (2020). Statistical learning and
    estimation of piano fingering. Information Sciences, 517, 68-85.
    https://doi.org/10.1016/j.ins.2019.12.068

    Preprint: https://arxiv.org/abs/1904.10237
    PIG dataset citation: The PIG dataset page explicitly requests citation of
    the paper above when using the dataset:
        https://beam.kisarazu.ac.jp/research/PianoFingeringDataset/

    Demo and original C++ source download:
        https://statpianofingering.github.io/demo.html

    Direct source archive:
        https://statpianofingering.github.io/data/SourceCode_v190921.zip
        
    Extract the archive so SourceCode/Code/ is beside this script. These sources
    are REQUIRED; the script compiles the original C++ code from that folder.
    REQUIRED PIG dataset download page:
        https://beam.kisarazu.ac.jp/research/PianoFingeringDataset/

RUN FROM THE REPOSITORY ROOT
    python3 experiments/hmm_pig_piglet.py --help
    python3 experiments/hmm_pig_piglet.py --output experiment_results

If data is elsewhere:
    python3 experiments/hmm_pig_piglet.py --data "/path/to/pig_piglet" --output experiment_results

The output directory must be new. Published PIG scores are reference values
"""

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import subprocess
from collections import defaultdict
from pathlib import Path


# Dataset naming rules, original decoder coefficients, and published PIG references.
ROOT = Path(__file__).resolve().parent
CODE = ROOT / "SourceCode" / "Code"
PIG_NAME = re.compile(r"(\d{3})-(\d+)_fingering\.txt")
PIGLET_NAME = re.compile(r"(?:AR_\d{3}|SC_\d{3}|C[12]_\d{3})_fingering\.txt")
PITCH = re.compile(r"([A-G])([#b]*)(-?\d+)")
FINGER = re.compile(r"-?[1-5](?:_(?:-?[1-5])?)*")
MODELS = {
    1: ("0.964", "-5"),
    2: ("0.556", "0.407", "0.474", "-5"),
    3: ("0.448", "0.292", "0.194", "0.470", "0.504", "-5"),
}
METRICS = ("Mgen", "Mhigh", "Msoft", "Mrec")
PUBLISHED = {
    1: (61.7, 68.3, 82.8, 74.0),
    2: (64.3, 70.8, 85.3, 77.6),
    3: (64.5, 71.0, 85.5, 77.8),
}
CXX = os.environ.get("CXX", "g++")


def executable_path(binary_dir, name, windows=None):
    """Return a compiled program path with the native Windows suffix if needed."""
    if windows is None:
        windows = os.name == "nt"
    return binary_dir / f"{name}{'.exe' if windows else ''}"


def run(command):
    try:
        return subprocess.run([str(arg) for arg in command], check=True,
                              capture_output=True, text=True)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            f"Command failed ({error.returncode}): {error.cmd}\n"
            f"stdout:\n{error.stdout}\nstderr:\n{error.stderr}"
        ) from error


def read_notes(path):
    notes = []
    for line_number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("//", "#")):
            continue
        fields = line.split()
        if len(fields) != 8 or not PITCH.fullmatch(fields[3]) or not FINGER.fullmatch(fields[7]):
            raise ValueError(f"{path}:{line_number}: invalid fingering record: {line}")
        on, off = float(fields[1]), float(fields[2])
        if not math.isfinite(on) or not math.isfinite(off) or off < on:
            raise ValueError(f"{path}:{line_number}: invalid note time")
        if fields[6] not in ("0", "1") or (fields[7][0] == "-") != (fields[6] == "1"):
            raise ValueError(f"{path}:{line_number}: inconsistent hand and finger")
        notes.append(fields)
    if not notes:
        raise ValueError(f"{path}: no notes")
    return notes


def midi_pitch(sitch):
    match = PITCH.fullmatch(sitch)
    if match is None:
        raise ValueError(f"Invalid pitch: {sitch}")
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    letter, accidental, octave = match.groups()
    return 12 * (int(octave) + 1) + base[letter] + accidental.count("#") - accidental.count("b")


def passage_signatures(notes, width=16):
    pitches = [midi_pitch(row[3]) for row in notes]
    onsets = [float(row[1]) for row in notes]
    for start in range(len(notes) - width + 1):
        intervals = [onsets[j + 1] - onsets[j] for j in range(start, start + width - 1)]
        scale = max(intervals)
        if scale <= 0.00001:
            continue
        yield (
            tuple(pitch - pitches[start] for pitch in pitches[start:start + width]),
            tuple(round(delta / scale, 1) for delta in intervals),
        )


def split_dataset(folder):
    groups = defaultdict(list)
    piglet = []
    for path in sorted(folder.glob("*_fingering.txt")):
        match = PIG_NAME.fullmatch(path.name)
        if match:
            groups[int(match.group(1))].append(path)
        elif PIGLET_NAME.fullmatch(path.name):
            piglet.append(path)
        else:
            raise ValueError(f"Unrecognized fingering filename: {path.name}")
    if set(groups) != set(range(1, 151)):
        raise ValueError(f"Expected PIG pieces 001–150; found {sorted(groups)}")
    if len(piglet) != 155:
        raise ValueError(f"Expected 155 PIGLET exercises; found {len(piglet)}")
    return groups, piglet


def overlap_screen(groups, piglet, notes):
    index = defaultdict(set)
    for piece in range(1, 31):
        for signature in passage_signatures(notes[groups[piece][0]]):
            index[signature].add(piece)
    candidates = []
    for path in piglet:
        matches = set()
        for signature in passage_signatures(notes[path]):
            matches.update(index.get(signature, ()))
        for piece in sorted(matches):
            candidates.append({"piglet": path.name, "test_piece": f"{piece:03d}"})
    return candidates


def normalized_file(path, destination):
    lines = []
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith(("//", "#")):
            lines.append(line)
        else:
            fields = line.split()
            fields[7] = fields[7].split("_")[0]
            lines.append("\t".join(fields))
    destination.write_text("\n".join(lines) + "\n")


def compile_programs(binary_dir):
    if shutil.which(CXX) is None:
        raise FileNotFoundError(
            f"C++ compiler {CXX!r} was not found on PATH. Install a C++ compiler "
            "or set the CXX environment variable to its executable."
        )
    # Compile one trainer and decoder for each HMM order, plus the shared evaluator.
    for order in MODELS:
        for kind in ("Train", "Run"):
            matches = list(CODE.glob(f"FingeringHMM{order}_{kind}_*.cpp"))
            if len(matches) != 1:
                raise ValueError(f"Expected one source for HMM{order} {kind}: {matches}")
            name = f"HMM{order}_{kind}"
            run([CXX, "-O2", matches[0], "-o", executable_path(binary_dir, name)])
    run([CXX, "-O2", CODE / "Evaluate_MultipleGroundTruth.cpp",
         "-o", executable_path(binary_dir, "Evaluate_MultipleGroundTruth")])


def evaluate(binary, ground_truths, estimate):
    result = run([binary, len(ground_truths), *ground_truths, estimate]).stdout.strip()
    prefix = "General,Highest,Soft,Recomb:"
    if not result.startswith(prefix):
        raise ValueError(f"Unexpected evaluator output: {result}")
    values = [float(value) * 100 for value in result[len(prefix):].split()]
    if len(values) != 4 or any(not math.isfinite(value) or not 0 <= value <= 100 for value in values):
        raise ValueError(f"Invalid evaluator output: {result}")
    return dict(zip(METRICS, values))


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No data for {path}")
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# Summaries compare both trained conditions with the published PIG reference.
def build_summary(rows):
    summary = []
    for order in MODELS:
        for index, metric in enumerate(METRICS):
            scores = {
                condition: [row[metric] for row in rows
                            if row["condition"] == condition and row["model"] == order]
                for condition in ("piglet_only", "pig_plus_piglet")
            }
            if any(len(values) != 30 for values in scores.values()):
                raise ValueError(f"Expected 30 piece scores per condition for HMM{order} {metric}")
            piglet_mean = statistics.mean(scores["piglet_only"])
            augmented_mean = statistics.mean(scores["pig_plus_piglet"])
            published = PUBLISHED[order][index]
            summary.append({
                "model": order,
                "metric": metric,
                "published_PIG_percent": published,
                "piglet_only_percent": piglet_mean,
                "piglet_only_minus_published_PIG_pp": piglet_mean - published,
                "pig_plus_piglet_percent": augmented_mean,
                "pig_plus_piglet_minus_published_PIG_pp": augmented_mean - published,
                "pig_plus_piglet_minus_piglet_only_pp": augmented_mean - piglet_mean,
            })
    return summary


def build_subset_summary(rows):
    summary = []
    for condition in ("piglet_only", "pig_plus_piglet"):
        for order in MODELS:
            for subset, expected in (("All", 30), ("Bach", 10), ("Mozart", 10), ("Chopin", 10)):
                selected = [
                    row for row in rows
                    if row["condition"] == condition and row["model"] == order
                    and (subset == "All" or row["subset"] == subset)
                ]
                if len(selected) != expected or len({row["piece"] for row in selected}) != expected:
                    raise ValueError(
                        f"Expected {expected} unique {subset} pieces for {condition} HMM{order}"
                    )
                summary.append({
                    "condition": condition,
                    "model": order,
                    "subset": subset,
                    "pieces": expected,
                    **{metric: statistics.mean(row[metric] for row in selected)
                       for metric in METRICS},
                })
    return summary


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--data", type=Path, default=ROOT / "pig_piglet",
        help=("Folder containing all required PIG annotations (pieces 001-150) "
              "and all 155 PIGLET .txt files"),
    )
    parser.add_argument("--output", type=Path, required=True,
                        help="New results folder; existing folders are never overwritten")
    args = parser.parse_args()
    data = args.data.resolve(strict=True)

    # Validate the dataset and ensure test annotations have matching note lists.
    groups, piglet = split_dataset(data)
    all_files = [path for paths in groups.values() for path in paths] + piglet
    notes = {path: read_notes(path) for path in all_files}

    # Keep every annotation for each test piece as a separate evaluation reference.
    for piece in range(1, 31):
        reference = notes[groups[piece][0]]
        if any(sum(row[6] == hand for row in reference) < 4 for hand in ("0", "1")):
            raise ValueError(f"Piece {piece:03d} has fewer than four notes for a hand")
        for path in groups[piece][1:]:
            other = notes[path]
            if len(other) != len(reference) or any(
                (a[0], midi_pitch(a[3])) != (b[0], midi_pitch(b[3]))
                for a, b in zip(reference, other)
            ):
                raise ValueError(f"Test notes are not aligned: {path}")

    candidates = overlap_screen(groups, piglet, notes)
    if candidates:
        raise ValueError(
            "Potential 16-note PIGLET/test overlaps require review before training: "
            + json.dumps(candidates)
        )

    # Set up a fresh output folder, compile the original C++ tools, and normalize
    # test references without changing the source dataset.
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    binary = output / "bin"
    binary.mkdir()
    normalized = output / "ground_truth"
    normalized.mkdir()
    estimates = output / "estimates"
    estimates.mkdir()
    compile_programs(binary)

    for piece in range(1, 31):
        for path in groups[piece]:
            normalized_file(path, normalized / path.name)

    # The published PIG baseline is reference-only; train just these two conditions.
    # Piece IDs 001–030 are test-only; the PIG training pool is pieces 031–150.
    pig_misc = [path for piece in range(31, 151) for path in groups[piece]]
    conditions = {
        "piglet_only": piglet,
        "pig_plus_piglet": pig_misc + piglet,
    }
    manifest = {
        "description": "PIGLET-only and PIG+PIGLET evaluation.",
        "published_PIG_reference": {
            "citation": (
                "Nakamura, E., Saito, Y., & Yoshii, K. (2020). Statistical "
                "learning and estimation of piano fingering. Information "
                "Sciences, 517, 68-85. "
                "https://doi.org/10.1016/j.ins.2019.12.068"
            ),
            "source": "https://doi.org/10.1016/j.ins.2019.12.068",
            "preprint": "https://arxiv.org/abs/1904.10237",
            "scores_percent": {str(order): dict(zip(METRICS, values))
                               for order, values in PUBLISHED.items()},
            "note": "Published figures are reported as a reference and are not recomputed here.",
        },
        "PIG_dataset": {
            "page": "https://beam.kisarazu.ac.jp/research/PianoFingeringDataset/",
            "citation": (
                "Nakamura, E., Saito, Y., & Yoshii, K. (2020). Statistical "
                "learning and estimation of piano fingering. Information "
                "Sciences, 517, 68-85. "
                "https://doi.org/10.1016/j.ins.2019.12.068"
            ),
            "citation_note": (
                "The PIG dataset page requests that users cite this paper "
                "when using the dataset."
            ),
        },
        "test_reference": "Lowest-numbered annotation per piece; all annotations are used for evaluation.",
        "test_pieces": 30,
        "training": {
            condition: {
                "PIG_pieces": 0 if condition == "piglet_only" else 120,
                "PIG_annotations": 0 if condition == "piglet_only" else len(pig_misc),
                "PIGLET_exercises": len(piglet),
                "training_files": len(files),
                "training_notes": sum(len(notes[path]) for path in files),
                "right_hand_notes": sum(row[6] == "0" for path in files for row in notes[path]),
                "left_hand_notes": sum(row[6] == "1" for path in files for row in notes[path]),
            }
            for condition, files in conditions.items()
        },
        "input_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in all_files},
        "incomplete_substitutions": [
            {"file": path.name, "event_id": row[0], "finger": row[7]}
            for path in all_files for row in notes[path] if row[7].endswith("_")
        ],
        "overlap_screen": {
            "method": "16 consecutive notes, relative MIDI pitches and inter-onset intervals normalized by the maximum interval and rounded to 0.1",
            "candidates": candidates,
            "limitation": "A heuristic screen, not proof of no shared musical content; shorter, altered, reordered or rhythmically changed excerpts can be missed.",
        },
        "coefficients": {str(order): values for order, values in MODELS.items()},
        "evaluation": "Original C++ evaluator; first finger of substitutions; scores averaged equally over pieces. Mhigh and Mrec optimize hand sequences separately.",
        "statistics": "Descriptive comparisons only. Published PIG values are not paired piece-level observations, so no significance test is performed against them.",
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output / "overlap_report.json").write_text(
        json.dumps(manifest["overlap_screen"], indent=2) + "\n"
    )

    # Train each HMM order, decode every test piece, and score all annotations.
    rows = []
    for condition, files in conditions.items():
        training_list = output / f"{condition}_training.txt"
        training_list.write_text(
            "".join(path.name.removesuffix("_fingering.txt") + "\n" for path in files)
        )
        condition_dir = estimates / condition
        condition_dir.mkdir()
        for order, parameters in MODELS.items():
            print(f"{condition}: training HMM {order}", flush=True)
            parameter_prefix = output / f"{condition}_HMM{order}"
            run([executable_path(binary, f"HMM{order}_Train"),
                 training_list, data, parameter_prefix])
            parameter_file = parameter_prefix.with_suffix(".txt")
            if not parameter_file.is_file() or not parameter_file.stat().st_size:
                raise RuntimeError(f"Training failed to produce parameters: {parameter_file}")
            for piece in range(1, 31):
                ground_truths = [normalized / path.name for path in groups[piece]]
                estimate = condition_dir / f"HMM{order}_{piece:03d}.txt"
                run([executable_path(binary, f"HMM{order}_Run"), parameter_file, ground_truths[0],
                     estimate, *parameters])
                estimate_notes = read_notes(estimate)
                reference = notes[groups[piece][0]]
                if len(estimate_notes) != len(reference) or any(
                    (a[0], midi_pitch(a[3]), a[6]) != (b[0], midi_pitch(b[3]), b[6])
                    for a, b in zip(reference, estimate_notes)
                ):
                    raise ValueError(f"Estimated notes do not match test input: {estimate}")
                scores = evaluate(executable_path(binary, "Evaluate_MultipleGroundTruth"),
                                  ground_truths, estimate)
                rows.append({
                    "condition": condition,
                    "model": order,
                    "piece": f"{piece:03d}",
                    "subset": ("Bach" if piece <= 10 else "Mozart" if piece <= 20 else "Chopin"),
                    "ground_truths": len(ground_truths),
                    "notes": len(estimate_notes),
                    **scores,
                })
        write_csv(output / f"{condition}_per_piece.csv",
                  [row for row in rows if row["condition"] == condition])

    write_csv(output / "summary.csv", build_summary(rows))
    write_csv(output / "per_piece.csv", rows)
    write_csv(output / "subset_summary.csv", build_subset_summary(rows))
    print(f"Results saved in {output}", flush=True)


if __name__ == "__main__":
    main()
