import argparse
import os
import glob
import shutil
import numpy as np
from collections import Counter
from music21 import converter, corpus, note, chord
from ripser import ripser
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from sklearn.ensemble import RandomForestClassifier
import joblib
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

MAX_POINTS = 900          # cap rows sent to Ripser (biggest speed lever)
DEDUP_CONSECUTIVE = True  # remove consecutive identical rows before downsample
BACH_FILTER = ".6"        # only Bach .6 movements (4-part chorales); fallback if none
TEMP_DIR = "temporary"    # corpus-derived MIDIs are written here

# ===============================
# Temp-dir helpers (for corpus only)
# ===============================
def clean_temp_dir(path: str):
    """Delete and recreate the temp dir so corpus MIDIs don't pile up."""
    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path, exist_ok=True)

def write_temp_midi(score, prefix: str, idx: int, temp_dir: str = TEMP_DIR):
    os.makedirs(temp_dir, exist_ok=True)
    fp = os.path.join(temp_dir, f"{prefix}_{idx:04d}.mid")
    try:
        score.write('midi', fp=fp)
        return fp
    except Exception as e:
        print(f"⚠️ Failed to write {prefix} #{idx} to {fp}: {e}")
        return None

# ======================================
# TDAAnalyzerStandalone with encodings
# ======================================
class TDAAnalyzerStandalone:
    def __init__(self, encoding='ic'):
        self.encoding = encoding
        # precompute for shruti mapping
        self._shruti_freqs = np.array([
            1.0, 256/243, 16/15, 10/9, 9/8, 32/27, 6/5,
            5/4, 81/64, 4/3, 27/20, 45/32, 729/512,
            3/2, 128/81, 8/5, 5/3, 27/16, 16/9, 9/5,
            15/8, 243/128
        ], dtype=np.float64)
        self._log2_shruti = np.log2(self._shruti_freqs)

    # ---------- encoders ----------
    def pc_vector(self, chord_notes):
        vec = np.zeros(12, dtype=np.float32)
        for p in chord_notes:
            if isinstance(p, note.Note):
                vec[p.pitch.pitchClass] = 1
            elif isinstance(p, chord.Chord):
                for n in p.notes:
                    vec[n.pitch.pitchClass] = 1
        return vec

    def ic_vector(self, chord_notes):
        vec = np.zeros(6, dtype=np.float32)
        pitches = []
        for p in chord_notes:
            if isinstance(p, note.Note):
                pitches.append(p.pitch.midi)
            elif isinstance(p, chord.Chord):
                pitches.extend(n.pitch.midi for n in p.notes)
        for i in range(len(pitches)):
            for j in range(i + 1, len(pitches)):
                interval = abs(pitches[i] - pitches[j]) % 12
                interval = min(interval, 12 - interval)
                if 1 <= interval <= 6:
                    vec[int(interval - 1)] += 1
        s = np.sum(vec)
        return (vec / s).astype(np.float32) if s > 0 else vec

    def shruti_vector(self, chord_notes):
        vec = np.zeros(22, dtype=np.float32)
        pitches = []
        for p in chord_notes:
            if isinstance(p, note.Note):
                pitches.append(p.pitch.frequency)
            elif isinstance(p, chord.Chord):
                pitches.extend(n.pitch.frequency for n in p.notes)
        if not pitches:
            return vec
        base = pitches[0] if pitches[0] != 0 else 1.0
        for f in pitches:
            ratio = f / base if base != 0 else 1.0
            idx = int(np.argmin(np.abs(np.log2(ratio) - self._log2_shruti)))
            vec[idx] += 1.0
        s = np.sum(vec)
        return (vec / s).astype(np.float32) if s > 0 else vec

    def pentatonic_vector(self, chord_notes):
        scale_bins = [0, 2, 4, 7, 9]
        vec = np.zeros(5, dtype=np.float32)
        pitches = []
        for p in chord_notes:
            if isinstance(p, note.Note):
                pitches.append(p.pitch.pitchClass)
            elif isinstance(p, chord.Chord):
                pitches.extend(n.pitch.pitchClass for n in p.notes)
        for pitch in pitches:
            if pitch in scale_bins:
                idx = scale_bins.index(pitch)
                vec[idx] += 1.0
        s = np.sum(vec)
        return (vec / s).astype(np.float32) if s > 0 else vec

    # ---------- helpers ----------
    def _encoding_for_label(self, label):
        base = self.encoding
        l = label.lower()
        if 'hindustani' in l:
            return 'shruti'
        if 'japanese' in l:
            return 'pentatonic'
        return base

    def _needs_chordify(self, label):
        # Bach chorales come as multi-voice streams; chordify to get vertical chords.
        return label.lower() == 'bach'

    def _dedup_consecutive(self, pts):
        """Remove consecutive duplicate rows (speed win for sustained/repeated chords)."""
        if pts.shape[0] < 2:
            return pts
        keep = [0]
        last = pts[0]
        for i in range(1, pts.shape[0]):
            if not np.array_equal(pts[i], last):
                keep.append(i)
                last = pts[i]
        return pts[np.array(keep, dtype=int)]

    def encode_chords(self, score, encoding=None):
        if encoding is None:
            encoding = self.encoding
        try:
            flat_score = score.flatten()
        except Exception:
            return np.empty((0, ), dtype=np.float32), 0
        out = []
        for element in flat_score.notes:
            if isinstance(element, (chord.Chord, note.Note)):
                if encoding == 'pc':
                    vec = self.pc_vector([element])
                elif encoding == 'ic':
                    vec = self.ic_vector([element])
                elif encoding == 'shruti':
                    vec = self.shruti_vector([element])
                elif encoding == 'pentatonic':
                    vec = self.pentatonic_vector([element])
                else:
                    vec = self.ic_vector([element])
                out.append(vec)
        if not out:
            return np.empty((0, ), dtype=np.float32), 0

        pts = np.asarray(out, dtype=np.float32)

        # 1) Deduplicate consecutive rows
        if DEDUP_CONSECUTIVE:
            pts = self._dedup_consecutive(pts)

        # 2) Downsample (uniform stride) before Ripser
        if pts.shape[0] > MAX_POINTS:
            idx = np.linspace(0, pts.shape[0] - 1, MAX_POINTS, dtype=int)
            pts = pts[idx]

        # clean numerics
        pts = np.nan_to_num(pts, nan=0.0, posinf=0.0, neginf=0.0)
        return pts, pts.shape[0]

    def compute_persistence_diagram(self, point_cloud):
        if point_cloud.size == 0 or point_cloud.shape[0] < 2:
            return None
        try:
            return ripser(point_cloud.astype(np.float32), maxdim=1)  # H0 + H1
        except Exception:
            return None

    def summarize_diagram(self, diagram, summary_type='full'):
        if not diagram or 'dgms' not in diagram:
            return np.zeros(20, dtype=np.float32)  # 2*10 bins (H0,H1)
        if summary_type == 'H0':
            dgms = [diagram['dgms'][0]]
        elif summary_type == 'H1':
            dgms = [diagram['dgms'][1]]
        else:
            dgms = diagram['dgms'][:2]
        out = []
        for dgm in dgms:
            if dgm.size == 0:
                out.append(np.zeros(10, dtype=np.float32)); continue
            births = dgm[:, 0]; deaths = dgm[:, 1]
            lifespan = deaths - births
            lifespan = lifespan[np.isfinite(lifespan)]
            lifespan = lifespan[lifespan > 0]
            if lifespan.size == 0:
                out.append(np.zeros(10, dtype=np.float32)); continue
            max_life = float(np.max(lifespan))
            if not np.isfinite(max_life) or max_life <= 0:
                out.append(np.zeros(10, dtype=np.float32)); continue
            hist, _ = np.histogram(lifespan, bins=10, range=(0, max_life))
            hist = hist.astype(np.float32)
            s = float(np.sum(hist))
            out.append((hist / s) if s > 0 else hist)
        return np.concatenate(out).astype(np.float32)

    def process_file(self, filepath, label):
        try:
            enc = self._encoding_for_label(label)
            score = converter.parse(filepath)
            if self._needs_chordify(label):
                try:
                    score = score.chordify()
                except Exception as e:
                    print(f"chordify failed for {label} file {filepath}: {e}")
            pts, n = self.encode_chords(score, encoding=enc)
            if n < 2:
                return None
            diagram = self.compute_persistence_diagram(pts)
            if diagram is None:
                return None
            return self.summarize_diagram(diagram, summary_type='full')
        except Exception as e:
            print(f"Failed: {filepath} → {e}")
            return None

