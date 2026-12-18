import numpy as np


def pca_2d(vectors: np.ndarray) -> np.ndarray:
    """Project vectors to 2D with PCA (SVD) so we can look at the 'meaning space'."""
    x = vectors - vectors.mean(axis=0)
    _, _, vt = np.linalg.svd(x, full_matrices=False)
    return x @ vt[:2].T


def plot_topics(vectors: np.ndarray, topics: list[str], path: str, title: str = "Document embeddings (PCA to 2D)",
                highlight: dict[str, np.ndarray] | None = None) -> str:
    """Scatter plot coloured by topic. `highlight` = {label: vector} for e.g. query points (drawn as stars)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    allv = vectors if not highlight else np.vstack([vectors, *highlight.values()])
    x = allv - vectors.mean(axis=0)
    _, _, vt = np.linalg.svd(vectors - vectors.mean(axis=0), full_matrices=False)
    pts = x @ vt[:2].T
    docs, extra = pts[:len(vectors)], pts[len(vectors):]

    fig, ax = plt.subplots(figsize=(8, 6))
    for t in sorted(set(topics)):
        m = np.array([tt == t for tt in topics])
        ax.scatter(docs[m, 0], docs[m, 1], label=t, s=45, alpha=0.85)
    for (label, _), p in zip((highlight or {}).items(), extra):
        ax.scatter(p[0], p[1], marker="*", s=260, c="black")
        ax.annotate(label, p, textcoords="offset points", xytext=(8, 6), fontsize=9, weight="bold")
    ax.set_title(title)
    ax.legend(loc="best", fontsize=8, ncol=2)
    ax.set_xticks([])
    ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
