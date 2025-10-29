# Topological Music Explorer and Culture Detector

Explore and classify music using **Topological Data Analysis (TDA)**. This project provides interactive tools for visualizing musical structure and detecting musical culture or composer from MIDI files.

---

## Features

### 1. Topological Music Explorer

- **Visualize** harmonic and rhythmic structures as mathematical shapes.
- View **persistence diagrams**, **Betti curves**, and **similarity maps**.
- Interactive dashboard for exploring musical features.

### 2. Culture Detector

- **Train and use a machine learning classifier** to identify musical culture or composer (e.g., Bach, Mozart, Hindustani, Japanese, Speech) from MIDI files.

---

## How Does It Work?

When you provide music (e.g., a Bach chorale, Hindustani rāga, or Japanese game soundtrack), the system:

1. **Reads the music**  
    Parses MIDI files into chords or rhythms.

2. **Converts to numbers**  
    Uses encodings like Pitch Class (PC) and Interval Class (IC) to represent harmonic structure.

3. **Extracts features**  
    Computes persistence diagrams, Betti curves, and statistical summaries using TDA.

4. **Analyzes or classifies**  
    - Visualizes results in an interactive dashboard (`main.py`).
    - Or trains a classifier to detect musical culture (`culture_detector_train.py`).

---

## What is Topological Data Analysis (TDA)?

TDA focuses on the **shape** of data rather than raw numbers. In music, it identifies structural patterns:

- **H₀ (Connected Components):** Number of separate clusters.
- **H₁ (Loops):** Cycles or repeated structures in harmony/rhythm.
- **H₂ (Voids):** 3D-like cavities (rare in music).
- **Persistence diagrams:** Track how long these features persist across scales.

---

## Project Structure

### `main.py`
- Loads music from local folders or the `music21` corpus.
- Extracts features using harmonic or rhythmic encodings.
- Computes topological summaries.
- Launches the Dash-based interactive dashboard.

### `tda_module.py`
Core analysis engine, containing:

#### Chord Encodings
- `pc_vector`: Pitch Class encoding (C=0, C#=1, …, B=11).
- `ic_vector`: Interval Class encoding (distances between notes).
- `shruti_vector`: Hindustani music scale encoding.
- `pentatonic_vector`: Japanese pentatonic scale encoding.

#### Rhythm Analysis
- Delay embedding for rhythmic shapes.
- Recurrence/self-similarity matrices.

#### TDA Functions
- Convert chord sequences to point clouds.
- Compute persistence diagrams with `ripser`.
- Summarize diagrams into fixed-size numeric features (for classification).
- Betti Curve Calculation.

### `dash_app.py`
- Displays t-SNE scatter plots of analyzed pieces.
- Allows selection of pieces to view persistence diagrams and Betti curves.
- Shows Wasserstein distance heatmap comparing styles.
- Enables MIDI preview/download.

### `culture_detector_train.py`
- Standalone script to train a classifier on musical culture/style.
- Works with local MIDI folders (`hindustani/`, `japanese/`, `speech/`,`mozart/` ) and Bach/Mozart from `music21.corpus`.
- Extracts both cross and full summaries by default.
- Combines summaries into a single feature vector for classification.
- Uses an SVM (Support Vector Machine) classifier by default.

### `culture_predict.py`
- Loads the trained model (`culture_detector_model.joblib`).
- Predicts the culture of new MIDI files.
- Outputs predicted label and probability.

---

## Key Functions (in `culture_detector_train.py`)

- `extract_chords(midi_path)`: Reads a MIDI file and extracts chords as lists of MIDI pitch numbers.
- `load_midi_paths(count)`: Gathers training file paths and labels from local folders and `music21.corpus`.
- `encode(chord)`: Converts a chord into a vector representation using chosen encoding.
- `get_persistence_diagram(pc_array)`: Generates the persistence diagram for a set of chord vectors.
- `summarize_diagram(diagram, summary_type)`: Extracts fixed-size numeric summaries from the diagram.
- `train_test_split()`: Splits data into training and testing sets.
- `SVC(kernel="linear")`: Trains the SVM classifier.
- `classification_report()`: Prints precision, recall, and F1-score.

---

## Encodings Used

- **Pitch Class (PC):** Encodes absolute pitch classes.
- **Interval Class (IC):** Encodes intervals between notes.
- **Shruti Vector:** Specialized encoding for Hindustani classical scales.
- **Pentatonic Vector:** Specialized encoding for Japanese pentatonic scales.
- **Cross Summary:** Mixes culture-specific encodings for comparative analysis.
- **Full Summary:** Uses the same encoding for the whole dataset.

---

## Input and Output

### Input

- Local MIDI files (`.mid`) stored in culture/composer folders (`hindustani/`, `japanese/`, `speech/`).
- Bach and Mozart files generated dynamically from `music21.corpus`.

### Output

- **Explorer (`main.py`):** Interactive dashboard with t-SNE plots, persistence diagrams, Betti curves, similarity heatmaps.
- **Culture Detector:**
  - Trained model file: `culture_detector_model.joblib`.
  - Console classification report for evaluation.
  - Predictions for new files (via `culture_predict.py`).

---

## Running the Project
## Running the Explorer

To launch the interactive dashboard and analyze music data, run:

```bash
python3 main.py --composers bach japanese hindustani --encoding ic --count 20 --features phase2
```

- `--composers`: Specify which cultures/composers to include.
- `--encoding`: Choose feature encoding (`pc` for Pitch Class, `ic` for Interval Class).
- `--count`: Limit the number of files per composer/culture.
- `--features phase2`: Enable advanced analysis (Wasserstein distances, Betti curves, etc.).

---

## Running the Culture Detector

### Train the Classifier

Train a model to classify musical culture or composer:

```bash
python3 culture_detector_train.py --count 20 --encoding ic
```

- `--count`: Number of samples per culture/composer.
- `--encoding`: Encoding type (`pc` or `ic`).

### Predict Culture/Composer

Use a trained model to predict the culture/composer of a new MIDI file:

```bash
python3 culture_predict.py --model culture_detector_model.joblib --file path/to/file.mid
```

- `--model`: Path to the trained model file.
- `--file`: Path to the MIDI file to classify.

### Explorer Mode

#### Command-line Flags

- `--mode mixed`  
  Use both corpus-loaded (Bach) and folder-based MIDI files.

- `--composers bach japanese hindustani`  
  Select composers/cultures to analyze.

- `--encoding ic`  
  Use Interval Class encoding.

- `--count 20`  
  Limit number of files per composer.

- `--features phase2`  
  Enable Phase 2 analysis, including:
  - Compute Wasserstein distance matrix.
  - Betti curves.
  - Delay embedding (Phase 2.3.1).

- `--verbose`  
  Enables all the debug statements to view the data in command line.