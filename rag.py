# rag.py
import os
import glob
import re
import chromadb
from sentence_transformers import SentenceTransformer

# Free local embedding model - downloads once, runs offline after that
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
RUNBOOKS_DIR    = "./runbooks"
COLLECTION_NAME = "devops-runbooks"

# Initialise embedding model and ChromaDB
print("Loading embedding model...")
embedder = SentenceTransformer(EMBEDDING_MODEL)

chroma_client = chromadb.Client()
collection    = chroma_client.get_or_create_collection(name=COLLECTION_NAME)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list:
    """Split text into overlapping chunks so context isn't lost at boundaries."""
    words  = text.split()
    chunks = []
    start  = 0

    while start < len(words):
        end   = start + chunk_size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        start = end - overlap  # overlap keeps context between chunks

    return chunks


def load_runbooks():
    """Load all markdown files from runbooks/ and store in ChromaDB."""
    
    # Check if already loaded
    if collection.count() > 0:
        print(f"Runbooks already loaded ({collection.count()} chunks in DB)")
        return

    print("Loading runbooks into vector DB...")
    
    md_files = glob.glob(os.path.join(RUNBOOKS_DIR, "*.md"))
    
    if not md_files:
        print("No runbooks found — add .md files to the runbooks/ folder")
        return

    all_chunks = []
    all_ids    = []
    all_meta   = []

    for filepath in md_files:
        filename = os.path.basename(filepath)
        
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        chunks = chunk_text(content)

        for i, chunk in enumerate(chunks):
            all_chunks.append(chunk)
            all_ids.append(f"{filename}-chunk-{i}")
            all_meta.append({"source": filename, "chunk": i})

    # Generate embeddings for all chunks
    print(f"Generating embeddings for {len(all_chunks)} chunks...")
    embeddings = embedder.encode(all_chunks).tolist()

    # Store in ChromaDB
    collection.add(
        documents=all_chunks,
        embeddings=embeddings,
        ids=all_ids,
        metadatas=all_meta
    )

    print(f"Loaded {len(all_chunks)} chunks from {len(md_files)} runbooks")


def search_runbooks(query: str, top_k: int = 3) -> list:
    """Search runbooks for chunks most relevant to the query."""
    
    if collection.count() == 0:
        return []

    # Convert query to vector
    query_embedding = embedder.encode([query]).tolist()

    # Find most similar chunks
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=min(top_k, collection.count())
    )

    chunks   = results["documents"][0]
    metadata = results["metadatas"][0]

    def _sanitize_chunk(text: str) -> str:
        """Redact sensitive patterns while preserving troubleshooting guidance."""
        # Remove URLs
        text = re.sub(r"https?://[^\s)\]]+", "[REDACTED_URL]", text, flags=re.IGNORECASE)

        # Redact IPv4 addresses
        text = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[REDACTED_IP]", text)

        # Redact common secret/token assignments (env, yaml, json-like)
        text = re.sub(
            r"(?im)\b(api[_-]?key|access[_-]?key|secret|token|password|passwd|auth[_-]?token)\b\s*[:=]\s*['\"]?[^\s'\"\n]+['\"]?",
            lambda m: f"{m.group(1)}=[REDACTED]",
            text,
        )

        # Redact common bearer/JWT style token strings
        text = re.sub(r"(?i)\bbearer\s+[a-z0-9._~+/=-]+", "Bearer [REDACTED_TOKEN]", text)
        text = re.sub(r"\beyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9._-]{10,}\.[a-zA-Z0-9._-]{10,}\b", "[REDACTED_JWT]", text)

        # Compact extra blank lines created by redaction
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        return text

    sanitized_chunks = [_sanitize_chunk(chunk) for chunk in chunks]

    # Return chunks with their source file
    return [
        f"[From {meta['source']}]:\n{chunk}"
        for chunk, meta in zip(sanitized_chunks, metadata)
    ]


def reload_runbooks() -> None:
    """Force reindex all runbooks from disk into ChromaDB."""
    try:
        chroma_client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    global collection
    collection = chroma_client.get_or_create_collection(name=COLLECTION_NAME)
    load_runbooks()