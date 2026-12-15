<<<<<<< HEAD
import numpy as np
import ollama
import streamlit as st
import re
import shutil
import uuid
from hashlib import sha256
from pathlib import Path
from sentence_transformers import SentenceTransformer
from ingest import build_vector_db
from document_to_text import extract_document_text

st.set_page_config(page_title="RAG for Anything")

# Load vector DB
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_ROOT = BASE_DIR / ".rag_uploads"


@st.cache_resource
def initialize_upload_storage():
    """Create temporary storage and remove data left by an older app process."""
    UPLOAD_ROOT.mkdir(exist_ok=True)
    for item in UPLOAD_ROOT.iterdir():
        if item.is_dir() and item.name.startswith("session_"):
            shutil.rmtree(item)
        elif item.is_file():
            item.unlink()
    return UPLOAD_ROOT


initialize_upload_storage()


def session_upload_directory():
    """Return a private temporary directory for this Streamlit session."""
    if "upload_directory" not in st.session_state:
        directory = UPLOAD_ROOT / f"session_{uuid.uuid4().hex}"
        directory.mkdir()
        st.session_state.upload_directory = directory
    return Path(st.session_state.upload_directory)


def cleanup_session_upload():
    """Delete all generated files belonging to this session."""
    directory = st.session_state.get("upload_directory")
    if not directory:
        # A fresh browser session has no reference to the previous session's
        # directory, so remove orphaned upload folders before starting over.
        for item in UPLOAD_ROOT.iterdir():
            if item.is_dir() and item.name.startswith("session_"):
                shutil.rmtree(item)
        return

    directory = Path(directory)
    try:
        is_session_directory = (
            directory.parent.resolve() == UPLOAD_ROOT.resolve()
            and directory.name.startswith("session_")
        )
    except FileNotFoundError:
        is_session_directory = False

    if is_session_directory and directory.exists():
        shutil.rmtree(directory)
    st.session_state.pop("upload_directory", None)


def upload_base_name(filename):
    """Return a safe base name for generated temporary files."""
    base_name = Path(filename).stem.lower()
    base_name = re.sub(r"[^a-z0-9]+", "_", base_name).strip("_")
    return base_name or "document"


def detect_document_topic(filename, text):
    """Infer a display topic from the uploaded filename and extracted text."""
    searchable_text = re.sub(
        r"[^a-z0-9]+", " ", f"{filename} {text[:10000]}".lower()
    )
    topic_keywords = {
        "Cat": (" cat ", " cats ", " feline ", " kitten ", " kittens "),
        "Constitution": (
            "constitution", "fundamental rights", "directive principles",
            "federal democratic republic", "citizenship",
        ),
        "Criminal Law": ("criminal code", "penal code", "criminal law", "offence"),
        "Education": ("school", "university", "curriculum", "education policy"),
        "Finance": ("balance sheet", "financial statement", "revenue", "expense"),
        "Resume": ("resume", "curriculum vitae", "work experience", "professional summary"),
        "Research Paper": ("abstract", "methodology", "literature review", "references"),
    }
    scores = {
        topic: sum(searchable_text.count(keyword) for keyword in keywords)
        for topic, keywords in topic_keywords.items()
    }
    best_topic, best_score = max(scores.items(), key=lambda item: item[1])
    if best_score:
        return best_topic

    filename_topic = upload_base_name(filename).replace("_", " ").title()
    return " ".join(filename_topic.split()[:3]) or "Anything"


def begin_document_processing():
    """Mark indexing as pending before Streamlit starts the rerun."""
    st.session_state.is_processing = True
    st.session_state.process_completed = False
    st.session_state.pending_process = True


def note_query_submission():
    """Remember a submit event that arrived while indexing was active."""
    if st.session_state.is_processing or st.session_state.pending_process:
        st.session_state.query_blocked_during_processing = True

# Must match the model used by ingest.py when each upload is indexed.
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'

# Use a chat-compatible model installed in Ollama
LANGUAGE_MODEL = 'llama3'           

