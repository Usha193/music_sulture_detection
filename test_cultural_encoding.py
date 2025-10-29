#!/usr/bin/env python3
"""
Test script to demonstrate improved cultural encodings for Japanese music.
This validates that the new encodings better capture cultural differences.
"""

from tda_module import TDAAnalyzer
from music21 import stream, note, chord
import numpy as np

def create_test_pieces():
    """Create simple test pieces to demonstrate encoding differences."""
    
    # Create a piece using Japanese Hirajoshi scale
    japanese_piece = stream.Stream()
    hirajoshi_notes = ['C4', 'D4', 'E-4', 'G4', 'A-4']  # C D Eb G Ab
    
    for _ in range(4):
        for note_name in hirajoshi_notes:
            n = note.Note(note_name, quarterLength=1)
            japanese_piece.append(n)
    
    # Create a piece using Western C major scale
    western_piece = stream.Stream()
    major_notes = ['C4', 'D4', 'E4', 'F4', 'G4', 'A4', 'B4']  # C major scale
    
    for _ in range(3):
        for note_name in major_notes:
            n = note.Note(note_name, quarterLength=1)
            western_piece.append(n)
    
    return japanese_piece, western_piece

def test_encoding_comparison():
    """Compare how different encodings handle Japanese vs Western music."""
    
    print("=== Cultural Encoding Test ===\n")
    
    # Create test pieces
    japanese_piece, western_piece = create_test_pieces()
    
    # Initialize analyzer
    analyzer = TDAAnalyzer(encode_func=None)
    
    # Test 1: Old Western pentatonic encoding (before fix)
    print("1. OLD ENCODING (Western Pentatonic: C D E G A)")
    old_pentatonic = [0, 2, 4, 7, 9]  # Western pentatonic
    
    # Analyze Japanese piece with old encoding
    japanese_chords = japanese_piece.chordify()
    japanese_old_vectors = []
    for c in japanese_chords.flatten().getElementsByClass('Chord'):
        v = np.zeros(5)
        for p in c.pitchClasses:
            if p in old_pentatonic:
                v[old_pentatonic.index(p)] = 1
        japanese_old_vectors.append(v)
    
    japanese_old_avg = np.mean(japanese_old_vectors, axis=0) if japanese_old_vectors else np.zeros(5)
    print(f"Japanese piece average: {japanese_old_avg}")
    print(f"Active scale degrees: {np.sum(japanese_old_avg > 0)}/5")
    
    # Analyze Western piece with old encoding
    western_chords = western_piece.chordify()
    western_old_vectors = []
    for c in western_chords.flatten().getElementsByClass('Chord'):
        v = np.zeros(5)
        for p in c.pitchClasses:
            if p in old_pentatonic:
                v[old_pentatonic.index(p)] = 1
        western_old_vectors.append(v)
    
    western_old_avg = np.mean(western_old_vectors, axis=0) if western_old_vectors else np.zeros(5)
    print(f"Western piece average: {western_old_avg}")
    print(f"Active scale degrees: {np.sum(western_old_avg > 0)}/5")
    
    old_distance = np.linalg.norm(japanese_old_avg - western_old_avg)
    print(f"Distance between pieces: {old_distance:.3f}\n")
    
    # Test 2: New Japanese Hirajoshi encoding
    print("2. NEW ENCODING (Japanese Hirajoshi: C D Eb G Ab)")
    
    # Analyze Japanese piece with new encoding
    japanese_new_vectors = []
    for c in japanese_chords.flatten().getElementsByClass('Chord'):
        v = analyzer.pentatonic_vector(c)  # This now uses Hirajoshi
        japanese_new_vectors.append(v)
    
    japanese_new_avg = np.mean(japanese_new_vectors, axis=0) if japanese_new_vectors else np.zeros(5)
    print(f"Japanese piece average: {japanese_new_avg}")
    print(f"Active scale degrees: {np.sum(japanese_new_avg > 0)}/5")
    
    # Analyze Western piece with new encoding
    western_new_vectors = []
    for c in western_chords.flatten().getElementsByClass('Chord'):
        v = analyzer.pentatonic_vector(c)
        western_new_vectors.append(v)
    
    western_new_avg = np.mean(western_new_vectors, axis=0) if western_new_vectors else np.zeros(5)
    print(f"Western piece average: {western_new_avg}")
    print(f"Active scale degrees: {np.sum(western_new_avg > 0)}/5")
    
    new_distance = np.linalg.norm(japanese_new_avg - western_new_avg)
    print(f"Distance between pieces: {new_distance:.3f}\n")
    
    # Summary
    print("=== RESULTS ===")
    print(f"Old encoding distance: {old_distance:.3f}")
    print(f"New encoding distance: {new_distance:.3f}")
    print(f"Improvement: {new_distance - old_distance:.3f} (larger distance = better discrimination)")
    
    # Test validation function
    print("\n=== Running Validation Function ===")
    pieces_dict = {
        'japanese': [japanese_piece],
        'bach': [western_piece]  # Using our Western piece as a proxy for Bach
    }
    
    validation_report = analyzer.validate_cultural_encoding(pieces_dict)
    print(validation_report)

if __name__ == "__main__":
    test_encoding_comparison()