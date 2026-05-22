import streamlit as st
from pathlib import Path
import tempfile
import sys
import os
import requests as _requests

# Ensure `prime` package is importable whether running locally or on Streamlit Cloud.
# When installed via `pip install -e .` this is a no-op; otherwise it adds src/ to the path.
_src_dir = str(Path(__file__).parent.parent.parent)  # .../src/
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from prime.agent.controller import AgentController
from prime.agent.state import AgentConfig, AgentInputs, AgentState
from prime.core.logging import setup_logging

setup_logging()

st.set_page_config(
    page_title="PRIME",
    page_icon="🤖",
    layout="wide",
)

st.title("PRIME — Interactive Analysis")
st.markdown("Processing Reports for Intelligence, Metrics & Extraction")

# --- Sidebar options ---
with st.sidebar:
    st.header("Options")
    report_format = st.selectbox(
        "Report Format",
        ["Auto-detect", "indian", "us_sec", "ifrs"],
        help="Leave on Auto-detect for most reports.",
    )
    use_ocr = st.checkbox("Enable OCR (for scanned PDFs)", value=False)
    skip_llm = st.checkbox(
        "Skip LLM extraction (faster, offline)",
        value=True,
        help="Disables Ollama LLM calls during financial extraction. Use this if Ollama is not running or for faster results.",
    )
    st.markdown("---")
    st.subheader("Ollama Connection")
    ollama_url = st.text_input(
        "Ollama URL",
        value=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        help="Base URL of your Ollama server.",
    )
    embed_model = st.text_input("Embedding model (for Q&A)", value="nomic-embed-text")
    # Live Ollama health check — also verify the embed model is pulled
    _ollama_ok = False
    _ollama_models: set = set()
    try:
        _r = _requests.get(f"{ollama_url.rstrip('/')}/api/tags", timeout=2)
        if _r.ok:
            _ollama_models = {m.get("name", "") for m in _r.json().get("models", [])}
            _ollama_ok = len(_ollama_models) > 0
    except Exception:
        pass
    if _ollama_ok:
        embed_available = any(embed_model == n or n.startswith(embed_model.split(":")[0]) for n in _ollama_models)
        if embed_available:
            st.success(f"Ollama: connected ✓ (`{embed_model}` ready)")
        else:
            st.warning(f"Ollama running but `{embed_model}` not pulled — TF-IDF fallback for embeddings")
    else:
        st.warning("Ollama: not reachable — TF-IDF fallback will be used for Q&A")
    st.markdown("---")
    st.caption("Requires Ollama running locally (unless Skip LLM is checked).")

# --- File Upload ---
uploaded_file = st.file_uploader("Upload an Annual Report (PDF)", type="pdf")

