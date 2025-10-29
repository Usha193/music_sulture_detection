#!/usr/bin/env python3
"""
Demonstration of the improved Japanese scale encoding.
This shows the difference between the old Western pentatonic and new Japanese scale encodings.
"""

import numpy as np

def demonstrate_encoding_improvement():
    """Show how the new encoding better captures Japanese music characteristics."""
    
    print("=== Japanese Scale Encoding Improvement ===\n")
    
    # Old encoding: Western pentatonic (C D E G A)
    old_pentatonic = [0, 2, 4, 7, 9]
    
    # New encoding: Japanese Hirajoshi scale (C D Eb G Ab)
    hirajoshi = [0, 2, 3, 7, 8]
    
    # Other Japanese scales we added
    japanese_scales = {
        'hirajoshi': [0, 2, 3, 7, 8],   # C D Eb G Ab
        'insen': [0, 1, 5, 7, 10],      # C Db F G Bb
        'yo': [0, 2, 5, 7, 9],          # C D F G A (major character)
        'iwato': [0, 1, 5, 6, 10],      # C Db F Gb Bb (dark character)
        'kumoi': [0, 2, 3, 7, 9]        # C D Eb G A
    }
    
    print("1. OLD ENCODING (Western Pentatonic)")
    print(f"   Scale degrees: {old_pentatonic}")
    print(f"   Note names: C D E G A")
    print("   Character: Major, bright, Western folk music\n")
    
    print("2. NEW JAPANESE SCALE OPTIONS")
    for name, scale in japanese_scales.items():
        note_names = []
        for pc in scale:
            notes = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
            note_names.append(notes[pc])
        print(f"   {name.capitalize()}: {scale}")
        print(f"   Note names: {' '.join(note_names)}")
        if name == 'hirajoshi':
            print("   Character: Most common traditional Japanese scale")
        elif name == 'insen':
            print("   Character: Buddhist chanting, meditative")
        elif name == 'yo':
            print("   Character: Bright, similar to major pentatonic")
        elif name == 'iwato':
            print("   Character: Dark, mysterious, used in horror films")
        elif name == 'kumoi':
            print("   Character: Used in shamisen music")
        print()
    
    # Simulate how different music would be encoded
    print("3. ENCODING COMPARISON")
    
    # Simulate a Japanese melody using Hirajoshi notes
    japanese_melody_pcs = [0, 2, 3, 7, 8, 7, 3, 2, 0]  # Simple Hirajoshi melody
    
    # Simulate a Western melody using major scale notes
    western_melody_pcs = [0, 2, 4, 5, 7, 9, 11, 0]  # C major scale melody
    
    # Count how many notes fit each encoding
    japanese_fit_old = sum(1 for pc in japanese_melody_pcs if pc in old_pentatonic)
    japanese_fit_new = sum(1 for pc in japanese_melody_pcs if pc in hirajoshi)
    
    western_fit_old = sum(1 for pc in western_melody_pcs if pc in old_pentatonic)
    western_fit_new = sum(1 for pc in western_melody_pcs if pc in hirajoshi)
    
    print(f"Japanese melody notes fitting old encoding: {japanese_fit_old}/{len(japanese_melody_pcs)} ({japanese_fit_old/len(japanese_melody_pcs)*100:.1f}%)")
    print(f"Japanese melody notes fitting new encoding: {japanese_fit_new}/{len(japanese_melody_pcs)} ({japanese_fit_new/len(japanese_melody_pcs)*100:.1f}%)")
    print()
    print(f"Western melody notes fitting old encoding: {western_fit_old}/{len(western_melody_pcs)} ({western_fit_old/len(western_melody_pcs)*100:.1f}%)")
    print(f"Western melody notes fitting new encoding: {western_fit_new}/{len(western_melody_pcs)} ({western_fit_new/len(western_melody_pcs)*100:.1f}%)")
    
    print("\n4. KEY IMPROVEMENTS")
    print("- The new encoding captures the actual intervals used in Japanese music")
    print("- Japanese pieces will have higher activation in the new encoding")
    print("- Western pieces will have lower activation in the Japanese encoding")
    print("- This creates better separation for topological analysis")
    print("- Multiple scale options allow for genre-specific analysis")
    
    print("\n5. PRACTICAL IMPACT")
    print("- Better clustering of Japanese vs Western music in TDA space")
    print("- More meaningful persistence diagrams for cross-cultural comparison")
    print("- Validation function can now verify encoding effectiveness")
    print("- Foundation for more sophisticated cultural music analysis")

if __name__ == "__main__":
    demonstrate_encoding_improvement()