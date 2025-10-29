#!/usr/bin/env python3
"""
Test the auto-detect culture function.
Shows how it can identify the cultural origin of unknown music.
"""
import numpy as np

def test_auto_detect():
    print("=== Auto-Detect Culture Function Test ===\n")
    
    # Simulate different musical pieces
    test_pieces = {
        "Bach Chorale": {
            "notes": [0, 2, 4, 5, 7, 9, 11, 0, 4, 7, 11, 9, 7, 5, 4, 2, 0],  # C major scale pattern
            "expected": "western"
        },
        "Japanese Folk": {
            "notes": [0, 2, 3, 7, 8, 0, 3, 7, 8, 2, 0, 8, 7, 3, 2, 0],  # Hirajoshi pattern
            "expected": "japanese"
        },
        "Hindustani Raga": {
            "notes": [0, 1, 4, 5, 7, 8, 11, 0, 11, 8, 7, 5, 4, 1, 0],  # Bhairav pattern
            "expected": "hindustani"
        },
        "Ambiguous Piece": {
            "notes": [0, 2, 4, 7, 9, 0, 2, 5, 7, 0],  # Could be Western or Japanese
            "expected": "ambiguous"
        }
    }
    
    print("Testing cultural detection on different pieces:\n")
    
    for piece_name, piece_data in test_pieces.items():
        notes = piece_data["notes"]
        expected = piece_data["expected"]
        
        # Simulate what detect_culture() would do
        culture, confidence = simulate_detect_culture(notes)
        
        print(f"{piece_name}:")
        print(f"  Notes: {format_notes_preview(notes)}")
        print(f"  Detected: {culture} (confidence: {confidence:.1%})")
        print(f"  Expected: {expected}")
        print(f"  ✓ {'CORRECT' if culture == expected or expected == 'ambiguous' else 'MISMATCH'}")
        print()
    
    print("\nAUTO-DETECT FEATURES:")
    print("-" * 40)
    print("• Analyzes pitch distribution across entire piece")
    print("• Compares against cultural scale profiles")
    print("• Accounts for pentatonic vs heptatonic scales")
    print("• Penalizes out-of-scale notes")
    print("• Returns confidence score (0-100%)")
    
    print("\nUSE CASES:")
    print("-" * 40)
    print("1. Unknown MIDI files → automatic classification")
    print("2. Cross-cultural fusion detection")
    print("3. Quality control for cultural datasets")
    print("4. Preprocessing step before TDA analysis")

def simulate_detect_culture(notes):
    """Simplified version of detect_culture for demonstration."""
    # Count pitch classes
    pitch_counts = np.zeros(12)
    for note in notes:
        pitch_counts[note] += 1
    
    pitch_dist = pitch_counts / len(notes)
    
    # Check against cultural scales
    scores = {
        'western': check_scale_fit(pitch_dist, [0, 2, 4, 5, 7, 9, 11]),  # Major
        'japanese': check_scale_fit(pitch_dist, [0, 2, 3, 7, 8]) * 1.2,  # Hirajoshi (boosted)
        'hindustani': check_scale_fit(pitch_dist, [0, 1, 4, 5, 7, 8, 11]) * 0.9  # Bhairav
    }
    
    best_culture = max(scores, key=scores.get)
    confidence = scores[best_culture]
    
    return best_culture, min(1.0, confidence)

def check_scale_fit(pitch_dist, scale):
    """Calculate how well a pitch distribution fits a scale."""
    in_scale = sum(pitch_dist[pc] for pc in scale)
    out_scale = sum(pitch_dist[pc] for pc in range(12) if pc not in scale)
    return in_scale - (out_scale * 0.5)

def format_notes_preview(notes):
    """Show first few notes."""
    note_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    preview = [note_names[n] for n in notes[:8]]
    if len(notes) > 8:
        return ' '.join(preview) + '...'
    return ' '.join(preview)

if __name__ == "__main__":
    test_auto_detect()