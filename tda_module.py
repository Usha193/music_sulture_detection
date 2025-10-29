# tda_module.py
import numpy as np
from music21 import converter, corpus
from music21 import stream, note
from music21 import instrument
import pandas as pd
from ripser import ripser
import os
import soundfile as sf
from sklearn.manifold import TSNE
from sklearn.cluster import KMeans
from sklearn.svm import SVC
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from scipy.stats import f_oneway
from statistics import StatisticsError
from persim.landscapes import PersLandscapeExact
from persim import wasserstein, bottleneck
import librosa
import glob
from scipy.signal import hilbert
from scipy.signal import decimate


# Configuration constants
CLUSTER_RANDOM_STATE = 42
CLUSTER_MAX_CLUSTERS = 10

class TDAAnalyzer:
    def __init__(self, encode_func):
        # Constructor: takes a chord encoding function (e.g., pc_vector, ic_vector)
        self.encode = encode_func

    def pc_vector(self, chord):
        # Returns a 12-dim pitch class vector (binary) for the chord
        v = np.zeros(12)
        for p in chord.pitchClasses:
            v[p] = 1
        return v
    
    def ic_vector(self, chord):
        # Returns a 6-dim interval class vector (binary) for the chord
        v = np.zeros(6)
        pcs = chord.pitchClasses
        for i, p1 in enumerate(pcs):
            for p2 in pcs[i+1:]:
                try:
                    ic = abs(p1 - p2) % 12
                    ic_class = min(ic, 12 - ic)
                    if 1 <= ic_class <= 6:
                        v[ic_class - 1] += 1
                except (ValueError, TypeError, AttributeError):
                    pass  # Skip invalid note intervals
        return v

    def summarize_diagram(self, dgms):
        # Summarizes a persistence diagram across H0, H1, H2 using count, mean, max persistence
        summary = []
        for dim in [0, 1, 2]:
            if dim >= len(dgms):
                summary.extend([0, 0.0, 0.0])
                continue
            features = dgms[dim]
            if len(features) == 0:
                summary.extend([0, 0.0, 0.0])
            else:
                pers = features[:, 1] - features[:, 0]
                summary.extend([len(pers), np.mean(pers), np.max(pers)])
        return summary

    def load_chorales(self, composer='bach', filter_str=None, max_files=10):
        from music21 import instrument  # ensure imported at top

        # Composer-based fallback instruments
        default_instr = {
            'hindustani': instrument.Sitar(),
            'japanese': instrument.Shakuhachi(),
            'bach': instrument.Harpsichord(),
            'mozart': instrument.Violin(),
            'speech': instrument.Organ()
        }

        paths = corpus.getComposer(composer)
        valid_ids = []
        valid_streams = []

        for p in paths:
            if filter_str and filter_str not in str(p):
                continue
            try:
                s = converter.parse(p)

                # Smart instrument assignment
                if not s.parts or not s.parts[0].getInstrument(returnDefault=False):
                    inferred = s.getInstrument(returnDefault=True)
                    if inferred.instrumentName == "Instrument":  # GenericInstrument fallback
                        fallback = default_instr.get(composer.lower(), instrument.Piano())
                        s.insert(0, fallback)
                    else:
                        s.insert(0, inferred)

                valid_ids.append(str(p))
                valid_streams.append(s)
            except Exception as e:
                print(f" Skipping problematic file: {p} ({e})")
                continue
            if len(valid_ids) >= max_files:
                break

        return valid_ids, valid_streams

    def load_folder(self, folder_name, base_dir='.', max_files=10):

        default_instr = {
            'hindustani': instrument.Sitar(),
            'japanese': instrument.Shakuhachi(),
            'bach': instrument.Harpsichord(),
            'mozart': instrument.Violin(),
            'speech': instrument.Organ()
        }

        folder_path = os.path.join(base_dir, folder_name)
        if not os.path.exists(folder_path):
            print(f"Warning: Folder {folder_path} does not exist")
            return [], []

        midi_files = [os.path.join(folder_path, f) for f in os.listdir(folder_path)
                    if f.lower().endswith(('.mid', '.midi')) and os.path.exists(os.path.join(folder_path, f))]
        midi_files = midi_files[:max_files]
        ids = []
        streams = []

        for f in midi_files:
            try:
                if os.path.exists(f):
                    s = converter.parse(f)

                    # Smart instrument assignment
                    if not s.parts or not s.parts[0].getInstrument(returnDefault=False):
                        inferred = s.getInstrument(returnDefault=True)
                        if inferred.instrumentName == "Instrument":
                            fallback = default_instr.get(folder_name.lower(), instrument.Piano())
                            s.insert(0, fallback)
                        else:
                            s.insert(0, inferred)

                    ids.append(os.path.basename(f))
                    streams.append(s)
                else:
                    print(f"Warning: Skipping missing file {f}")
            except Exception as e:
                print(f"Warning: Failed to parse {f}: {e}")

        return ids, streams

    def process_chorales(self, chorale_ids, streams, composer, summary_type='cross', midi_output_dir=None, full_encode_func=None, cross_encode_func=None):
        """ Processes a list of chorale streams and computes topological summaries.
        Args:
            chorale_ids: List of chorale identifiers (e.g., filenames).
            streams: List of music21 Stream objects.
            summary_type: 'cross', 'full', or 'both' to specify which summaries to compute.
            midi_output_dir: Directory to save MIDI files (optional).
            full_encode_func: Function to encode chords for full summary.
            cross_encode_func: Function to encode chords for cross summary.
        Returns:
            summaries: List of computed topological summaries.
            diagrams: List of persistence diagrams.
            labels: List of chorale labels (e.g., filenames).
            midi_paths: List of paths to saved MIDI files (if any).
        """
        summaries = []
        labels = []
        diagrams = []
        midi_paths = []

        if midi_output_dir and not os.path.exists(midi_output_dir):
            os.makedirs(midi_output_dir)

        for fid, stream in zip(chorale_ids, streams):
            chords = stream.chordify().recurse().getElementsByClass('Chord')
            if len(chords) < 2:
                continue

            # ---- FULL summary ----
            X_full = np.vstack([full_encode_func(c) for c in chords]).astype(np.float32)
            if np.allclose(np.std(X_full), 0):
                continue
            dgms_full = ripser(X_full, maxdim=1)['dgms']

            # ---- CROSS summary ----
            X_cross = np.vstack([cross_encode_func(c) for c in chords]).astype(np.float32)
            if np.allclose(np.std(X_cross), 0):
                continue
            dgms_cross = ripser(X_cross, maxdim=1)['dgms']

            # Store full and/or cross
            if summary_type in ['cross', 'both']:
                cross_summary = self.compute_topology_summary(dgms_cross)
                cross_summary = np.nan_to_num(cross_summary, nan=0.0, posinf=0.0, neginf=0.0)

            if summary_type in ['full', 'both']:
                full_summary = self.summarize_diagram(dgms_full)
                full_summary = np.nan_to_num(full_summary, nan=0.0, posinf=0.0, neginf=0.0)

            if summary_type == 'cross':
                summaries.append(cross_summary)
            elif summary_type == 'full':
                summaries.append(full_summary)
            elif summary_type == 'both':
                summaries.append((cross_summary, full_summary))

            # Save label and diagram
            diagrams.append(dgms_full)  # we store FULL diagram for display
            label = os.path.splitext(os.path.basename(fid))[0][:8]
            labels.append(label)

            # Save MIDI only for Bach and Mozart
            midi_filename = None
            if midi_output_dir and composer.lower() in ['bach', 'mozart']:
                midi_filename = f"{label}.mid"
                midi_path = os.path.join(midi_output_dir, midi_filename)

                try:
                    # Reset invalid instrument/channel settings before MIDI export
                    for part in stream.parts:
                        for instr in part.recurse().getElementsByClass('Instrument'):
                            instr.midiChannel = None
                            instr.midiProgram = None
                        for note_obj in part.recurse().notes:
                            if hasattr(note_obj, 'midiChannel'):
                                note_obj.midiChannel = None

                    stream.write('midi', fp=midi_path)
                    print(f" MIDI written: {midi_filename}")
                except Exception as e:
                    print(f" Failed to write MIDI for {label} ({composer}): {e}")
                    midi_filename = None

            # Append to list (None if not written or not Bach/Mozart)
            midi_paths.append(midi_filename)


        return summaries, diagrams, labels, midi_paths
    
    
    def compute_topology_summary(self, dgms):
        """
        Returns a compact summary vector:
        [num_H0, mean_H0, max_H0, num_H1, mean_H1, max_H1, persistence_entropy]
        """
        summary = []
        
        # Safe access
        H0 = dgms[0] if len(dgms) > 0 else np.zeros((0,2))
        H1 = dgms[1] if len(dgms) > 1 else np.zeros((0,2))

        def features(dgm):
            if len(dgm) == 0:
                return [0, 0.0, 0.0]
            pers = dgm[:, 1] - dgm[:, 0]
            return [len(pers), np.mean(pers), np.max(pers)]
        
        h0_feats = features(H0)
        h1_feats = features(H1)

        # Persistence entropy (across all dims)
        all_pers = []
        for dgm in dgms:
            if len(dgm) > 0:
                pers = dgm[:, 1] - dgm[:, 0]
                all_pers.extend(pers.tolist())
        
        all_pers = np.array(all_pers)
        all_pers = np.nan_to_num(all_pers, nan=0.0, posinf=0.0, neginf=0.0)
        total_persistence = np.sum(all_pers)
        if total_persistence > 0.0:
            probs = all_pers / total_persistence
            entropy = -np.sum(probs * np.log(probs + 1e-12))
        else:
            entropy = 0.0


        # Final summary vector
        summary.extend(h0_feats)
        summary.extend(h1_feats)
        summary.append(entropy)

        return summary
    

    def shruti_vector(self, chord):
        """
        Hindustani music shruti encoding based on actual music theory.
        
        Instead of arbitrary modulo 22, we map to the 12 chromatic notes used in 
        modern Hindustani music practice, with emphasis on the notes that appear
        in common ragas. This is more practical than trying to handle microtones
        in MIDI files which don't support true shruti.
        """
        # Map to 12 chromatic pitches but weight by importance in Hindustani music
        # Sa (tonic) = 0, komal Re = 1, Re = 2, komal Ga = 3, Ga = 4, Ma = 5, 
        # tivra Ma = 6, Pa = 7, komal Dha = 8, Dha = 9, komal Ni = 10, Ni = 11
        
        # Common intervals in Hindustani music (from Sa)
        # These represent the most frequently used pitches across ragas
        hindustani_weights = {
            0: 2.0,   # Sa (tonic) - most important
            1: 0.8,   # komal Re
            2: 1.0,   # shuddh Re  
            3: 0.9,   # komal Ga
            4: 1.0,   # shuddh Ga
            5: 1.5,   # shuddh Ma
            6: 0.7,   # tivra Ma
            7: 1.8,   # Pa (perfect fifth) - second most important
            8: 0.8,   # komal Dha
            9: 1.0,   # shuddh Dha
            10: 0.9,  # komal Ni
            11: 1.0   # shuddh Ni
        }
        
        v = np.zeros(12)
        for p in chord.pitches:
            pc = p.pitchClass
            # Weight by importance in Hindustani music
            v[pc] = hindustani_weights.get(pc, 1.0)
        
        # Normalize to maintain consistent vector magnitude
        if np.sum(v) > 0:
            v = v / np.sum(v)
        
        return v

    def pentatonic_vector(self, chord):
        # Japanese scale vectors - using actual Japanese scales instead of Western pentatonic
        # Default to Hirajoshi scale, one of the most common Japanese scales
        # Hirajoshi: C D Eb G Ab (intervals: 1-2-b3-5-b6)
        japanese_scales = {
            'hirajoshi': [0, 2, 3, 7, 8],   # C D Eb G Ab
            'insen': [0, 1, 5, 7, 10],      # C Db F G Bb
            'yo': [0, 2, 5, 7, 9],          # C D F G A (major pentatonic character)
            'iwato': [0, 1, 5, 6, 10],      # C Db F Gb Bb (darker character)
            'kumoi': [0, 2, 3, 7, 9]        # C D Eb G A
        }
        
        # Use Hirajoshi as default Japanese scale
        scale = japanese_scales['hirajoshi']
        v = np.zeros(len(scale))
        
        for p in chord.pitchClasses:
            if p in scale:
                v[scale.index(p)] = 1
        return v
    
    def raga_vector(self, chord, raga='bhairav'):
        """
        Enhanced Hindustani raga-specific encoding.
        
        Each raga has specific allowed notes (vadi, samvadi, etc.)
        This gives more culturally accurate encoding than generic shruti.
        """
        # Common ragas with their characteristic note sets (as pitch classes)
        # Using the most common interpretation in 12-TET tuning
        raga_scales = {
            'bhairav': [0, 1, 4, 5, 7, 8, 11],      # Sa komal Re Ga Ma Pa komal Dha Ni
            'yaman': [0, 2, 4, 6, 7, 9, 11],        # Sa Re Ga tivra Ma Pa Dha Ni
            'bilawal': [0, 2, 4, 5, 7, 9, 11],      # Sa Re Ga Ma Pa Dha Ni (major scale)
            'kafi': [0, 2, 3, 5, 7, 9, 10],         # Sa Re komal Ga Ma Pa Dha komal Ni
            'bhairavi': [0, 1, 3, 5, 7, 8, 10],     # Sa komal Re komal Ga Ma Pa komal Dha komal Ni
            'todi': [0, 1, 3, 6, 7, 8, 11],         # Sa komal Re komal Ga tivra Ma Pa komal Dha Ni
            'marwa': [0, 1, 4, 6, 7, 9, 11],        # Sa komal Re Ga tivra Ma Pa Dha Ni
            'purvi': [0, 1, 4, 6, 7, 8, 11],        # Sa komal Re Ga tivra Ma Pa komal Dha Ni
            'deshkar': [0, 2, 4, 7, 9],             # Sa Re Ga Pa Dha (pentatonic)
            'bhupali': [0, 2, 4, 7, 9],             # Sa Re Ga Pa Dha (same as deshkar)
        }
        
        if raga not in raga_scales:
            # Default to bhairav if unknown raga
            scale = raga_scales['bhairav']
        else:
            scale = raga_scales[raga]
        
        v = np.zeros(len(scale))
        for p in chord.pitches:
            pc = p.pitchClass
            if pc in scale:
                v[scale.index(pc)] = 1
                
        return v
    
    def japanese_scale_vector(self, chord, scale_type='hirajoshi'):
        """
        Enhanced Japanese scale encoding with multiple scale options.
        
        Args:
            chord: music21 chord object
            scale_type: one of 'hirajoshi', 'insen', 'yo', 'iwato', 'kumoi'
        
        Returns:
            Binary vector indicating presence of notes in the chosen Japanese scale
        """
        japanese_scales = {
            'hirajoshi': [0, 2, 3, 7, 8],   # C D Eb G Ab - most common in traditional Japanese music
            'insen': [0, 1, 5, 7, 10],      # C Db F G Bb - used in Buddhist chanting
            'yo': [0, 2, 5, 7, 9],          # C D F G A - bright, major character
            'iwato': [0, 1, 5, 6, 10],      # C Db F Gb Bb - dark, mysterious character
            'kumoi': [0, 2, 3, 7, 9]        # C D Eb G A - used in shamisen music
        }
        
        if scale_type not in japanese_scales:
            raise ValueError(f"Unknown Japanese scale: {scale_type}. Choose from {list(japanese_scales.keys())}")
        
        scale = japanese_scales[scale_type]
        v = np.zeros(len(scale))
        
        for p in chord.pitchClasses:
            if p in scale:
                v[scale.index(p)] = 1
        return v
    
    def western_scale_vector(self, chord, scale_type='major'):
        """
        Western scale encoding with common scales and modes.
        
        Args:
            chord: music21 chord object
            scale_type: scale/mode name
            
        Returns:
            Binary vector indicating presence of notes in the chosen Western scale
        """
        western_scales = {
            # Common scales
            'major': [0, 2, 4, 5, 7, 9, 11],           # C D E F G A B (Ionian)
            'minor': [0, 2, 3, 5, 7, 8, 10],           # C D Eb F G Ab Bb (natural minor/Aeolian)
            'harmonic_minor': [0, 2, 3, 5, 7, 8, 11],  # C D Eb F G Ab B
            'melodic_minor': [0, 2, 3, 5, 7, 9, 11],   # C D Eb F G A B (ascending)
            
            # Church modes
            'dorian': [0, 2, 3, 5, 7, 9, 10],          # C D Eb F G A Bb
            'phrygian': [0, 1, 3, 5, 7, 8, 10],        # C Db Eb F G Ab Bb
            'lydian': [0, 2, 4, 6, 7, 9, 11],          # C D E F# G A B
            'mixolydian': [0, 2, 4, 5, 7, 9, 10],      # C D E F G A Bb
            'locrian': [0, 1, 3, 5, 6, 8, 10],         # C Db Eb F Gb Ab Bb
            
            # Jazz scales
            'blues': [0, 3, 5, 6, 7, 10],              # C Eb F F# G Bb
            'bebop_major': [0, 2, 4, 5, 7, 8, 9, 11],  # C D E F G G# A B
            'whole_tone': [0, 2, 4, 6, 8, 10],         # C D E F# G# Bb
            
            # Other common scales
            'pentatonic_major': [0, 2, 4, 7, 9],       # C D E G A
            'pentatonic_minor': [0, 3, 5, 7, 10],      # C Eb F G Bb
            'chromatic': list(range(12))               # All 12 semitones
        }
        
        if scale_type not in western_scales:
            # Default to major scale
            scale = western_scales['major']
        else:
            scale = western_scales[scale_type]
            
        v = np.zeros(len(scale))
        
        for p in chord.pitchClasses:
            if p in scale:
                v[scale.index(p)] = 1
        return v
    
    def culture_specific_vector(self, chord, culture='western', scale_type=None):
        """
        Unified culture-aware encoding that automatically selects appropriate scales.
        
        Args:
            chord: music21 chord object
            culture: 'western', 'japanese', 'hindustani'
            scale_type: specific scale within culture (optional)
            
        Returns:
            Culture-appropriate encoding vector
        """
        if culture == 'western':
            return self.western_scale_vector(chord, scale_type or 'major')
        elif culture == 'japanese':
            return self.japanese_scale_vector(chord, scale_type or 'hirajoshi')
        elif culture == 'hindustani':
            if scale_type:
                return self.raga_vector(chord, scale_type)
            else:
                return self.shruti_vector(chord)
        else:
            # Default to pitch class vector
            return self.pc_vector(chord)
    
    def detect_culture(self, piece):
        """
        Automatically detect the cultural origin of a musical piece.
        
        Args:
            piece: music21 stream object
            
        Returns:
            tuple: (culture, confidence, details)
        """
        # Extract all pitches from the piece
        pitches = []
        for element in piece.flatten():
            if 'Note' in element.classes:
                pitches.append(element.pitch.pitchClass)
        
        if not pitches:
            return ('unknown', 0.0, 'No notes found')
        
        # Count pitch class occurrences
        pitch_counts = np.zeros(12)
        for pc in pitches:
            pitch_counts[pc] += 1
        
        # Normalize
        pitch_distribution = pitch_counts / np.sum(pitch_counts)
        
        # Define cultural scale profiles
        cultural_profiles = {
            'western': {
                'scales': {
                    'major': [0, 2, 4, 5, 7, 9, 11],
                    'minor': [0, 2, 3, 5, 7, 8, 10],
                    'dorian': [0, 2, 3, 5, 7, 9, 10]
                },
                'weight': 1.0
            },
            'japanese': {
                'scales': {
                    'hirajoshi': [0, 2, 3, 7, 8],
                    'insen': [0, 1, 5, 7, 10],
                    'yo': [0, 2, 5, 7, 9]
                },
                'weight': 1.2  # Pentatonic scales need higher weight
            },
            'hindustani': {
                'scales': {
                    'bhairav': [0, 1, 4, 5, 7, 8, 11],
                    'yaman': [0, 2, 4, 6, 7, 9, 11],
                    'bilawal': [0, 2, 4, 5, 7, 9, 11]
                },
                'weight': 0.9
            }
        }
        
        # Calculate fit scores for each culture
        culture_scores = {}
        best_scales = {}
        
        for culture, profile in cultural_profiles.items():
            max_score = 0
            best_scale = None
            
            for scale_name, scale_pcs in profile['scales'].items():
                # Calculate how well the piece fits this scale
                scale_score = 0
                for pc in scale_pcs:
                    scale_score += pitch_distribution[pc]
                
                # Penalize notes outside the scale
                outside_penalty = 0
                for pc in range(12):
                    if pc not in scale_pcs and pitch_distribution[pc] > 0:
                        outside_penalty += pitch_distribution[pc] * 0.5
                
                final_score = (scale_score - outside_penalty) * profile['weight']
                
                if final_score > max_score:
                    max_score = final_score
                    best_scale = scale_name
            
            culture_scores[culture] = max_score
            best_scales[culture] = best_scale
        
        # Find best matching culture
        best_culture = max(culture_scores, key=culture_scores.get)
        confidence = culture_scores[best_culture]
        
        # Generate details
        details = {
            'best_scale': best_scales[best_culture],
            'all_scores': culture_scores,
            'pitch_distribution': pitch_distribution.tolist(),
            'total_notes': len(pitches)
        }
        
        # Adjust confidence to 0-1 range
        confidence = min(1.0, max(0.0, confidence))
        
        return (best_culture, confidence, details)
    
    def detect_culture_batch(self, file_paths):
        """
        Detect culture for multiple MIDI files.
        
        Args:
            file_paths: List of paths to MIDI files
            
        Returns:
            Dictionary mapping file paths to (culture, confidence) tuples
        """
        results = {}
        
        for file_path in file_paths:
            try:
                piece = converter.parse(file_path)
                culture, confidence, details = self.detect_culture(piece)
                results[file_path] = {
                    'culture': culture,
                    'confidence': confidence,
                    'best_scale': details['best_scale']
                }
            except Exception as e:
                results[file_path] = {
                    'culture': 'error',
                    'confidence': 0.0,
                    'error': str(e)
                }
        
        return results
    
    def analyze_cultural_rhythm(self, piece, culture='western'):
        """
        Analyze rhythm patterns specific to cultural traditions.
        
        Args:
            piece: music21 stream object
            culture: 'western', 'japanese', 'hindustani'
            
        Returns:
            Dictionary with rhythm features
        """
        # Extract onset times and durations
        onsets = []
        durations = []
        for element in piece.flatten():
            if 'Note' in element.classes or 'Rest' in element.classes:
                onsets.append(element.offset)
                durations.append(element.duration.quarterLength)
        
        if not onsets:
            return {'error': 'No rhythmic elements found'}
        
        # Calculate inter-onset intervals (IOIs)
        iois = np.diff(onsets) if len(onsets) > 1 else []
        
        # Cultural-specific rhythm analysis
        rhythm_features = {
            'num_notes': len(onsets),
            'total_duration': max(onsets) + durations[-1] if durations else 0,
            'mean_ioi': np.mean(iois) if len(iois) > 0 else 0,
            'ioi_variance': np.var(iois) if len(iois) > 0 else 0
        }
        
        if culture == 'western':
            # Western rhythm: focus on meter and syncopation
            rhythm_features.update(self._analyze_western_rhythm(onsets, durations))
        elif culture == 'japanese':
            # Japanese rhythm: ma (space/silence) and flexible timing
            rhythm_features.update(self._analyze_japanese_rhythm(onsets, durations, iois))
        elif culture == 'hindustani':
            # Hindustani rhythm: tala cycles and complex patterns
            rhythm_features.update(self._analyze_hindustani_rhythm(onsets, durations, iois))
        
        return rhythm_features
    
    def _analyze_western_rhythm(self, onsets, durations):
        """Analyze Western rhythmic features: meter, syncopation."""
        features = {}
        
        # Detect beat strength (downbeat vs upbeat)
        beat_strengths = []
        for onset in onsets:
            # Simple heuristic: notes on integer beats are strong
            beat_position = onset % 1.0
            if beat_position < 0.1:  # On the beat
                beat_strengths.append(1.0)
            elif abs(beat_position - 0.5) < 0.1:  # Off-beat
                beat_strengths.append(0.5)
            else:  # Syncopated
                beat_strengths.append(0.3)
        
        features['syncopation_ratio'] = sum(1 for s in beat_strengths if s < 0.5) / len(beat_strengths) if beat_strengths else 0
        features['mean_beat_strength'] = np.mean(beat_strengths) if beat_strengths else 0
        
        # Common Western rhythmic patterns
        # Check for triplet patterns (groups of 3)
        triplet_count = 0
        for i in range(len(durations) - 2):
            if abs(durations[i] - durations[i+1]) < 0.01 and abs(durations[i] - durations[i+2]) < 0.01:
                if abs(durations[i] - 0.333) < 0.1:  # Roughly triplet eighths
                    triplet_count += 1
        
        features['triplet_patterns'] = triplet_count
        features['dotted_rhythms'] = sum(1 for d in durations if abs(d % 0.5) > 0.1 and d > 0.5)
        
        return features
    
    def _analyze_japanese_rhythm(self, onsets, durations, iois):
        """Analyze Japanese rhythmic features: ma (silence), flexibility."""
        features = {}
        
        # Ma (間) - importance of space/silence
        silence_ratio = sum(1 for d in durations if d > 1.0) / len(durations) if durations else 0
        features['ma_silence_ratio'] = silence_ratio
        
        # Rhythmic flexibility - higher variance indicates more rubato
        features['timing_flexibility'] = np.std(iois) if len(iois) > 1 else 0
        
        # Jo-ha-kyū (序破急) - slow-accelerate-climax pattern
        if len(onsets) > 10:
            # Divide piece into three sections
            third = len(onsets) // 3
            section_tempos = []
            for i in range(3):
                start = i * third
                end = (i + 1) * third if i < 2 else len(onsets)
                section_iois = []
                for j in range(start + 1, end):
                    if j < len(onsets):
                        section_iois.append(onsets[j] - onsets[j-1])
                if section_iois:
                    # Smaller IOI = faster tempo
                    section_tempos.append(1.0 / np.mean(section_iois))
            
            if len(section_tempos) == 3:
                # Check if tempo increases (jo-ha-kyū pattern)
                features['jo_ha_kyu_pattern'] = int(
                    section_tempos[1] > section_tempos[0] and 
                    section_tempos[2] > section_tempos[1]
                )
            else:
                features['jo_ha_kyu_pattern'] = 0
        else:
            features['jo_ha_kyu_pattern'] = 0
        
        # Pentatonic rhythm groupings (groups of 5)
        five_groups = 0
        i = 0
        while i < len(durations) - 4:
            group_sum = sum(durations[i:i+5])
            if abs(group_sum - round(group_sum)) < 0.1:  # Roughly adds to whole beats
                five_groups += 1
                i += 5
            else:
                i += 1
        
        features['pentatonic_groupings'] = five_groups
        
        return features
    
    def _analyze_hindustani_rhythm(self, onsets, durations, iois):
        """Analyze Hindustani rhythmic features: tala cycles, complex patterns."""
        features = {}
        
        # Common tala cycles (in beats)
        tala_cycles = {
            'teentaal': 16,
            'ektaal': 12,
            'jhaptaal': 10,
            'rupak': 7,
            'dadra': 6
        }
        
        # Try to detect tala cycle
        best_tala = None
        best_score = 0
        
        for tala_name, cycle_length in tala_cycles.items():
            # Check if onsets align with this cycle
            cycle_positions = [onset % cycle_length for onset in onsets]
            # Count how many fall on important beats (sam, tali)
            important_beats = {0}  # Sam (first beat) is always important
            if cycle_length == 16:  # Teentaal
                important_beats.update({0, 4, 8, 12})
            elif cycle_length == 12:  # Ektaal
                important_beats.update({0, 2, 4, 6, 8, 10})
            
            score = sum(1 for pos in cycle_positions if any(abs(pos - ib) < 0.25 for ib in important_beats))
            score = score / len(onsets)
            
            if score > best_score:
                best_score = score
                best_tala = tala_name
        
        features['detected_tala'] = best_tala
        features['tala_alignment_score'] = best_score
        
        # Layakari (rhythmic variations) - detect complex patterns
        # Check for tihai (pattern repeated 3 times)
        tihai_patterns = 0
        pattern_length = 4  # Look for 4-note patterns
        for i in range(len(durations) - pattern_length * 3):
            pattern1 = durations[i:i+pattern_length]
            pattern2 = durations[i+pattern_length:i+2*pattern_length]
            pattern3 = durations[i+2*pattern_length:i+3*pattern_length]
            
            if (np.allclose(pattern1, pattern2, rtol=0.1) and 
                np.allclose(pattern2, pattern3, rtol=0.1)):
                tihai_patterns += 1
        
        features['tihai_patterns'] = tihai_patterns
        
        # Rhythmic density variations (characteristic of Hindustani music)
        if len(onsets) > 20:
            # Divide into sections and calculate density
            section_length = len(onsets) // 5
            densities = []
            for i in range(5):
                start = i * section_length
                end = (i + 1) * section_length if i < 4 else len(onsets)
                section_duration = onsets[end-1] - onsets[start] if end > start else 1
                section_notes = end - start
                densities.append(section_notes / section_duration if section_duration > 0 else 0)
            
            features['density_variation'] = np.std(densities)
        else:
            features['density_variation'] = 0
        
        return features
    
    def rhythm_complexity_score(self, piece, culture='auto'):
        """
        Calculate a rhythm complexity score based on cultural context.
        
        Args:
            piece: music21 stream object
            culture: 'auto', 'western', 'japanese', or 'hindustani'
            
        Returns:
            Complexity score (0-1) and details
        """
        if culture == 'auto':
            detected_culture, _, _ = self.detect_culture(piece)
            culture = detected_culture
        
        rhythm_features = self.analyze_cultural_rhythm(piece, culture)
        
        # Calculate complexity based on cultural expectations
        complexity = 0.0
        
        if culture == 'western':
            # Western complexity: syncopation, triplets, varied patterns
            complexity += rhythm_features.get('syncopation_ratio', 0) * 0.3
            complexity += min(rhythm_features.get('triplet_patterns', 0) / 5, 1.0) * 0.2
            complexity += min(rhythm_features.get('dotted_rhythms', 0) / 10, 1.0) * 0.2
            complexity += (1 - rhythm_features.get('mean_beat_strength', 0)) * 0.3
            
        elif culture == 'japanese':
            # Japanese complexity: use of ma, timing flexibility, jo-ha-kyū
            complexity += rhythm_features.get('ma_silence_ratio', 0) * 0.3
            complexity += min(rhythm_features.get('timing_flexibility', 0) / 0.5, 1.0) * 0.3
            complexity += rhythm_features.get('jo_ha_kyu_pattern', 0) * 0.2
            complexity += min(rhythm_features.get('pentatonic_groupings', 0) / 3, 1.0) * 0.2
            
        elif culture == 'hindustani':
            # Hindustani complexity: tala alignment, tihai, density variations
            complexity += (1 - rhythm_features.get('tala_alignment_score', 0)) * 0.2  # Less alignment = more complex
            complexity += min(rhythm_features.get('tihai_patterns', 0) / 3, 1.0) * 0.3
            complexity += min(rhythm_features.get('density_variation', 0) / 2.0, 1.0) * 0.5
        
        return min(complexity, 1.0), rhythm_features
    
    def validate_cultural_encoding(self, pieces_dict):
        """
        Validate that cultural encodings capture meaningful differences.
        
        Args:
            pieces_dict: Dictionary mapping culture names to lists of music21 streams
        
        Returns:
            Validation report as string
        """
        report = "\n--- Cultural Encoding Validation ---\n"
        
        # Test 1: Check if Japanese pieces use more notes from Japanese scales
        if 'japanese' in pieces_dict and len(pieces_dict['japanese']) > 0:
            japanese_piece = pieces_dict['japanese'][0]
            japanese_notes_in_scale = 0
            japanese_notes_total = 0
            
            hirajoshi = [0, 2, 3, 7, 8]
            
            for element in japanese_piece.flatten():
                if 'Note' in element.classes:
                    japanese_notes_total += 1
                    if element.pitch.pitchClass in hirajoshi:
                        japanese_notes_in_scale += 1
            
            if japanese_notes_total > 0:
                japanese_percentage = (japanese_notes_in_scale / japanese_notes_total) * 100
                report += f"\nJapanese pieces: {japanese_percentage:.1f}% of notes fit Hirajoshi scale"
            
        # Test 2: Compare Western vs Japanese scale usage
        if 'bach' in pieces_dict and len(pieces_dict['bach']) > 0:
            bach_piece = pieces_dict['bach'][0]
            bach_notes_in_japanese = 0
            bach_notes_total = 0
            
            for element in bach_piece.flatten():
                if 'Note' in element.classes:
                    bach_notes_total += 1
                    if element.pitch.pitchClass in hirajoshi:
                        bach_notes_in_japanese += 1
            
            if bach_notes_total > 0:
                bach_percentage = (bach_notes_in_japanese / bach_notes_total) * 100
                report += f"\nBach pieces: {bach_percentage:.1f}% of notes fit Hirajoshi scale"
                
                if 'japanese' in pieces_dict and japanese_notes_total > 0:
                    report += f"\nDifference: {abs(japanese_percentage - bach_percentage):.1f}% (higher is better)"
        
        # Test 3: Encoding discrimination power
        report += "\n\nEncoding Discrimination Test:"
        if len(pieces_dict) >= 2:
            # Compare average encoding vectors between cultures
            culture_vectors = {}
            
            for culture, pieces in pieces_dict.items():
                if len(pieces) > 0:
                    piece = pieces[0]
                    chords = piece.chordify()
                    vectors = []
                    
                    for chord in chords.flatten().getElementsByClass('Chord'):
                        if culture == 'japanese':
                            vec = self.pentatonic_vector(chord)
                        else:
                            vec = self.pc_vector(chord)
                        vectors.append(vec)
                    
                    if vectors:
                        culture_vectors[culture] = np.mean(vectors, axis=0)
            
            # Calculate pairwise distances
            cultures = list(culture_vectors.keys())
            for i in range(len(cultures)):
                for j in range(i+1, len(cultures)):
                    v1 = culture_vectors[cultures[i]]
                    v2 = culture_vectors[cultures[j]]
                    if v1.shape != v2.shape:
                        min_len = min(v1.shape[0], v2.shape[0])
                        v1 = v1[:min_len]
                        v2 = v2[:min_len]
                    dist = np.linalg.norm(v1 - v2)
                    report += f"\n{cultures[i]} vs {cultures[j]} distance: {dist:.3f}"
        
        return report
    
    def statistical_analysis(self, cross_summaries, composers):
      
        stats_text = "\n--- Phase 2.1: Statistical Comparison ---\n"

        df = pd.DataFrame(cross_summaries, columns=[
            "num_H0", "mean_H0", "max_H0",
            "num_H1", "mean_H1", "max_H1",
            "persistence_entropy"
        ])
        df["Composer"] = composers

        for col in ["num_H0", "mean_H0", "max_H0", "num_H1", "mean_H1", "max_H1", "persistence_entropy"]:
            groups = [df[df["Composer"] == comp][col].values for comp in df["Composer"].unique()]
            try:
                f_stat, p_val = f_oneway(*groups)
                stats_text += f"\nANOVA {col}: F = {f_stat:.3f}, p = {p_val:.5f}"
            except (ValueError, StatisticsError) as e:
                stats_text += f"\nANOVA {col}: Failed (constant or invalid input)"

        # KMeans clustering
        n_clusters = min(len(set(composers)), len(df), CLUSTER_MAX_CLUSTERS)
        kmeans = KMeans(n_clusters=n_clusters, random_state=CLUSTER_RANDOM_STATE)
        df["Cluster"] = kmeans.fit_predict(df.iloc[:, :7])

        cluster_summary = df.groupby(["Composer", "Cluster"]).size()
        stats_text += "\n\nKMeans Clustering result:\n"
        stats_text += str(cluster_summary)

        # SVM classification
        X = df.iloc[:, :7].values
        y = df["Composer"].values
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)

        clf = SVC(kernel="linear")
        clf.fit(X_train, y_train)
        y_pred = clf.predict(X_test)

        stats_text += "\n\nSVM Classification report:\n"
        stats_text += classification_report(y_test, y_pred)

        return stats_text
        
    def get_betti_curve(self, dgm, num_bins=100, max_death=None):
        if len(dgm) == 0:
            return np.zeros(num_bins)
        
        if max_death is None:
            max_death = np.max(dgm[:, 1]) * 1.1
        
        xs = np.linspace(0, max_death, num_bins)
        curve = []
        for x in xs:
            count = np.sum((dgm[:, 0] <= x) & (dgm[:, 1] > x))
            curve.append(count)
        
        return np.array(curve)
    



    def compute_distance_matrix(self, diagrams, method='wasserstein'):
        n = len(diagrams)
        D = np.zeros((n, n))
        
        for i in range(n):
            for j in range(i + 1, n):
                if method == 'wasserstein':
                    dist = wasserstein(diagrams[i], diagrams[j])
                elif method == 'bottleneck':
                    dist = bottleneck(diagrams[i], diagrams[j])
                else:
                    raise ValueError("Invalid method: choose 'wasserstein' or 'bottleneck'")
                
                D[i, j] = D[j, i] = dist
        
        return D
    
    def compute_or_load_distance_matrix(self, diagrams, labels, method='wasserstein', cache_dir='results'):
        """
        Computes Wasserstein or bottleneck distance matrix.
        If a cached version exists for the given labels, it loads it from disk.
        """
        import os, hashlib

        os.makedirs(cache_dir, exist_ok=True)
        hash_input = str(sorted(labels)).encode()
        matrix_hash = hashlib.md5(hash_input).hexdigest()
        fname = os.path.join(cache_dir, f"distance_matrix_{matrix_hash}.npy")

        if os.path.exists(fname):
            return np.load(fname)

        D = self.compute_distance_matrix(diagrams, method=method)
        np.save(fname, D)
        return D

    
    def delay_embedding_ioi(self, stream, delay=1, dimension=2):

        notes = stream.flatten().notes.stream()
        onset_times = [n.offset for n in notes if n.isNote or n.isChord]

        ioi = np.diff(onset_times)
        if len(ioi) < dimension:
            return np.empty((0, dimension), dtype=np.float32)

        embedded = np.array([
            ioi[i:i + dimension]
            for i in range(len(ioi) - dimension + 1)
        ])

        MAX_POINTS = 1500
        if embedded.shape[0] > MAX_POINTS:
            embedded = embedded[:MAX_POINTS]

        return embedded.astype(np.float32)

    
    def self_similarity_ioi(self, stream, window_size=10, max_subsequences=100):

        # Step 1: Extract IOIs
        notes = stream.flatten().notes.stream()
        onset_times = [n.offset for n in notes if n.isNote or n.isChord]

        ioi = np.diff(onset_times)

        if len(ioi) < window_size:
            return np.empty((0, 2))

        # Step 2: Create sliding window subsequences
        raw_subseq_count = len(ioi) - window_size + 1

        subsequences = [
            ioi[i:i+window_size]
            for i in range(raw_subseq_count)
            if len(ioi[i:i+window_size]) == window_size
        ]

        if len(subsequences) > max_subsequences:
            subsequences = subsequences[:max_subsequences]

        subseq_count = len(subsequences)

        if subseq_count < 2:
            print(" Too few subsequences to compute similarity")
            return np.empty((0, 2))

        # Step 3: Normalize
        subsequences = np.array(subsequences, dtype=np.float32)

        means = np.mean(subsequences, axis=1, keepdims=True)
        stds = np.std(subsequences, axis=1, keepdims=True)
        stds[stds == 0] = 1e-6

        subsequences = (subsequences - means) / stds

        # Step 4: Distance matrix
        from scipy.spatial.distance import pdist, squareform
        dist_matrix = squareform(pdist(subsequences, metric='euclidean')).astype(np.float32)

        # Step 5: Extract upper triangle as point cloud
        points = [
            [i, j, dist_matrix[i, j]]
            for i in range(dist_matrix.shape[0])
            for j in range(i + 1, dist_matrix.shape[1])
        ]

        return np.array(points)

    def diagram_from_delay_embedding(self, stream, delay=1, dimension=2):
        points = self.delay_embedding_ioi(stream, delay, dimension).astype(np.float32)
        if points.shape[0] < 2:
            return None
        return ripser(points)['dgms']

    def diagram_from_self_similarity(self, stream, window_size=10):
        points = self.self_similarity_ioi(stream, window_size).astype(np.float32)
        if points.shape[0] < 2:
            return None
        return ripser(points)['dgms']
    

    def process_speech_series(self, file_ids, streams, verbose=False):
        """
        Process speech envelope streams: delay embedding + summaries only.
        No MIDI generated. Diagrams and summaries returned for Phase 2.
        """
        summaries = []
        diagrams = []
        labels = []

        for fid, stream in zip(file_ids, streams):
            if verbose:
                print(f"🎤 Processing speech stream: {fid}")

            label = os.path.splitext(os.path.basename(fid))[0][:8]
            labels.append(label)

            # Delay Embedding Diagram
            dgm = self.diagram_from_delay_embedding(stream)
            if verbose:
                print(f"{label} → Delay H0={len(dgm[0])}, H1={len(dgm[1])}")

            # Topological Summary from Delay Embedding
            summary = self.compute_topology_summary(dgm)
            
            summary = np.nan_to_num(summary, nan=0.0, posinf=0.0, neginf=0.0)

            diagrams.append(dgm)
            summaries.append(summary)

        return summaries, diagrams, labels


    def load_speech_series(self, folder_path, max_files=10, sr=22050):
        """
        Load audio files from folder and convert to Hilbert amplitude envelopes.
        Returns: ids, list of pseudo-streams.
        """
         # Accept multiple formats
        audio_paths = []
        for ext in ('*.wav', '*.flac', '*.mp3'):
            audio_paths.extend(glob.glob(os.path.join(folder_path, ext)))
        audio_paths = sorted(audio_paths)[:max_files]

        ids, streams = [], []

        for path in audio_paths:
            try:
                y, _ = librosa.load(path, sr=sr)
                analytic_signal = hilbert(y)
                envelope = np.abs(analytic_signal)
                downsampled = decimate(envelope, 20)
                stream_obj = self.series_to_stream(downsampled)
                ids.append(os.path.basename(path))
                streams.append(stream_obj)
            except Exception as e:
                print(f"Could not process {path}: {e}")
                continue

        return ids, streams

    def series_to_stream(self, series, hop_length=512, threshold=0.02):
        """
        Convert a 1D time series into a music21 Stream of note events.
        """
        s = stream.Stream()
        chunk_size = 4  # adjust to reduce number of events
        for i in range(0, len(series), chunk_size):
            block = series[i:i + chunk_size]
            val = np.mean(block)
            dur = 0.25 * chunk_size
            if val > threshold:
                n = note.Note("C4")
                n.quarterLength = dur
                s.append(n)
            else:
                s.append(note.Rest(quarterLength=dur))
        return s