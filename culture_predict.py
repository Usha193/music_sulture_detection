import argparse
import os
import numpy as np
from music21 import converter, note, chord
from ripser import ripser
import joblib
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

KNOWN_CLASSES = ['bach', 'mozart', 'hindustani', 'japanese']
CONFIDENCE_THRESHOLD = 0.6  # You can adjust this

class TDAAnalyzerStandalone:
    def __init__(self, encoding='ic'):
        self.encoding = encoding

    def pc_vector(self, chord_notes):
        vec = np.zeros(12)
        for p in chord_notes:
            if isinstance(p, note.Note):
                vec[p.pitch.pitchClass] = 1
            elif isinstance(p, chord.Chord):
                for n in p.notes:
                    vec[n.pitch.pitchClass] = 1
        return vec

    def ic_vector(self, chord_notes):
        vec = np.zeros(6)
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
                    vec[interval - 1] += 1
        return vec / np.sum(vec) if np.sum(vec) > 0 else vec

    def encode_chords(self, score):
        chords = []
        try:
            flat_score = score.flatten()
        except Exception:
            return np.empty((0,))
        for element in flat_score.notes:
            if isinstance(element, (note.Note, chord.Chord)):
                if self.encoding == 'pc':
                    vec = self.pc_vector([element])
                else:
                    vec = self.ic_vector([element])
                chords.append(vec)
        return np.array(chords)

    def compute_persistence_diagram(self, point_cloud):
        if point_cloud.size == 0 or point_cloud.shape[0] < 2:
            return None
        return ripser(point_cloud)

    def summarize_diagram(self, diagram):
        if not diagram or 'dgms' not in diagram:
            return np.zeros(20)
        summary = []
        for dgm in diagram['dgms'][:2]:
            if dgm.size == 0:
                summary.append(np.zeros(10))
                continue
            lifespan = dgm[:, 1] - dgm[:, 0]
            lifespan = lifespan[np.isfinite(lifespan)]
            lifespan = lifespan[lifespan > 0]
            if lifespan.size == 0:
                summary.append(np.zeros(10))
                continue
            hist, _ = np.histogram(lifespan, bins=10, range=(0, np.max(lifespan)))
            summary.append(hist / np.sum(hist) if np.sum(hist) > 0 else hist)
        return np.concatenate(summary)

    def process_file(self, filepath):
        score = converter.parse(filepath)
        chords = self.encode_chords(score)
        if chords.shape[0] < 2:
            return None
        diagram = self.compute_persistence_diagram(chords)
        if diagram is None:
            return None
        return self.summarize_diagram(diagram)

def main():
    parser = argparse.ArgumentParser(description="Predict culture from a MIDI file")
    parser.add_argument("midi_file", help="Path to MIDI file")
    parser.add_argument("--encoding", choices=["pc", "ic"], default="ic")
    args = parser.parse_args()

    if not os.path.exists(args.midi_file):
        print(f"File not found: {args.midi_file}")
        return

    model_path = "rf_model.joblib"
    if not os.path.exists(model_path):
        print(f"Trained model not found at: {model_path}")
        return

    clf = joblib.load(model_path)
    analyzer = TDAAnalyzerStandalone(encoding=args.encoding)

    summary = analyzer.process_file(args.midi_file)
    if summary is None:
        print("Could not process MIDI file.")
        return

    probs = clf.predict_proba([summary])[0]
    classes = clf.classes_

    # Show probabilities
    print("\n Probabilities:")
    for c, p in zip(classes, probs):
        print(f"  {c}: {p:.3f}")

    # Pick top prediction
    top_idx = np.argmax(probs)
    top_class = classes[top_idx]
    top_prob = probs[top_idx]

    if top_class in KNOWN_CLASSES and top_prob >= CONFIDENCE_THRESHOLD:
        print(f"\nPredicted culture: {top_class} ({top_prob:.2%} confidence)")
    else:
        print("\nNot part of the four known cultures.")

if __name__ == "__main__":
    main()
