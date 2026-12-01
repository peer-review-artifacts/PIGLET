# PIGLET

**Piano FInGering Labeled Etudes and Technical Exercises**

PIGLET is a symbolic piano fingering dataset containing 155 technical exercises and 33,110 fingering-annotated notes, developed to support automatic piano fingering estimation and analysis of piano fingering patterns.

> **Peer-review notice:** This repository is provided for peer review and
> contains the same materials as the version intended for release. A link to
> the official version will be added if the work is accepted for publication.

## Dataset composition

| Subset | Identifiers | Exercises |
|---|---|---:|
| Czerny–Germer, Volume I, Part I | C1_001–C1_050 | 50 |
| Czerny–Germer, Volume I, Part II | C2_001–C2_032 | 32 |
| Scales | SC_001–SC_049 | 49 |
| Arpeggios | AR_001–AR_024 | 24 |
| Total | | 155 |

Scales include major, natural minor, harmonic minor, melodic minor, and chromatic scales. Arpeggios include major and minor arpeggios. Both subsets cover four octaves in ascending and descending directions for both hands.

## Repository structure and naming

- `musescore/`: editable MuseScore scores (`.mscz`).
- `musicxml/`: fingering-annotated MusicXML scores (`.musicxml`).
- `fingering/`: PIG-compatible note-level files (`_fingering.txt`).
- `experiments/`: script for reproducing the PIG/PIGLET HMM basic analysis.
- `expert_review.csv`: expert validation results and suggestions.
- `LICENSE`: licensing terms.
- `CONTRIBUTING.md`: contribution guidelines.

The same exercise identifier is used across formats, for example:

```
musescore/C1_001.mscz
musicxml/C1_001.musicxml
fingering/C1_001_fingering.txt
```

## Data format

The note-level representation follows the Piano Fingering (PIG) dataset format (Nakamura et al., 2020). Each note has eight tab-separated fields:

| Field | Description |
|---|---|
| Note ID | Note identifier |
| Onset | Onset time in seconds |
| Offset | Offset time in seconds |
| Pitch | Musical pitch |
| Onset velocity | Note-on velocity |
| Offset velocity | Note-off velocity |
| Channel | 0: right hand; 1: left hand |
| Fingering | Assigned finger or substitution |

Positive fingers (1–5) indicate the right hand and negative fingers (-1 to -5) indicate the left hand. Substitutions use underscores, e.g. `3_1`. Velocities are assigned a constant value of 64. Timing is derived from scores rather than recorded performances.

## Expert validation

Four pianists annotated the Czerny–Germer etudes. Each etude was independently reviewed by the three pianists other than its original annotator. Validation assessed technical feasibility, not whether the fingering was the reviewer's preferred solution. All four pianists collectively validated the scales and arpeggios without additional suggestions.

`expert_review.csv` contains 84 records: 82 individual etudes and two collective records (`SC_ALL` and `AR_ALL`). Its columns are `exercise_id`, `annotator`, and `pianistN_validation` and `pianistN_comment` for each of the four pianists. Identifiers `Pianist1` through `Pianist4` preserve anonymity. Empty validation fields for etudes identify the original annotator; empty comments indicate no recorded observations.

| Notation | Meaning |
|---|---|
| M | Measure |
| B | Beat |
| RH / LH | Right / left hand |
| M5 B2 | Measure 5, beat 2 |
| M8–M14 | Measures 8 through 14 |
| 2-3-1-2 | Sequential finger assignments |
| (3-2-1) | Chord fingering |

Comments are standardized in English. Suggestions are supplementary and do not constitute independently validated alternative versions. The dataset contains one validated annotation per exercise.

## MusicXML2PIG

The PIG-compatible files were generated using MusicXML2PIG, an independent tool for converting, inspecting, and preparing fingering-annotated scores.

## HMM experiments

The optional [HMM experiment script](experiments/hmm_pig_piglet.py) supports reproduction of the paper's piano fingering analysis using Nakamura et al.'s hidden Markov models (HMMs). It trains first-, second-, and third-order models under two conditions:

- **PIGLET only:** all 155 PIGLET exercises.
- **PIG + PIGLET:** PIG pieces 031–150 and all 155 PIGLET exercises.

Both conditions are evaluated on PIG pieces 001–030, using the available annotations as evaluation references. The script compiles the original C++ training, decoding, and evaluation programs and reports per-piece and summary scores. Published PIG baseline scores are included for reference; they are not recomputed by the script. The experiment is not required to use the dataset.

To run it, you need Python 3.9 or later, a C++ compiler, the [PIG fingering annotations](https://beam.kisarazu.ac.jp/research/PianoFingeringDataset/) for pieces 001–150, and Nakamura et al.'s [original C++ sources](https://statpianofingering.github.io/demo.html). Obtain the third-party materials separately and follow their usage terms. Place the extracted `SourceCode/Code/` directory next to the script, and put the PIG annotations and the 155 files from `fingering/` together in `experiments/pig_piglet/`, preserving their filenames.

From the repository root, run:

```bash
python3 experiments/hmm_pig_piglet.py --help
python3 experiments/hmm_pig_piglet.py --output experiment_results
```

The output directory must not already exist. Use `--data /path/to/pig_piglet` if the combined input files are elsewhere. Results include summary and per-piece CSV files and a manifest recording input hashes and experiment settings. The script also checks for potential overlaps between PIGLET and the test pieces; this heuristic cannot rule out all shared musical content.

## Applications and limitations

PIGLET supports model training and evaluation, supplementation of existing datasets, analysis of fingering patterns and transitions, and computer-assisted score annotation and piano instruction. It does not represent all possible fingering solutions or include pianist hand measurements. Score-derived timing and constant velocities do not capture expressive performance timing or dynamics.

## Contributions

See [CONTRIBUTING.md](CONTRIBUTING.md) for reporting errors, proposing corrections, and contributing exercises.

## References

PIGLET adopts the note-level representation introduced by the Piano Fingering (PIG) dataset to facilitate interoperability with existing piano fingering research.

Nakamura, E., Saito, Y., & Yoshii, K. (2020). Statistical learning and estimation of piano fingering. *Information Sciences, 517*, 68–85.

- [Original paper](https://arxiv.org/abs/1904.10237)
- [Piano Fingering (PIG) Dataset](https://beam.kisarazu.ac.jp/research/PianoFingeringDataset/index.html)

## License

The PIGLET dataset is released under the Creative Commons Attribution 4.0 International License (CC BY 4.0).

The underlying public-domain musical compositions remain in the public domain. Third-party datasets and software referenced in this repository are subject to their respective licensing terms.

If you use PIGLET in your research, please cite the accompanying publication.

See [LICENSE](LICENSE) for licensing terms.
