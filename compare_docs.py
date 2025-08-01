import streamlit as st
import difflib
import pdfplumber
from docx import Document
from io import BytesIO
import google.generativeai as genai
import zipfile
import magic  # Install with: pip install python-magic-bin (Windows)

# ✅ Gemini API Key (Replace with your actual Gemini API key)
genai.configure(api_key="AIzaSyBmWRMUVoAmSw1X1p0TxGhPb60v7tuwieY")  # Obtain from Google AI Studio or Google Cloud Console

# --- 📄 File Readers ---
def read_txt(file):
    file.seek(0)
    return file.read().decode("utf-8").splitlines()

def read_docx(file):
    file.seek(0)
    content = file.read()
    if len(content) == 0:
        raise ValueError("The uploaded .docx file is empty.")
    try:
        return [p.text + '\n' for p in Document(BytesIO(content)).paragraphs if p.text.strip()]
    except zipfile.BadZipFile:
        raise ValueError("The uploaded .docx file is corrupted or not a valid .docx file.")

def read_pdf(file):
    file.seek(0)
    with pdfplumber.open(BytesIO(file.read())) as pdf:
        return [page.extract_text() + '\n' for page in pdf.pages if page.extract_text()]

def validate_docx(file):
    file.seek(0)
    mime = magic.Magic(mime=True)
    mime_type = mime.from_buffer(file.read(2048))
    file.seek(0)
    return mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# --- 🔍 Compare Text ---
def compare_documents(doc1_lines, doc2_lines):
    diff = difflib.unified_diff(doc1_lines, doc2_lines, lineterm='')
    return '\n'.join(list(diff))

# --- 🧠 Gemini API Summary ---
def summarize_diff(diff_text):
    st.write("Debug: Attempting to summarize diff...")  # Debug UI
    print(f"Diff text: {diff_text[:100]}...")  # Console debug
    if not diff_text.strip():
        raise ValueError("Diff text is empty; cannot generate summary.")
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")  # Use Gemini model
        prompt = f"Summarize the following differences between two documents:\n{diff_text}"
        response = model.generate_content(
            prompt,
            generation_config={"max_output_tokens": 500}
        )
        st.write("Debug: Gemini API call successful.")  # Debug UI
        print("API response received.")  # Console debug
        return response.text.strip()
    except genai.types.generation_types.BlockedPromptException:
        raise ValueError("The prompt was blocked by Gemini API due to content restrictions.")
    except genai.types.generation_types.StopCandidateException:
        raise ValueError("The Gemini API response was stopped due to safety or policy violations.")
    except Exception as e:
        if "API key not valid" in str(e):
            raise ValueError("Invalid Gemini API key. Please check your API key in Google AI Studio or Google Cloud Console.")
        elif "Quota exceeded" in str(e):
            raise ValueError("Gemini API quota exceeded. Check your quota in Google Cloud Console: https://console.cloud.google.com/apis/")
        raise ValueError(f"Unexpected error during summarization: {str(e)}")

# --- 🖥️ Streamlit App ---
st.title("📝 Document Comparator Tool")

# Initialize session state variables
if "diff" not in st.session_state:
    st.session_state.diff = None
if "summary" not in st.session_state:
    st.session_state.summary = None
if "error" not in st.session_state:
    st.session_state.error = None
if "show_summary" not in st.session_state:
    st.session_state.show_summary = False

# Debug: Display session state
st.write(f"Debug: Session state - diff={'set' if st.session_state.diff else 'None'}, "
         f"show_summary={st.session_state.show_summary}, summary={'set' if st.session_state.summary else 'None'}")

# File uploaders
doc1 = st.file_uploader("Upload Document 1", type=["txt", "docx", "pdf"])
doc2 = st.file_uploader("Upload Document 2", type=["txt", "docx", "pdf"])

# Compare button
if st.button("Compare") and doc1 and doc2:
    st.write("Debug: Compare button clicked.")  # Debug UI
    # Reset previous results
    st.session_state.diff = None
    st.session_state.summary = None
    st.session_state.error = None
    st.session_state.show_summary = False

    ext1, ext2 = doc1.name.split('.')[-1].lower(), doc2.name.split('.')[-1].lower()
    read_func = {"txt": read_txt, "docx": read_docx, "pdf": read_pdf}

    if ext1 not in read_func or ext2 not in read_func:
        st.session_state.error = "Unsupported file type."
    elif doc1.size == 0 or doc2.size == 0:
        st.session_state.error = "One or both uploaded files are empty."
    elif ext1 == "docx" and not validate_docx(doc1):
        st.session_state.error = "The first uploaded file is not a valid .docx file."
    elif ext2 == "docx" and not validate_docx(doc2):
        st.session_state.error = "The second uploaded file is not a valid .docx file."
    else:
        try:
            lines1 = read_func[ext1](doc1)
            lines2 = read_func[ext2](doc2)
            st.session_state.diff = compare_documents(lines1, lines2)
            st.write("Debug: Diff generated successfully.")  # Debug UI
        except ValueError as e:
            st.session_state.error = str(e)
        except Exception as e:
            st.session_state.error = f"An error occurred: {str(e)}"

# Display results
if st.session_state.error:
    st.error(st.session_state.error)

if st.session_state.diff is not None:
    st.subheader("🔍 Differences")
    st.code(st.session_state.diff if st.session_state.diff else "No differences found!", language="diff")

    if st.session_state.diff:
        # Checkbox for AI summary
        st.session_state.show_summary = st.checkbox("🧠 Generate AI Summary", value=st.session_state.show_summary)
        st.write(f"Debug: Checkbox state - show_summary={st.session_state.show_summary}")  # Debug UI

        if st.session_state.show_summary and not st.session_state.summary:
            st.write("Debug: Triggering summary generation...")  # Debug UI
            try:
                st.session_state.summary = summarize_diff(st.session_state.diff)
                st.write("Debug: Summary generated successfully.")  # Debug UI
            except ValueError as e:
                st.session_state.error = str(e)
                st.error(st.session_state.error)
            except Exception as e:
                st.session_state.error = f"An error occurred during summarization: {str(e)}"
                st.error(st.session_state.error)

        if st.session_state.summary:
            st.subheader("📝 Summary of Differences")
            st.success(st.session_state.summary)