# Cosine similarity
def cosine_similarity(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

STOPWORDS = {
    "a", "an", "and", "are", "the", "is", "of", "to", "what", "which",
    "who", "how", "does", "do", "in", "on", "for", "from", "under",
}

def lexical_match_score(query, text):
    """Score query terms while tolerating spaces inserted by PDF extraction."""
    terms = [
        term for term in re.findall(r"[a-z]{4,}", query.lower())
        if term not in STOPWORDS
    ]
    if not terms:
        return 0.0

    text = text.lower()
    matches = 0
    for term in terms:
        # Match common word variants ("punishment" / "punishable") and
        # OCR variants such as "equality" / "e qualit y".
        search_term = term[:6] if len(term) > 6 else term
        pattern = r"\s*".join(re.escape(character) for character in search_term)
        if re.search(pattern, text):
            matches += 1
    return matches / len(terms)

@st.cache_resource
def load_embedding_model():
    return SentenceTransformer(EMBEDDING_MODEL)

# Retrieve top_k relevant chunks from vector DB
def retrieve(query, top_k=5):
    if not VECTOR_DB:
        st.error("Upload and process a document before asking a question.")
        st.stop()
    try:
        query_embedding = load_embedding_model().encode(query, convert_to_numpy=True)
    except Exception as e:
        st.error(f"Embedding failed: {e}")
        st.stop()

 # Compute similarity scores
    scored = []
    for chunk, embedding in VECTOR_DB:
        semantic_score = cosine_similarity(query_embedding, embedding)
        lexical_score = lexical_match_score(query, chunk)
        score = 0.5 * semantic_score + 0.5 * lexical_score
        scored.append((chunk, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]

# Streamlit app
st.session_state.setdefault("vector_db", [])
st.session_state.setdefault("document_topic", "Anything")
st.session_state.setdefault("upload_signature", None)
st.session_state.setdefault("processed_signature", None)
st.session_state.setdefault("is_processing", False)
st.session_state.setdefault("process_completed", False)
st.session_state.setdefault("pending_process", False)
st.session_state.setdefault("query_blocked_during_processing", False)

st.title(f"RAG for {st.session_state.document_topic}")
st.markdown("Ask questions based on the document data.")

with st.sidebar:
    st.header("Document")
    uploaded_document = st.file_uploader(
        "Upload one document",
        type=["pdf", "docx", "xlsx", "md", "txt"],
        accept_multiple_files=False,
        help="Upload one PDF, Word, Excel, Markdown, or text file.",
    )
    process_pdf = st.button(
        "Process document",
        type="primary",
        disabled=uploaded_document is None,
        width="stretch",
        on_click=begin_document_processing,
    )

uploaded_bytes = uploaded_document.getvalue() if uploaded_document is not None else None
upload_signature = None
if uploaded_document is not None:
    upload_signature = (
        uploaded_document.name,
        len(uploaded_bytes),
        sha256(uploaded_bytes).hexdigest(),
    )

if upload_signature != st.session_state.upload_signature:
    cleanup_session_upload()
    st.session_state.upload_signature = upload_signature
    st.session_state.processed_signature = None
    st.session_state.vector_db = []
    st.session_state.document_topic = "Anything"
    st.session_state.process_completed = False
    st.session_state.query_blocked_during_processing = False
    if not process_pdf:
        st.session_state.is_processing = False
        st.session_state.pending_process = False

if st.session_state.is_processing:
    st.status(
        "Converting document and building the search index...",
        state="running",
        expanded=False,
    )
elif st.session_state.process_completed:
    st.success("Process Completed!")

if st.session_state.pending_process and uploaded_document is not None:
    try:
        upload_directory = session_upload_directory()
        base_name = upload_base_name(uploaded_document.name)
        txt_path = upload_directory / f"{base_name}.txt"
        pkl_path = upload_directory / f"{base_name}.pkl"
        source_extension = Path(uploaded_document.name).suffix.lower()
        if source_extension == ".txt":
            # The uploaded text is already the extracted artifact. Do not
            # save it once as a raw source and again as the processed TXT.
            txt_path.write_bytes(uploaded_bytes)
        else:
            source_path = upload_directory / f"{base_name}.source{source_extension}"
            source_path.write_bytes(uploaded_bytes)
            extract_document_text(source_path, txt_path)
            source_path.unlink()
        _, vector_db = build_vector_db(txt_path, pkl_path)
        st.session_state.vector_db = vector_db
        extracted_text = txt_path.read_text(encoding="utf-8")
        st.session_state.document_topic = detect_document_topic(
            uploaded_document.name, extracted_text
        )
        st.session_state.processed_signature = upload_signature
        st.session_state.process_completed = True
        st.session_state.is_processing = False
        st.session_state.pending_process = False
        st.rerun()
    except Exception as error:
        st.session_state.is_processing = False
        st.session_state.process_completed = False
        st.session_state.pending_process = False
        st.error(f"Could not process the PDF: {error}")

elif st.session_state.pending_process and uploaded_document is None:
    st.session_state.is_processing = False
    st.session_state.process_completed = False
    st.session_state.pending_process = False
    st.warning("Please upload a file before processing it.")

VECTOR_DB = st.session_state.vector_db

question_form_slot = st.empty()
with question_form_slot.container():
    with st.form("question_form", clear_on_submit=False):
        question_col, submit_col = st.columns([0.88, 0.12], vertical_alignment="bottom")
        with question_col:
            query = st.text_input(
                "Ask me a question:",
                key="query_input",
                placeholder="Ask a question about the uploaded document...",
                label_visibility="collapsed",
            )
        with submit_col:
            submitted = st.form_submit_button(
                "",
                icon=":material/arrow_upward:",
                type="primary",
                help="Submit your question",
                disabled=st.session_state.is_processing,
                on_click=note_query_submission,
            )

is_processed = (
    upload_signature is not None
    and st.session_state.process_completed
    and st.session_state.processed_signature == upload_signature
    and bool(VECTOR_DB)
)

if st.session_state.query_blocked_during_processing:
    st.warning("Document processing is still running. Please wait for 'Process Completed!' before asking a question.")
    st.session_state.query_blocked_during_processing = False
elif submitted and st.session_state.is_processing:
    st.warning("Document processing is still running. Please wait for 'Process Completed!' before asking a question.")
elif submitted and not is_processed:
    st.warning(
        "Please upload a file and wait until 'Process Completed!' appears "
        "before asking a question."
    )

if submitted and query.strip() and is_processed:
    results = retrieve(query)

    # Do not ask the language model to answer when the indexed document has
    # no sufficiently relevant passage for the question.
    if results[0][1] < 0.5:
        st.warning(
                "I couldn't find a sufficiently relevant passage in the indexed "
                f"{st.session_state.document_topic} document to answer that question. "
                "This chatbot only answers from the document currently uploaded."
        )
    else:
        context = "\n".join(f" - {text}" for text, _ in results)
        instruction = (
            "You are a helpful assistant. ONLY answer questions using the CONTEXT below. "
            "Answer with any relevant information that the context supports. "
            "If the context states that conduct is punishable by law but does not give "
            "the exact sentence or fine, say that clearly and explain that the exact "
            "penalty is not specified in this document. Only say you do not know "
            "when the context contains no relevant information at all.\n\n"
            f"CONTEXT:\n{context}"
        )

        try:
            stream = ollama.chat(
                model=LANGUAGE_MODEL,
                messages=[
                    {'role': 'system', 'content': instruction},
                    {'role': 'user', 'content': query}
                ],
                stream=True
            )
            st.markdown("### Chatbot response:")
            response_placeholder = st.empty()
            full_response = ""

            # ollama.chat() returns a lazy stream, so connection failures can
            # happen here rather than when ollama.chat() is called.
            for chunk in stream:
                content = chunk['message']['content']
                full_response += content
                response_placeholder.markdown(full_response)
        except Exception as e:
            st.error(
                "Could not connect to Ollama. Start Ollama and make sure the "
                f"'{LANGUAGE_MODEL}' model is installed, then try again."
            )
            st.caption(f"Technical details: {e}")
=======
import sys
import os
import ollama
import numpy as np
import pickle
import re
from pathlib import Path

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
