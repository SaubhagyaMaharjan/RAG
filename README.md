# RAG for Anything

A local Streamlit Retrieval-Augmented Generation (RAG) application. Upload one supported document, build a temporary search index, and ask questions whose answers are generated from the uploaded document.

The application is document-neutral. It starts with the title **RAG for Anything**, detects a short topic after processing, and then displays a title such as **RAG for Cat**, **RAG for Constitution**, or **RAG for Resume**.

## What the application does

```text
Upload document
      |
      v
Extract readable text into <document-name>.txt
      |
      v
Split text into chunks and create embeddings
      |
      v
Save <document-name>.pkl temporarily
      |
      v
Retrieve relevant chunks for each question
      |
      v
Send retrieved context to Ollama llama3
      |
      v
Display the answer
```

The application uses two different models for two different jobs:

- **all-MiniLM-L6-v2**: creates document and query embeddings for retrieval. It runs through Sentence Transformers.
- **llama3**: generates the final answer from the retrieved document context through Ollama.

The language model does not read the PDF or Pickle file directly. `rag.py` retrieves relevant text chunks from the temporary Pickle index and sends those chunks to `llama3`.

## Supported upload formats

The sidebar accepts exactly one file at a time:

| Extension | Extracted content                         |
| --------- | ----------------------------------------- |
| `.pdf`    | Text extracted from PDF pages with PyPDF2 |
| `.docx`   | Paragraphs and table cells                |
| `.xlsx`   | Worksheet names and non-empty cell values |
| `.md`     | Markdown text                             |
| `.txt`    | UTF-8 text                                |

Scanned or image-only PDFs may produce no text because the project does not include OCR. Use a text-based PDF or add an OCR solution before indexing scanned documents.

## Temporary upload files

When a document is processed, the app creates a private session folder under `.rag_uploads`:

```text
.rag_uploads/
|-- session_<id>/
    |-- uploaded_document.txt
    `-- uploaded_document.pkl
```

The generated names use the uploaded file's base name. For example, `cat_facts.pdf` creates `cat_facts.txt` and `cat_facts.pkl`.

- For an uploaded `.txt`, the uploaded text itself becomes the single processed `.txt` artifact; it is not saved twice.
- For PDF, DOCX, XLSX, or Markdown files, the source is extracted into the matching `.txt`, then the temporary source file is deleted.
- The `.pkl` file contains the text chunks and their embedding vectors.
- Files are removed when the upload is cleared or replaced.
- Old session folders are cleaned when a new app process starts or a fresh session begins.
- Do not commit `.rag_uploads` or generated index files to source control.

## Requirements

- Windows, macOS, or Linux
- Python with a working virtual environment
- Ollama installed and running locally
- Ollama model `llama3`
- Python packages listed in [requirements.txt](./requirements.txt)

The project does not require the Ollama `nomic-embed-text` model. Embeddings are created locally by `all-MiniLM-L6-v2`.

## Installation on Windows PowerShell

Run these commands from the project directory.

### 1. Open the project

```powershell
Set-Location and Open the Project Location
```

### 2. Create a virtual environment

Run this only when `.venv` does not exist:

```powershell
py -m venv .venv
```

If `py` is not available, install Python and enable the Python launcher, or create the environment with the Python executable on your `PATH`.

### 3. Install Python dependencies

Always use the project interpreter so packages are installed into this application's environment:

```powershell
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
```

### 4. Install and start Ollama

Install Ollama from [ollama.com/download](https://ollama.com/download), then download the model used for answer generation:

```powershell
ollama pull llama3
ollama list
```

Start the Ollama service if it is not already running:

```powershell
ollama serve
```

If `ollama` is not recognized, use the installed executable directly:

```powershell
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" serve
```

Keep the Ollama service running while using the application.

## Run the application

From the project directory:

```powershell
& ".\.venv\Scripts\python.exe" -m streamlit run rag.py
```

Open [http://localhost:8501](http://localhost:8501) in a browser.

## Normal upload and question workflow

1. Open the **Document** section in the sidebar.
2. Upload one PDF, DOCX, XLSX, Markdown, or TXT file.
3. Click **Process document**.
4. Wait for the running status indicator:

   `Converting document and building the search index...`

5. Wait until it changes to **Process Completed!**.
6. Ask a question in the query box.
7. Click the arrow button or press Enter.

The query box remains visible while processing, but the Ask button is disabled until indexing finishes. If a query is submitted too early, retrieval is blocked and the application displays a helpful reminder. Processing state is stored in Streamlit session state so an unexpected rerun can resume the pending indexing operation without requiring a second click.

## Processing and state behavior

The app tracks these session states:

- `is_processing`: document indexing is active; the running status and disabled Ask button are shown.
- `process_completed`: the current upload has a valid indexed vector database.
- `pending_process`: indexing must continue after a rerun.
- `upload_signature`: identifies the exact uploaded file and content.
- `vector_db`: the current session's retrieved text chunks and embeddings.

Changing or clearing the upload resets the current vector database and topic. Retrieval cannot use an earlier upload.

## Project files

| File                  | Purpose                                                                                              |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| `rag.py`              | Streamlit user interface, upload lifecycle, topic detection, retrieval, and Ollama answer generation |
| `document_to_text.py` | Converts supported document formats into UTF-8 text                                                  |
| `ingest.py`           | Splits text into chunks and creates the Pickle vector index                                          |
| `pdf_to_text.py`      | Optional command-line PDF-to-text utility                                                            |
| `requirements.txt`    | Pinned Python dependencies                                                                           |
| `.rag_uploads/`       | Temporary per-session upload artifacts; not a source file                                            |

The first use of `all-MiniLM-L6-v2` may download model files through Sentence Transformers. Internet access may be required for that first model download.

## Troubleshooting

### `Could not connect to Ollama`

Make sure Ollama is installed, the service is running, and `llama3` is available:

```powershell
ollama list
ollama run llama3
```

### The application cannot extract useful text

The document may be scanned, image-only, encrypted, or malformed. Try a text-based PDF, DOCX, Markdown, or TXT file. OCR is not included in the current dependencies.

### The Ask button is disabled

This is expected while the document is being indexed. Wait until **Process Completed!** appears. If no document has been processed, upload one and click **Process document** first.

### The wrong document appears to be used

Clear the upload, upload the intended file, and process it. Each session uses only the current upload's signature and vector database; old temporary indexes are not reused.

## Development checks

Compile-check the main application with:

```powershell
& ".\.venv\Scripts\python.exe" -m py_compile rag.py
```

Run Streamlit with the project interpreter during development:

```powershell
& ".\.venv\Scripts\python.exe" -m streamlit run rag.py
```
#   R A G  
 