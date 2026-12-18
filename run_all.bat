@echo off
cd /d "%~dp0"
for %%s in (01_embeddings_basics 02_keyword_vs_semantic 03_faiss_search 05_chroma_demo 07_compare_stores 06_pinecone_demo) do (
  echo.
  echo ################################ %%s
  python %%s.py || exit /b 1
)
echo.
echo Also try:  python 04_faiss_benchmark.py   (about 1 minute)
pause
