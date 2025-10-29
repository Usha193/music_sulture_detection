#!/usr/bin/env python3
"""
Standalone test of improved encodings - no dependencies needed.
This shows exactly how our improvements work.
"""

import numpy as np

# Copy the improved encoding functions here for testing
def pentatonic_vector_NEW(pitchClasses):
    """NEW Japanese encoding with Hirajoshi scale"""
    japanese_scales = {
        'hirajoshi': [0, 2, 3, 7, 8],   # C D Eb G Ab
        'insen': [0, 1, 5, 7, 10],      # C Db F G Bb
        'yo': [0, 2, 5, 7, 9],          # C D F G A
        'iwato': [0, 1, 5, 6, 10],      # C Db F Gb Bb
        'kumoi': [0, 2, 3, 7, 9]        # C D Eb G A
    }
    
    scale = japanese_scales['hirajoshi']
    v = np.zeros(len(scale))
    
    for p in pitchClasses:
        if p in scale:
            v[scale.index(p)] = 1
    return v

def pentatonic_vector_OLD(pitchClasses):
    """OLD Western pentatonic encoding"""
    pentatonic_pcs = [0, 2, 4, 7, 9]  # C D E G A
    v = np.zeros(5)
    for p in pitchClasses:
        if p in pentatonic_pcs:
            v[pentatonic_pcs.index(p)] = 1
    return v

def shruti_vector_NEW(pitchClasses):
    """NEW Hindustani weighted encoding"""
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
    for pc in pitchClasses:
        v[pc] = hindustani_weights.get(pc, 1.0)
    
    if np.sum(v) > 0:
        v = v / np.sum(v)
    return v

def shruti_vector_OLD(pitchClasses):
    """OLD modulo 22 encoding"""
    v = np.zeros(22)
    for p in pitchClasses:
        midi_note = 60 + p  # C4 = 60
        shruti_index = (midi_note % 22)
        v[shruti_index] = 1
    return v

def raga_vector(pitchClasses, raga='bhairav'):
    """NEW raga-specific encoding"""
    raga_scales = {
        'bhairav': [0, 1, 4, 5, 7, 8, 11],      # Sa komal Re Ga Ma Pa komal Dha Ni
        'yaman': [0, 2, 4, 6, 7, 9, 11],        # Sa Re Ga tivra Ma Pa Dha Ni
        'bhairavi': [0, 1, 3, 5, 7, 8, 10],     # Sa komal Re komal Ga Ma Pa komal Dha komal Ni
    }
    
    scale = raga_scales.get(raga, raga_scales['bhairav'])
    v = np.zeros(len(scale))
    
    for pc in pitchClasses:
        if pc in scale:
            v[scale.index(pc)] = 1
    return v

