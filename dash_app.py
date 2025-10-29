import dash
from dash import html, dcc, Input, Output
from dash.dependencies import ALL
import dash_bootstrap_components as dbc
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.figure_factory import create_annotated_heatmap
from sklearn.cluster import KMeans

NON_MUSIC_LABELS = {'speech', 'speech1'}

def safe_pad_or_truncate(arr, target_len, filler=None):
    arr = arr or []
    if len(arr) < target_len:
        return arr + [filler] * (target_len - len(arr))
    return arr[:target_len]

def launch_dash_app(cross_summaries, full_summaries, diagrams, labels, midi_paths, composers,
                    summary_type='cross', stats_text=None, distance_matrix=None,
                    tsne_cross=None, tsne_full=None, port=8051, verbose=False):
    from tda_module import TDAAnalyzer  # Local import to avoid circular issues
    analyzer = TDAAnalyzer(lambda x: x)

    app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

    components = [
        html.H2("TDA Musical Explorer"),
        html.H4(f"Total Data Points: {len(labels)}"),
        html.Pre(stats_text, style={
            "whiteSpace": "pre-wrap",
            "fontSize": "14px",
            "padding": "10px",
            "backgroundColor": "#8bbff4",
            "border": "1px solid #ddd"
        })
    ]

    # === 1. t-SNE for Cross Summary ===
    if summary_type in ['cross', 'both'] and cross_summaries and tsne_cross is not None:
        df_cross = pd.DataFrame(cross_summaries, columns=[
            "num_H0", "mean_H0", "max_H0",
            "num_H1", "mean_H1", "max_H1",
            "persistence_entropy"
        ])
        df_cross["Label"] = labels
        df_cross["Composer"] = composers
        df_cross["MIDI_Path"] = [mp if mp else "Speech Input" for mp in safe_pad_or_truncate(midi_paths, len(df_cross))]
        df_cross["x"] = tsne_cross[:, 0]
        df_cross["y"] = tsne_cross[:, 1]
        df_cross = df_cross.sort_values(by="Composer")
        df_cross["Duplicate"] = df_cross.duplicated(subset=["x", "y"], keep=False)

        if verbose:
            print("\n=== df_cross DEBUG ===")
            print(df_cross[["Label", "x", "y"]])
            print(" Unique x-y coordinate count:", df_cross[["x", "y"]].drop_duplicates().shape[0])
            print(" Number of duplicate rows (x, y):", df_cross.duplicated(subset=["x", "y"]).sum())

        fig_cross = px.scatter(
            df_cross, x="x", y="y", color="Composer", symbol="Duplicate",
            title="Cross-Cultural Summary (compute_topology_summary)",
            custom_data=["Label", "MIDI_Path"],
            hover_data=["Label", "Duplicate"]
        )
        fig_cross.update_traces(marker=dict(size=10))
        fig_cross.update_layout(dragmode='lasso', hovermode='closest')
        components.append(dcc.Graph(id="scatter-cross", figure=fig_cross, style={"height": "600px"}))

    # === 2. t-SNE for Full Summary ===
    if full_summaries and tsne_full is not None:
        if verbose:
            print("\n full_summaries:", len(full_summaries))
            print(" labels:", len(labels))
            print(" composers:", len(composers))
            print(" midi_paths:", len(midi_paths))

        df_full = pd.DataFrame(full_summaries, columns=[
            "H0_Count", "H0_Mean", "H0_Max",
            "H1_Count", "H1_Mean", "H1_Max",
            "H2_Count", "H2_Mean", "H2_Max"
        ])

        is_music = [comp.lower() not in NON_MUSIC_LABELS for comp in composers]

        labels_music = [l for l, m in zip(labels, is_music) if m]
        composers_music = [c for c, m in zip(composers, is_music) if m]
        midi_paths_music = [p for p, m in zip(midi_paths, is_music) if m]

        if len(full_summaries) != len(labels_music):
            print(f"Mismatch in full_summaries ({len(full_summaries)}) and music labels ({len(labels_music)})")

        df_full["Label"] = labels_music[:len(full_summaries)]
        df_full["Composer"] = composers_music[:len(full_summaries)]
        df_full["MIDI_Path"] = [mp if mp else "N/A" for mp in midi_paths_music[:len(full_summaries)]]
        df_full["x"] = tsne_full[:, 0]
        df_full["y"] = tsne_full[:, 1]
        df_full["Duplicate"] = df_full.duplicated(subset=["x", "y"], keep=False)

        if verbose:
            print("\n=== df_full DEBUG ===")
            print(df_full[["Label", "x", "y"]])
            print(" Unique x-y coordinate count:", df_full[["x", "y"]].drop_duplicates().shape[0])
            print(" Number of duplicate rows (x, y):", df_full.duplicated(subset=["x", "y"]).sum())

        fig_full = px.scatter(
            df_full, x="x", y="y", color="Composer", symbol="Duplicate",
            title="Full Summary (summarize_diagram)",
            custom_data=["Label", "MIDI_Path"],
            hover_data=["Label", "Duplicate"]
        )
        fig_full.update_traces(marker=dict(size=10))
        fig_full.update_layout(dragmode='lasso', hovermode='closest')
        components.append(dcc.Graph(id="scatter-full", figure=fig_full, style={"height": "600px"}))

    # === 3. Wasserstein Distance Matrix ===
    if distance_matrix is not None and diagrams:
        D = np.round(distance_matrix, 2)
        dist_fig = create_annotated_heatmap(
            z=D, x=labels, y=labels,
            colorscale='Viridis', showscale=True
        )
        dist_fig.update_layout(title="Wasserstein Distance Matrix", width=800, height=800)
        components.append(html.H4("Wasserstein Distance Matrix"))
        components.append(dcc.Graph(figure=dist_fig))
    else:
        components.append(html.H4("Wasserstein Distance Matrix"))
        components.append(html.P("Skipping: No Wasserstein distance matrix available. Run with `--features phase2` to compute it."))

    # === 4. Cluster Distribution Sunburst ===
    if cross_summaries and tsne_cross is not None:
        n_clusters = min(len(set(composers)), len(df_cross))
        df_cross["Cluster"] = KMeans(n_clusters=n_clusters, random_state=42).fit_predict(df_cross[["x", "y"]])
        cluster_counts = df_cross.groupby(['Composer', 'Cluster']).size().reset_index(name='Count')
        sunburst = px.sunburst(
            cluster_counts, path=['Composer', 'Cluster'], values='Count',
            title="Cluster Distribution by Composer"
        )
        components.append(dcc.Graph(figure=sunburst))

    components.append(html.Div(id="diagram-output"))
    app.layout = dbc.Container(components)

    @app.callback(
        Output("diagram-output", "children"),
        [Input("scatter-cross", "selectedData"),
         Input("scatter-full", "selectedData")]
    )
    def display_selected_diagrams(selected_cross, selected_full):
        selectedData = selected_cross or selected_full
        if selectedData and "points" in selectedData:
            outputs = []
            for pt in selectedData["points"]:
                label = pt["customdata"][0]
                try:
                    idx = labels.index(label)
                except ValueError:
                    print(f" Warning: label {label} not found in labels list.")
                    continue
                dgms = diagrams[idx]

                # Persistence Diagram
                fig_grid = go.Figure()
                for i, dgm in enumerate(dgms):
                    if len(dgm) == 0:
                        continue
                    fig_grid.add_trace(go.Scatter(
                        x=dgm[:, 0], y=dgm[:, 1],
                        mode='markers', name=f'H{i}',
                        marker=dict(size=6)
                    ))
                fig_grid.update_layout(
                    title=f"Persistence Diagram: {label}",
                    xaxis_title="Birth", yaxis_title="Death",
                    width=600, height=500
                )
                outputs.append(dcc.Graph(figure=fig_grid))

                # Betti Curve H1
                betti_fig = go.Figure()
                if len(dgms) > 1 and len(dgms[1]) > 0:
                    betti_curve = analyzer.get_betti_curve(dgms[1])
                    betti_fig.add_trace(go.Scatter(y=betti_curve, mode='lines', name='H1 Betti'))
                    betti_fig.update_layout(title="Betti Curve (H1)", xaxis_title="Time", yaxis_title="Count")
                else:
                    betti_fig.update_layout(
                        title="Betti Curve (H1) — Not Available",
                        xaxis_title="Time", yaxis_title="Count"
                    )
                outputs.append(dcc.Graph(figure=betti_fig))

            return outputs

        return html.P("Select one or more points above to compare their persistence diagrams and Betti curves.")

    app.run(debug=False, port=port)
