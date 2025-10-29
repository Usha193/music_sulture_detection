#!/usr/bin/env python3
"""
Test Western scale encodings and demonstrate cross-cultural comparisons.
"""
import numpy as np

def demonstrate_western_scales():
    print("=== 🎼 Western Scale Encoding Demonstration ===\n")
    
    # Western scales we added
    western_scales = {
        'major': [0, 2, 4, 5, 7, 9, 11],
        'minor': [0, 2, 3, 5, 7, 8, 10],
        'dorian': [0, 2, 3, 5, 7, 9, 10],
        'blues': [0, 3, 5, 6, 7, 10]
    }
    
    # Compare with other cultural scales
    japanese_hirajoshi = [0, 2, 3, 7, 8]
    hindustani_bhairav = [0, 1, 4, 5, 7, 8, 11]
    
    print("1. SCALE COMPARISONS")
    print("-" * 40)
    
    # Bach typically uses major/minor
    bach_typical = [0, 2, 4, 5, 7, 9, 11]  # C major
    print(f"Bach (C Major):      {format_scale(bach_typical)}")
    
    # Jazz uses blues scale
    jazz_typical = [0, 3, 5, 6, 7, 10]  # Blues
    print(f"Jazz (Blues):        {format_scale(jazz_typical)}")
    
    # Compare with other cultures
    print(f"Japanese (Hirajoshi): {format_scale(japanese_hirajoshi)}")
    print(f"Hindustani (Bhairav): {format_scale(hindustani_bhairav)}")
    
    print("\n2. CROSS-CULTURAL OVERLAP ANALYSIS")
    print("-" * 40)
    
    # Calculate overlaps
    major_vs_hirajoshi = calculate_overlap(western_scales['major'], japanese_hirajoshi)
    major_vs_bhairav = calculate_overlap(western_scales['major'], hindustani_bhairav)
    blues_vs_hirajoshi = calculate_overlap(western_scales['blues'], japanese_hirajoshi)
    
    print(f"Major vs Hirajoshi overlap: {major_vs_hirajoshi:.1%}")
    print(f"Major vs Bhairav overlap:   {major_vs_bhairav:.1%}")
    print(f"Blues vs Hirajoshi overlap: {blues_vs_hirajoshi:.1%}")
    
    print("\n3. MODE CHARACTERISTICS")
    print("-" * 40)
    
    # Show how modes differ
    print("Church Modes (all from C):")
    modes = {
        'Ionian (Major)': [0, 2, 4, 5, 7, 9, 11],
        'Dorian':         [0, 2, 3, 5, 7, 9, 10],
        'Phrygian':       [0, 1, 3, 5, 7, 8, 10],
        'Lydian':         [0, 2, 4, 6, 7, 9, 11],
        'Mixolydian':     [0, 2, 4, 5, 7, 9, 10],
        'Aeolian (Minor)':[0, 2, 3, 5, 7, 8, 10],
        'Locrian':        [0, 1, 3, 5, 6, 8, 10]
    }
    
    for mode_name, scale in modes.items():
        print(f"  {mode_name:15} {format_scale(scale)}")
    
    print("\n4. ENCODING BENEFITS")
    print("-" * 40)
    print("✓ Bach pieces will cluster with major/minor scales")
    print("✓ Jazz pieces will show blues/bebop characteristics")
    print("✓ Modal pieces (medieval, folk) will use specific modes")
    print("✓ Cross-cultural fusion can be detected by mixed encodings")

def format_scale(scale):
    """Format scale degrees as note names."""
    note_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    return ' '.join([note_names[pc] for pc in scale])

def calculate_overlap(scale1, scale2):
    """Calculate percentage of shared notes between scales."""
    set1 = set(scale1)
    set2 = set(scale2)
    intersection = len(set1.intersection(set2))
    union = len(set1.union(set2))
    return intersection / union if union > 0 else 0

if __name__ == "__main__":
    demonstrate_western_scales()