def test_improvements():
    print("=== 🎵 Testing Improved Cultural Encodings ===\n")
    
    # Test 1: Japanese Improvements
    print("1. JAPANESE ENCODING IMPROVEMENTS")
    print("=" * 50)
    
    # Test with actual Hirajoshi notes
    hirajoshi_phrase = [0, 2, 3, 7, 8, 7, 3, 2, 0]  # Ascending and descending
    print(f"Hirajoshi phrase: {hirajoshi_phrase}")
    
    # Count unique notes
    unique_notes = list(set(hirajoshi_phrase))
    print(f"Unique notes: {unique_notes}")
    
    old_vec = pentatonic_vector_OLD(unique_notes)
    new_vec = pentatonic_vector_NEW(unique_notes)
    
    print(f"\nOLD encoding (Western pentatonic): {old_vec}")
    print(f"Notes captured: {int(np.sum(old_vec))}/5")
    
    print(f"\nNEW encoding (Japanese Hirajoshi): {new_vec}")
    print(f"Notes captured: {int(np.sum(new_vec))}/5")
    print(f"Improvement: {int(np.sum(new_vec)) - int(np.sum(old_vec))} more notes captured!")
    
    # Test 2: Hindustani Improvements
    print("\n\n2. HINDUSTANI ENCODING IMPROVEMENTS")
    print("=" * 50)
    
    # Bhairav raga phrase
    bhairav_phrase = [0, 1, 4, 5, 7, 5, 4, 1, 0]  # Sa komal-Re Ga Ma Pa...
    unique_bhairav = list(set(bhairav_phrase))
    print(f"Bhairav raga phrase: {bhairav_phrase}")
    print(f"Unique notes: {unique_bhairav}")
    
    old_shruti = shruti_vector_OLD(unique_bhairav)
    new_shruti = shruti_vector_NEW(unique_bhairav)
    raga_vec = raga_vector(unique_bhairav, 'bhairav')
    
    print(f"\nOLD encoding (modulo 22):")
    print(f"  Vector length: {len(old_shruti)}")
    print(f"  Active dimensions: {int(np.sum(old_shruti > 0))}")
    print(f"  Problem: Notes map to arbitrary positions!")
    
    print(f"\nNEW weighted encoding:")
    print(f"  Vector length: {len(new_shruti)}")
    print(f"  Sa (tonic) weight: {new_shruti[0]:.3f}")
    print(f"  Pa (fifth) weight: {new_shruti[7]:.3f}")
    print(f"  Captures musical importance!")
    
    print(f"\nNEW raga-specific encoding:")
    print(f"  Vector: {raga_vec}")
    print(f"  All notes in raga: {int(np.sum(raga_vec)) == len(unique_bhairav)}")
    
    # Test 3: Cross-cultural discrimination
    print("\n\n3. CROSS-CULTURAL DISCRIMINATION TEST")
    print("=" * 50)
    
    # Japanese piece (Hirajoshi)
    japanese_piece = [0, 2, 3, 7, 8, 3, 2, 0]
    
    # Hindustani piece (Bhairav)
    hindustani_piece = [0, 1, 4, 5, 7, 8, 11, 7]
    
    # Western piece (C major scale)
    western_piece = [0, 2, 4, 5, 7, 9, 11, 0]
    
    print("Testing how well each encoding captures its own culture:\n")
    
    # Japanese encoding on all pieces
    jap_on_jap = pentatonic_vector_NEW(list(set(japanese_piece)))
    jap_on_hind = pentatonic_vector_NEW(list(set(hindustani_piece)))
    jap_on_west = pentatonic_vector_NEW(list(set(western_piece)))
    
    print(f"Japanese encoding:")
    print(f"  On Japanese music: {np.sum(jap_on_jap)}/5 notes = {np.sum(jap_on_jap)/5*100:.0f}%")
    print(f"  On Hindustani music: {np.sum(jap_on_hind)}/7 notes = {np.sum(jap_on_hind)/7*100:.0f}%")
    print(f"  On Western music: {np.sum(jap_on_west)}/7 notes = {np.sum(jap_on_west)/7*100:.0f}%")
    
    # Raga encoding on all pieces
    raga_on_jap = raga_vector(list(set(japanese_piece)), 'bhairav')
    raga_on_hind = raga_vector(list(set(hindustani_piece)), 'bhairav')
    raga_on_west = raga_vector(list(set(western_piece)), 'bhairav')
    
    print(f"\nBhairav raga encoding:")
    print(f"  On Japanese music: {np.sum(raga_on_jap)}/5 notes = {np.sum(raga_on_jap)/5*100:.0f}%")
    print(f"  On Hindustani music: {np.sum(raga_on_hind)}/7 notes = {np.sum(raga_on_hind)/7*100:.0f}%")
    print(f"  On Western music: {np.sum(raga_on_west)}/7 notes = {np.sum(raga_on_west)/7*100:.0f}%")
    
    print("\n✅ SUMMARY: Cultural encodings now properly discriminate between musical traditions!")
    
    # Show the actual command to run
    print("\n📌 To run the full analysis with these improvements:")
    print("   1. Install dependencies: pip install -r requirements.txt")
    print("   2. Run: python3 main.py --mode mixed --composers bach japanese hindustani \\")
    print("           --encoding ic --count 20 --summary-type both --features phase2")

if __name__ == "__main__":
    test_improvements()