# ======================================
# CLI + Load MIDI + Train Classifier
# ======================================
def parse_args():
    parser = argparse.ArgumentParser(description="Train culture classifier using TDA")
    parser.add_argument('--encoding', choices=['pc', 'ic'], default='ic')
    parser.add_argument('--count', type=int, default=20)
    return parser.parse_args()

def load_midi_files(count):
    """
    Returns (file_paths, file_labels), with corpus items written into TEMP_DIR.
    """
    print("Loading MIDI files...")
    # Clean temp dir so corpus MIDIs go to a fresh place each run
    clean_temp_dir(TEMP_DIR)

    midi_files = []
    labels = []

    # Folders only for these
    for comp in ['hindustani', 'japanese', 'speech']:
        paths = glob.glob(f'./{comp}/*.mid')
        for p in sorted(paths)[:count]:
            midi_files.append(p)
            labels.append(comp)

    # Mozart: folder first, then corpus fallback (write corpus MIDIs into TEMP_DIR)
    moz_folder = sorted(glob.glob('./mozart/*.mid'))[:count]
    for p in moz_folder:
        midi_files.append(p)
        labels.append('mozart')

    remaining = max(0, count - len(moz_folder))
    if remaining > 0:
        try:
            moz_refs_all = corpus.getComposer('mozart')[:remaining]
            for i, ref in enumerate(moz_refs_all):
                try:
                    parsed = corpus.parse(ref)
                    fp = write_temp_midi(parsed, prefix='mozart', idx=i, temp_dir=TEMP_DIR)
                    if fp:
                        midi_files.append(fp)
                        labels.append('mozart')
                except Exception as e:
                    print(f"Failed to parse mozart corpus #{i}: {e}")
        except Exception as e:
            print(f"Skipping mozart corpus: {e}")

    # Bach: corpus only (filter to .6 if available), write into TEMP_DIR
    try:
        bach_refs_all = list(corpus.getComposer('bach'))
        bach_filtered = [r for r in bach_refs_all if BACH_FILTER in str(r)]
        refs = bach_filtered if bach_filtered else bach_refs_all
        for i, ref in enumerate(refs[:count]):
            try:
                parsed = corpus.parse(ref)
                fp = write_temp_midi(parsed, prefix='bach', idx=i, temp_dir=TEMP_DIR)
                if fp:
                    midi_files.append(fp)
                    labels.append('bach')
            except Exception as e:
                print(f"Failed to parse bach corpus #{i}: {e}")
    except Exception as e:
        print(f"Skipping bach entirely: {e}")

    print(f"Loaded {len(midi_files)} files from {set(labels)}")
    return midi_files, labels

def main():
    args = parse_args()
    analyzer = TDAAnalyzerStandalone(encoding=args.encoding)

    files, labels = load_midi_files(count=args.count)

    print("🔬 Extracting topology summaries (H0 + H1) serially...")
    X, y = [], []

    # All files (folders + TEMP_DIR corpus files)
    for fp, lbl in zip(files, labels):
        s = analyzer.process_file(fp, lbl)
        if s is not None:
            X.append(s); y.append(lbl)

    if len(X) < 3:
        print("No valid samples. Exiting.")
        return

    print("Samples per class (used):", Counter(y))

    print(f"Training RF on {len(X)} samples...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=42
    )
    clf = RandomForestClassifier(
        n_estimators=300,
        min_samples_leaf=2,
        class_weight='balanced_subsample',
        random_state=42
    )
    clf.fit(X_train, y_train)
    preds = clf.predict(X_test)

    print("\n Classification Report:")
    print(classification_report(y_test, preds))
    joblib.dump(clf, 'rf_model.joblib')
    print(" Saved trained model to rf_model.joblib")

if __name__ == '__main__':
    main()
