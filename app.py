
import streamlit as st
import time
import requests
from rag_module import RAGModule
from agent import FeedbackAgent

st.set_page_config(page_title="HyperChat – Chat RAG UI for HTML Queries", layout="wide")

# -------------------------------
# Initialize session states
# -------------------------------
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "last_chunks" not in st.session_state:
    st.session_state.last_chunks = []
if "urls_input" not in st.session_state:
    st.session_state.urls_input = ""
if "raw_text_input" not in st.session_state:
    st.session_state.raw_text_input = ""
if "question_input" not in st.session_state:
    st.session_state.question_input = ""
if "mcp_endpoint" not in st.session_state:
    st.session_state.mcp_endpoint = ""

st.title("📘 HyperChat: Your AI-Powered RAG Chat for HTML Queries")

# ---- Sidebar: settings ----
with st.sidebar:
    st.header("⚙️ Settings")

    # API Keys
    groq_api_key = st.text_input("🔐 Groq API Key (Generation):", type="password")
    gemini_api_key = st.text_input("🔑 Gemini API Key (Evaluation Judge):", type="password")

    # Model selection
    model_choice = st.selectbox(
        "LLM Model (Groq)",
        options=["llama-3.1-8b-instant", "llama-3.1-70b-versatile"],
        index=0
    )

    st.markdown("---")
    st.subheader("Answer Style")
    answer_style = st.radio("Choose style:", ["concise", "paragraph"], index=0)

    st.markdown("---")
    st.subheader("Generation Options")
    use_summarization = st.checkbox("Use context summarization", value=True)
    self_consistency_n = st.slider("Self-consistency samples (N)", 1, 5, 3)
    grounding_threshold = st.slider("Grounding threshold", 30, 80, 55) / 100.0

    st.markdown("---")
    st.subheader("🧠 Conversation Memory")
    memory_turns = st.slider("Remember last N exchanges", 0, 1000, 2)

    st.markdown("---")
    st.subheader("🔌 MCP Server Connection")

    # Editable MCP Endpoint Input
    mcp_endpoint = st.text_input(
        "Enter your MCP endpoint (e.g. https://xxxx.ngrok-free.app/sse):",
        value=st.session_state.mcp_endpoint,
        key="mcp_endpoint_input"
    )

    if mcp_endpoint:
        st.session_state.mcp_endpoint = mcp_endpoint
        health_url = (
            mcp_endpoint.replace("/sse", "/health")
            if "/sse" in mcp_endpoint
            else mcp_endpoint.rstrip("/") + "/health"
        )
        try:
            response = requests.get(health_url, timeout=3)
            if response.status_code in [200, 204]:
                st.success(f"✅ Connected to MCP Server!\n**Endpoint:** {mcp_endpoint}")
                connection_status = "Connected"
            else:
                st.warning(f"⚠️ MCP returned status: {response.status_code}")
        except Exception as e:
            st.error(f"❌ MCP not reachable: {e}")
    else:
        st.info("Enter your MCP ngrok endpoint above to test connection.")

    if st.button("🔄 Refresh Connection"):
        st.rerun()

# ---- API key validation ----
if not groq_api_key:
    st.info("Please enter your Groq API Key in the sidebar to continue.")
    st.stop()

# ---- Initialize modules ----
rag = RAGModule(groq_api_key)
rag.gemini_api_key = gemini_api_key
rag.model_name = model_choice
agent = FeedbackAgent(groq_api_key, gemini_api_key)

# ---- Ingest Documents ----
with st.expander("📚 Ingest Documents (paste URLs or raw text)"):
    urls_input = st.text_area(
        "Paste up to 10 URLs (one per line):",
        height=140,
        value=st.session_state.urls_input,
        key="urls_widget_key"
    )
    raw_text_input = st.text_area(
        "Or paste raw documents (separate with ===):",
        height=140,
        value=st.session_state.raw_text_input,
        key="raw_text_widget_key"
    )

    if st.button("Ingest"):
        docs = []
        if urls_input.strip():
            urls = [u.strip() for u in urls_input.splitlines() if u.strip()][:10]
            docs.extend(rag.scrape_urls(urls))
        if raw_text_input.strip():
            parts = [p.strip() for p in raw_text_input.split("===") if p.strip()]
            docs.extend(parts)

        if docs:
            rag.chunk_and_store(docs)
            st.success(f"Ingested {len(docs)} documents or fragments.")
            st.session_state.urls_input = ""
            st.session_state.raw_text_input = ""
            st.rerun()
        else:
            st.warning("⚠️ Please provide URLs or text to ingest.")

# ---- Chat Input ----
st.header("💬 Ask a Question About Your Documents")
question = st.text_input(
    "Ask a question:",
    value=st.session_state.question_input,
    key="question_widget_key"
)

# ---- Generate Answer ----
if st.button("Generate Answer") and question.strip():
    with st.spinner("Retrieving context and generating response..."):
        try:
            # Conversation memory
            memory_context = ""
            if memory_turns > 0 and st.session_state.chat_history:
                past = st.session_state.chat_history[-memory_turns:]
                for turn in past:
                    memory_context += f"User: {turn['question']}\nAssistant: {turn['answer']}\n\n"

            contextual_question = (
                f"{memory_context}\nNow answer this question:\n{question}"
                if memory_context else question
            )

            chunks = rag.retrieve(question, top_k=10)
            st.session_state.last_chunks = chunks

            answer, meta = rag.generate_answer(
                contextual_question,
                chunks,
                use_summarization=use_summarization,
                self_consistency_n=self_consistency_n,
                grounding_threshold=grounding_threshold,
                answer_style=answer_style
            )

            metrics = rag.evaluate_answer(question, answer, chunks)

            st.session_state.chat_history.append({
                "question": question,
                "answer": answer,
                "metrics": metrics,
                "chunks": chunks,
                "meta": meta
            })

            st.session_state.question_input = ""
            st.rerun()
        except Exception as e:
            st.error(f"❌ Error generating answer: {e}")

# ---- Display Chat History + Feedback ----
st.markdown("---")
st.header("🗂️ Conversation History")

if not st.session_state.chat_history:
    st.info("No conversations yet.")
else:
    for i, entry in enumerate(reversed(st.session_state.chat_history)):
        st.markdown(f"**Q:** {entry['question']}")
        st.markdown(f"**A:** {entry['answer']}")

        # Feedback agent UI
        agent.collect_feedback_ui(entry["question"], entry["answer"], idx=i)

        with st.expander("📊 Evaluation Metrics"):
            for k, v in entry["metrics"].items():
                st.write(f"**{k}:** {v}")

        with st.expander("📄 Retrieved Chunks & Meta"):
            for j, c in enumerate(entry["chunks"][:5]):
                st.code(c[:600] + ("..." if len(c) > 600 else ""))
            st.json(entry.get("meta", {}))
