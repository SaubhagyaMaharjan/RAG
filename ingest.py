<<<<<<< HEAD
=======
import sys
import os
import ollama
import numpy as np
>>>>>>> origin/main
import pickle
import re
from pathlib import Path

<<<<<<< HEAD
from sentence_transformers import SentenceTransformer

CHUNK_SIZE = 1000
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def build_vector_db(input_file, output_file=None, model=None):
    input_file = Path(input_file)
    output_file = Path(output_file or input_file.with_suffix(".pkl"))

    with open(input_file, "r", encoding="utf-8") as file:
        full_text = file.read()
    print(f"Loaded file size: {len(full_text)} characters")

    paragraphs = re.split(r"\n\s*\n", full_text)
    dataset = []
    current_chunk = ""
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if len(current_chunk) + len(para) + 1 <= CHUNK_SIZE:
            current_chunk += para + "\n"
        else:
            dataset.append(current_chunk.strip())
            current_chunk = para + "\n"
    if current_chunk:
        dataset.append(current_chunk.strip())

    average_size = sum(len(chunk) for chunk in dataset) // len(dataset)
    print(f"Split text into {len(dataset)} chunks (avg size: {average_size} chars)")

    model = model or SentenceTransformer(EMBEDDING_MODEL)
    vector_db = []
    for i, chunk in enumerate(dataset):
        try:
            embedding = model.encode(chunk)
            vector_db.append((chunk, embedding))
            print(f"Embedded {i + 1}/{len(dataset)} chunks")
        except Exception as error:
            print(f"Error embedding chunk {i + 1}: {error}")

    with open(output_file, "wb") as file:
        pickle.dump(vector_db, file)

    print(f"Saved vector database to {output_file}")
    return output_file, vector_db


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python ingest.py kanun.txt")
        sys.exit(1)
    build_vector_db(sys.argv[1])
=======
if len(sys.argv) < 2:
    print("Usage: python ingest.py kanun.txt")
    sys.exit(1)

input_file = sys.argv[1]

# Load dataset
with open(input_file, 'r', encoding='utf-8') as file:
    full_text = file.read()
print(f"Loaded file size: {len(full_text)} characters")

CHUNK_SIZE = 1000  # target chunk size

# Split into paragraphs (or you can use sentence splitting)
paragraphs = re.split(r'\n\s*\n', full_text)  # split on empty lines

# Group paragraphs into chunks near the target size
dataset = []
current_chunk = ""
for para in paragraphs:
    para = para.strip()
    if not para:
        continue
    if len(current_chunk) + len(para) + 1 <= CHUNK_SIZE:
        current_chunk += para + "\n"
    else:
        dataset.append(current_chunk.strip())
        current_chunk = para + "\n"

if current_chunk:
    dataset.append(current_chunk.strip())

print(f'Split text into {len(dataset)} chunks (avg size: {sum(len(c) for c in dataset)//len(dataset)} chars)')

# Embedding model
EMBEDDING_MODEL = 'hf.co/CompendiumLabs/bge-base-en-v1.5-gguf'

# Build vector DB
VECTOR_DB = []
for i, chunk in enumerate(dataset):
    response = ollama.embed(model=EMBEDDING_MODEL, input=chunk)
    embedding = np.array(response['embedding']) if 'embedding' in response else np.array(response['embeddings'][0])
    VECTOR_DB.append((chunk, embedding))
    print(f'Embedded {i+1}/{len(dataset)} chunks')

# Save vector DB
vector_db_file = Path(input_file).with_suffix('.pkl')
with open(vector_db_file, 'wb') as f:
    pickle.dump(VECTOR_DB, f)

print(f"Saved vector database to {vector_db_file}")
>>>>>>> origin/main