if uploaded_file is not None:
    # Create a persistent temp directory tied to the session
    if "temp_dir" not in st.session_state:
        st.session_state["temp_dir"] = tempfile.mkdtemp()
    if "rag_index" not in st.session_state:
        st.session_state["rag_index"] = None
    if "extract_dir" not in st.session_state:
        st.session_state["extract_dir"] = None

    temp_dir = Path(st.session_state["temp_dir"])
    temp_path = temp_dir / uploaded_file.name
    with open(temp_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    st.success(f"Uploaded {uploaded_file.name}")

    # --- Analysis Trigger ---
    if st.button("Analyze Report", type="primary"):
        # Apply LLM toggle before any imports resolve the env var
        if skip_llm:
            os.environ["PRIME_DISABLE_LLM"] = "1"
        else:
            os.environ.pop("PRIME_DISABLE_LLM", None)
        # Propagate custom Ollama URL
        os.environ["OLLAMA_BASE_URL"] = ollama_url

        fmt = None if report_format == "Auto-detect" else report_format
        state = AgentState(
            inputs=AgentInputs(
                pdf_path=temp_path,
                company=None,
                extracts_out_dir=temp_dir / "extracts",
            ),
            config=AgentConfig(generate_excel=False, use_ocr=use_ocr, report_format=fmt),
        )

        controller = AgentController()
        controller.build_plan(state)

        progress_bar = st.progress(0)
        status_text = st.empty()
        total_steps = len(state.plan)

        for i, step in enumerate(state.plan):
            status_text.text(f"[{i+1}/{total_steps}] {step.note}...")
            controller._execute_step(step, state)
            progress_bar.progress((i + 1) / total_steps)

        status_text.text("Analysis Complete!")
        st.balloons()

        # Store state in session for later use
        st.session_state["financials_data"] = state.financials_data
        st.session_state["ratios_data"] = state.ratios_data
        st.session_state["report_md"] = state.report_md
        st.session_state["extract_dir"] = state.extract_dir
        st.session_state["source_pdf"] = temp_path
        st.session_state["rag_index"] = None  # reset index on new analysis

    # --- Display Results ---
    if st.session_state.get("financials_data"):
        st.header("Analysis Results")

        tab_report, tab_fin, tab_ratios, tab_annotate, tab_qa = st.tabs(
            ["📄 Report", "📊 Financials", "📈 Ratios", "🔍 Annotated PDF", "💬 Ask Questions"]
        )

        with tab_report:
            report_md = st.session_state.get("report_md")
            if report_md and Path(str(report_md)).exists():
                st.markdown(Path(str(report_md)).read_text(encoding="utf-8"), unsafe_allow_html=True)

        with tab_fin:
            st.json(st.session_state["financials_data"])

        with tab_ratios:
            st.json(st.session_state["ratios_data"])

        with tab_annotate:
            st.subheader("Provenance-Annotated PDF")
            st.caption(
                "Download a copy of the report PDF with colour-coded highlights showing "
                "exactly which table each extracted number came from."
            )
            extract_dir = st.session_state.get("extract_dir")
            source_pdf = st.session_state.get("source_pdf")
            if extract_dir and source_pdf and Path(str(extract_dir)).exists():
                if st.button("Generate Annotated PDF"):
                    try:
                        from prime.tools.annotation_tools import annotate_pdf
                        with st.spinner("Annotating…"):
                            out_path = annotate_pdf(Path(str(source_pdf)), Path(str(extract_dir)))
                        with open(out_path, "rb") as fh:
                            st.download_button(
                                "⬇ Download Annotated PDF",
                                fh.read(),
                                file_name=out_path.name,
                                mime="application/pdf",
                            )
                    except Exception as e:
                        st.error(f"Annotation failed: {e}")
            else:
                st.info("Run analysis first.")

        with tab_qa:
            st.subheader("Ask Questions About the Report")
            if _ollama_ok:
                st.caption(f"Powered by RAG — embeddings via Ollama (`{embed_model}`) + LLM answer generation.")
            else:
                st.caption("Powered by RAG — using built-in TF-IDF embeddings (Ollama not connected). Answers show retrieved passages.")

            extract_dir = st.session_state.get("extract_dir")
            if not extract_dir:
                st.info("Run analysis first.")
            else:
                if st.button("Build Q&A Index", help="Index the report text for semantic search"):
                    try:
                        from prime.tools.rag_tools import build_rag_index
                        with st.spinner(f"Building index{'  with Ollama embeddings' if _ollama_ok else ' (TF-IDF fallback)'}…"):
                            idx = build_rag_index(
                                Path(str(extract_dir)),
                                embed_model=embed_model,
                                force_rebuild=True,
                                base_url=ollama_url,
                            )
                        st.session_state["rag_index"] = idx
                        st.success(f"Index ready — {len(idx.chunks)} chunks.")
                    except Exception as e:
                        st.error(f"Index build failed: {e}")

                question = st.text_input("Your question:", placeholder="What was the revenue growth in FY 2023?")
                if st.button("Ask") and question:
                    idx = st.session_state.get("rag_index")
                    if idx is None:
                        st.warning("Build the Q&A index first (button above).")
                    else:
                        try:
                            from prime.tools.rag_tools import query_rag
                            extract_path = Path(str(extract_dir))
                            fin_path = extract_path / "financials.json"
                            with st.spinner("Thinking…"):
                                answer = query_rag(
                                    idx,
                                    question,
                                    financials_json=fin_path if fin_path.exists() else None,
                                    base_url=ollama_url,
                                )
                            st.markdown(answer)
                        except Exception as e:
                            st.error(f"Query failed: {e}")

else:
    st.info("Please upload a PDF file to begin analysis.")

