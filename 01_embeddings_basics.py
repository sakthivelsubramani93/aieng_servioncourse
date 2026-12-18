"""
01 - What is an embedding?  Text in, a list of numbers out; similar meaning = similar numbers.

    python 01_embeddings_basics.py
"""
from pathlib import Path

import numpy as np

from vecsearch.data import load_corpus
from vecsearch.embedder import encode_cached, get_embedder
from vecsearch.viz import plot_topics

emb = get_embedder()
print(f"Model: {emb.name}   dimensions: {emb.dim}\n")

# 1. One sentence -> one vector ------------------------------------------------------------------------
v = emb.encode(["The cat sat on the mat."])[0]
print("1) A sentence becomes a vector")
print(f"   first 8 numbers : {np.round(v[:8], 3)}")
print(f"   length (norm)   : {np.linalg.norm(v):.3f}  <- 1.0 means 'normalised': dot product == cosine similarity\n")

# 2. Similarity = dot product of unit vectors ------------------------------------------------------------
pairs = [
    ("A man is eating a piece of bread.", "Someone is having a slice of toast."),
    ("A man is eating a piece of bread.", "The stock market fell sharply today."),
    ("How do I reset my password?", "I forgot my login credentials."),
    ("How do I reset my password?", "What is the best pizza topping?"),
]
print("2) Cosine similarity (1.0 = same meaning, near 0 = unrelated)")
for a, b in pairs:
    va, vb = emb.encode([a])[0], emb.encode([b])[0]
    print(f"   {float(va @ vb):+.3f}  {a!r}  vs  {b!r}")

# 3. The 'Apple' problem: same word, different meaning, decided by context -------------------------------
sents = {
    "fruit-1": "I ate a juicy red apple for lunch.",
    "fruit-2": "The orchard is full of ripe apples this autumn.",
    "tech-1": "Apple announced a new iPhone with a faster chip.",
    "tech-2": "Apple's shares rose after strong quarterly earnings.",
}
vecs = emb.encode(list(sents.values()))
sim = vecs @ vecs.T
print("\n3) 'Apple' the fruit vs 'Apple' the company  (same word, different context)")
print("            " + "".join(f"{k:>9}" for k in sents))
for k, row in zip(sents, sim):
    print(f"   {k:<9}" + "".join(f"{x:9.2f}" for x in row))
print("   -> a good model puts fruit-with-fruit and tech-with-tech closer than fruit-with-tech.")
print("      (the offline EMBEDDER=hash stand-in only sees shared words, so it cannot do this)\n")

# 4. The 'meaning map' ---------------------------------------------------------------------------------
docs = load_corpus()
dv = encode_cached(emb, [d["text"] for d in docs])
qs = {"apple stock price": None, "apple pie recipe": None}
qv = {q: emb.encode([q])[0] for q in qs}
out = Path("outputs"); out.mkdir(exist_ok=True)
path = plot_topics(dv, [d["topic"] for d in docs], str(out / "embedding_map.png"),
                   title=f"48 documents as points ({emb.name}, PCA to 2D)", highlight=qv)
print(f"4) Saved a 2D map of the corpus to {path}")
print("   Look for: documents of one topic forming a cluster, and the two 'apple' queries (stars) landing")
print("   near the tech cluster and the food cluster respectively.")
