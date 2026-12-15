import pickle
import re
import sys
from pathlib import Path
from sentence_transformers import SentenceTransformer

CHUNK_SIZE = 1000
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def build_vector_db(input_file, output_file=None, model=None):
    input_file = Path(input_file)
    output_file = Path(output_file or input_file.with_suffix(".pkl"))

    with open(input_file, "r", encoding="utf-8") as file:
        full_text = file.read()
    if not full_text.strip():
        raise ValueError("The document contains no extractable text.")

    print(f"Loaded file size: {len(full_text)} characters")

    paragraphs = re.split(r"\n\s*\n", full_text)
    dataset = []
    current_chunk = ""
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        while para:
            if current_chunk and len(current_chunk) + len(para) + 1 > CHUNK_SIZE:
                dataset.append(current_chunk.strip())
                current_chunk = ""

            remaining_capacity = CHUNK_SIZE - len(current_chunk)
            if len(para) <= remaining_capacity:
                current_chunk = f"{current_chunk}\n{para}".strip()
                para = ""
            else:
                if len(current_chunk):
                    dataset.append(current_chunk.strip())
                    current_chunk = ""
                    continue

                split_at = para.rfind(" ", 0, CHUNK_SIZE)
                split_at = split_at if split_at > 0 else CHUNK_SIZE
                dataset.append(para[:split_at].strip())
                para = para[split_at:].strip()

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
    if len(sys.argv) < 2:
        print("Usage: python ingest.py kanun.txt")
        sys.exit(1)
    build_vector_db(sys.argv[1])
