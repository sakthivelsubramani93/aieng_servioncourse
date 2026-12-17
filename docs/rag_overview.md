# RAG Overview

## What is RAG
Retrieval-Augmented Generation (RAG) gives a language model access to your own documents at question time. Instead of retraining the model, the application first retrieves the passages most relevant to the question and then asks the model to answer using only those passages. This reduces hallucination and keeps answers up to date, because updating a document is far cheaper than updating a model.

## Tokens and inference
A token is a small piece of text, roughly three quarters of an English word. Models read and write tokens, and every model has a context window that limits how many tokens fit in one request. Inference is the act of running a trained model to produce an output. Longer prompts cost more and respond more slowly, which is why RAG sends only the most relevant chunks instead of whole documents.

## Embeddings
An embedding is a list of numbers, a vector, that represents the meaning of a piece of text. Texts with similar meaning get vectors that point in similar directions, so closeness between vectors measures semantic similarity. Cosine similarity is the most common measure. Embedding models such as nomic-embed-text run locally through Ollama and produce 768 dimensional vectors.

## Vector databases
A vector database stores embeddings together with metadata and finds the nearest vectors to a query very quickly using approximate nearest neighbour indexes such as HNSW. Qdrant is an open source vector database written in Rust. Each stored item is a point with an id, a vector and a payload, and queries can combine similarity search with metadata filters.

## The ingestion pipeline
Ingestion prepares documents for retrieval. The steps are load the file, clean the text, split it into chunks, embed every chunk, and upsert the vectors with their payload into the vector database. Chunks of a few hundred words with a small overlap work well because each chunk then holds a single idea while still keeping the context around the boundaries.

## The retrieval and answer pipeline
At question time the query is embedded with the same model that embedded the documents. The vector database returns the top matching chunks, and those chunks are placed into the prompt together with the question. The model answers from that context and cites its sources. If nothing relevant is found, a well designed system says that it does not know.
