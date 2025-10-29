import argparse
import numpy as np
from tda_module import TDAAnalyzer
from dash_app import launch_dash_app
import os
import joblib
from sklearn.manifold import TSNE
import hashlib
import json
import glob
import webbrowser
import threading
import re

# Configuration constants
#TSNE_PERPLEXITY = 5
TSNE_RANDOM_STATE = 42
TSNE_COMPONENTS = 2
BACH_FILTER = '.6'  # Filter for Bach chorales (selects 4-part chorales)

def safe_filename(s, maxlen=120):
    s = re.sub(r"[^\w\-_. ]+", "", str(s))
    s = s.strip().replace(" ", "_")
    return s[:maxlen]


def main():
    parser = argparse.ArgumentParser(description="Topological Music Analysis")
    parser.add_argument('--composers', nargs='+', default=['bach'])
    parser.add_argument('--encoding', choices=['pc', 'ic'], default='ic')
    parser.add_argument('--count', type=int, default=10)
    parser.add_argument('--graph', choices=['summary', 'diagram'], default='summary')
    parser.add_argument('--features', choices=['none', 'phase2'], default='none')
    parser.add_argument('--verbose', action='store_true', help='Print detailed progress information')
    args = parser.parse_args()
    summary_type = 'both'
    # Delete old cache files
    for f in glob.glob("tda_cache_*.pkl"):
        os.remove(f)
    if args.verbose:
        print("Deleted old cache files.")

    # Delete old MIDI files in temporary folder
    temp_dir = "temporary"
    if os.path.exists(temp_dir):
        if args.verbose:
            print("Cleaning old MIDI files from temporary/...")
        for f in os.listdir(temp_dir):
            if f.endswith(".mid"):
                os.remove(os.path.join(temp_dir, f))

    # Generate config-based cache path
    config_dict = {
        "composers": sorted(args.composers),
        "encoding": args.encoding,
        "count": args.count,
        "summary_type": summary_type,
        "features": args.features
    }
    config_str = json.dumps(config_dict, sort_keys=True)
    config_hash = hashlib.md5(config_str.encode()).hexdigest()
    cache_path = f"tda_cache_{config_hash}.pkl"

    analyzer = TDAAnalyzer(encode_func=None)

    if args.encoding == "pc":
        analyzer.encode = lambda chord: analyzer.pc_vector(chord)
    else:
        analyzer.encode = lambda chord: analyzer.ic_vector(chord)

    all_streams = []
    all_cross_summaries, all_full_summaries = [], []
    cross_summaries, full_summaries = [], []
    all_labels, all_diagrams, all_composer_tags, all_midi_paths = [], [], [], []

    for composer in args.composers:

        full_encode = analyzer.pc_vector if args.encoding == 'pc' else analyzer.ic_vector
        if composer.lower() == 'hindustani':
            cross_encode = analyzer.shruti_vector
        elif composer.lower() == 'japanese':
            cross_encode = analyzer.pentatonic_vector
        else:
            cross_encode = full_encode

        if composer.lower() in ['speech', 'speech1']:
            ids, streams = analyzer.load_speech_series(
                folder_path=os.path.join(".", composer),
                max_files=args.count
            )
            all_streams.extend(streams)

            summaries, diagrams, labels = analyzer.process_speech_series(
                ids, streams,
                verbose=args.verbose
            )
            if args.verbose:
                for i, s in enumerate(summaries):
                    print(f"{composer} summary {i}: {s[:5]}...")

            cross_summaries.extend(summaries)
            all_labels.extend(labels)
            all_composer_tags.extend([composer.capitalize()] * len(labels))
            all_diagrams.extend(diagrams)
            all_midi_paths.extend([None] * len(labels))
            continue

        # Else: music (chorales or folder)
        filter_str = BACH_FILTER if composer.lower() == 'bach' else None
        if composer.lower() in ['bach', 'mozart']:
            ids, streams = analyzer.load_chorales(composer=composer, filter_str=filter_str, max_files=args.count)
        else:
            ids, streams = analyzer.load_folder(composer, base_dir=".", max_files=args.count)

        all_streams.extend(streams)
        
        if args.verbose:
            print(f"[{composer}] cross_encode = {cross_encode.__name__}, full_encode = {full_encode.__name__}")
        
        if composer.lower() == 'mozart':
            # Process one stream at a time so we can rename before it gets overwritten
            summaries, diagrams, labels, midi_paths = [], [], [], []
            for i, (id_i, stream_i) in enumerate(zip(ids, streams), start=1):
                s_i, d_i, l_i, _ = analyzer.process_chorales(
                    [id_i], [stream_i],
                    composer,
                    summary_type=summary_type,
                    midi_output_dir="temporary",
                    full_encode_func=full_encode,
                    cross_encode_func=cross_encode
                )

                label = l_i[0]
                label_safe = safe_filename(label)
                unique_name = f"{composer.lower()}_{i}_{label_safe}.mid"
                dst = os.path.join("temporary", unique_name)

                # Rename the just-written file immediately (prevents overwrite)
                for src in (
                    os.path.join("temporary", f"{label}.mid"),
                    os.path.join("temporary", f"{label_safe}.mid"),
                ):
                    if os.path.exists(src):
                        if src != dst:
                            os.replace(src, dst)
                        break

                summaries.extend(s_i)
                diagrams.extend(d_i)
                labels.extend(l_i)
                midi_paths.append(dst if os.path.exists(dst) else None)
        else:
            # Original batch path for non-Mozart
            summaries, diagrams, labels, _ = analyzer.process_chorales(
                ids, streams,
                composer,
                summary_type=summary_type,
                midi_output_dir="temporary",
                full_encode_func=full_encode,
                cross_encode_func=cross_encode
            )

            # Unique names in ./temporary (no subfolders)
            midi_paths = []
            for i, label in enumerate(labels, start=1):
                label_safe = safe_filename(label)
                unique_name = f"{composer.lower()}_{i}_{label_safe}.mid"
                dst = os.path.join("temporary", unique_name)
                for src in (
                    os.path.join("temporary", f"{label}.mid"),
                    os.path.join("temporary", f"{label_safe}.mid"),
                ):
                    if os.path.exists(src):
                        if src != dst:
                            os.replace(src, dst)
                        break
                midi_paths.append(dst if os.path.exists(dst) else None)

        if summary_type == 'both':
            for cross_sum, full_sum in summaries:
                cross_summaries.append(cross_sum)
                full_summaries.append(full_sum)


        all_labels.extend(labels)
        all_diagrams.extend(diagrams)
        all_composer_tags.extend([composer.capitalize()] * len(labels))
        all_midi_paths.extend(midi_paths)

    
    all_cross_summaries.extend(cross_summaries)
    all_full_summaries.extend(full_summaries)
    stats_text = None
    D_wass = None
    if args.features == 'phase2':

        if summary_type in ['cross', 'both']:
            unique_composers = set(all_composer_tags)
            if len(unique_composers) > 1:
                stats_text = analyzer.statistical_analysis(all_cross_summaries, all_composer_tags)
            else:
                if args.verbose:
                    print(" Skipping statistical analysis: only one composer present.")
            if args.verbose:
                print("\n--- Phase 2.2: Topological Feature Engineering ---")
            H1_diagrams = [dgms[1] if len(dgms) > 1 else np.zeros((0, 2)) for dgms in all_diagrams]
            D_wass = analyzer.compute_or_load_distance_matrix(H1_diagrams, all_labels, method='wasserstein')
            if args.verbose:
                print("Wasserstein distance matrix:\n", D_wass)

            if args.verbose:
                print("\n--- Phase 2.3: Delay Embedding (IOI) ---")
            for i, stream in enumerate(all_streams):
                label = all_labels[i] if i < len(all_labels) else f"Sample {i}"
                dgms = analyzer.diagram_from_delay_embedding(stream)
                if dgms is None:
                    if args.verbose:
                        print(f"{label}: Too short for delay embedding.")
                    continue
                if args.verbose:
                    print(f"{label} (Delay IOI): H0 = {len(dgms[0])}, H1 = {len(dgms[1])}")

            '''if args.verbose:
                print("\n--- Phase 2.3.2: Self-Similarity (Recurrence) Matrix ---")
            for i, stream in enumerate(all_streams):
                label = all_labels[i] if i < len(all_labels) else f"Sample {i}"
                dgms = analyzer.diagram_from_self_similarity(stream)
                if dgms is None:
                    if args.verbose:
                        print(f"{label}: Too short for recurrence matrix.")
                    continue
                if args.verbose:
                    print(f"{label} (Recurrence IOI): H0 = {len(dgms[0])}, H1 = {len(dgms[1])}")'''

    if args.verbose:
        print("\n--- Precomputing t-SNE ---")
    X_2d_cross, X_2d_full = None, None

    if args.verbose:
        print("\n Summary Sanity Check:")
        print(f"  Cross summaries: {len(all_cross_summaries)}")
        print(f"  Full summaries : {len(all_full_summaries)}")
        print(f"  Labels         : {len(all_labels)}")
        print(f"  Composers      : {len(all_composer_tags)}")
        print(f"  MIDI paths     : {len(all_midi_paths)}")

    if summary_type in ['cross', 'both'] and all_cross_summaries:
        n_cross = len(all_cross_summaries)
        if n_cross < 3:
            raise ValueError(f"Too few samples ({n_cross}) for t-SNE to work. Need at least 3.")
        perplexity_cross = max(2, min(30, (n_cross - 1) // 3))

        try:
            all_cross_summaries_np = np.array(all_cross_summaries)  # Fix 3: check for shape mismatch
        except ValueError as e:
            raise ValueError("🚫 Inconsistent summary dimensions across composers. Check that all summary vectors are the same length.") from e
        if args.verbose:
            print(f"Using perplexity {perplexity_cross} for cross summaries (n={n_cross})")
        X_2d_cross = TSNE(n_components=TSNE_COMPONENTS, perplexity=perplexity_cross, random_state=TSNE_RANDOM_STATE).fit_transform(np.array(all_cross_summaries_np, dtype=np.float32))

    if summary_type in ['full', 'both'] and all_full_summaries:
        n_full = len(all_full_summaries)
        if n_full < 3:
            raise ValueError(f"Too few samples ({n_full}) for t-SNE to work. Need at least 3.")
        perplexity_full = max(2, min(30, (n_full - 1) // 3))
        if args.verbose:
            print(f"Using perplexity {perplexity_full} for full summaries (n={n_full})")
        X_2d_full = TSNE(n_components=TSNE_COMPONENTS, perplexity=perplexity_full, random_state=TSNE_RANDOM_STATE).fit_transform(np.array(all_full_summaries))

    if args.verbose:
        print("\n--- Saving results to cache ---")
    joblib.dump({
        "cross_summaries": all_cross_summaries,
        "full_summaries": all_full_summaries,
        "diagrams": all_diagrams,
        "labels": all_labels,
        "midi_paths": all_midi_paths,
        "composers": all_composer_tags,
        "stats_text": stats_text,
        "distance_matrix": D_wass,
        "tsne_cross": X_2d_cross,
        "tsne_full": X_2d_full
    }, cache_path)
    if args.verbose:
        print(f"Results saved to {cache_path}")

    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:8051")).start()
    if args.verbose:
        print("Results saved to cache.")
    
    launch_dash_app(
        cross_summaries=all_cross_summaries,
        full_summaries=all_full_summaries,
        diagrams=all_diagrams,
        labels=all_labels,
        midi_paths=all_midi_paths,
        composers=all_composer_tags,
        summary_type=summary_type,
        stats_text=stats_text,
        distance_matrix=D_wass,
        tsne_cross=X_2d_cross,
        tsne_full=X_2d_full,
        verbose=args.verbose
    )

if __name__ == '__main__':
    main()
