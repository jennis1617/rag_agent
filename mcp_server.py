
import os
import uvicorn
from fastmcp import FastMCP
from mcp.server.sse import SseServerTransport
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from dotenv import load_dotenv
from rag_module import RAGModule
from agent import FeedbackAgent
import asyncio
import threading # Import threading

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
DOCS_DIR = os.getenv("DOCS_DIR", "docs")

if not GROQ_API_KEY:
    raise ValueError("❌ GROQ_API_KEY is missing in your environment (.env file)")

mcp = FastMCP("rag-mcp-server")
rag = RAGModule(groq_api_key=GROQ_API_KEY)
agent = FeedbackAgent(groq_api_key=GROQ_API_KEY)

@mcp.tool()
def ingest_urls(urls: list):
    if not urls:
        return "⚠️ Please provide at least one URL."
    docs = rag.scrape_urls(urls)
    if not docs:
        return "❌ Failed to scrape any documents."
    rag.chunk_and_store(docs)
    return f"✅ Successfully scraped and indexed {len(docs)} URLs."

@mcp.tool()
def query_rag(question: str, top_k: int = 5) -> str:
    if not question:
        return "⚠️ Please provide a valid question."
    retrieved_chunks = rag.retrieve(question, top_k=top_k)
    if not retrieved_chunks:
        return "⚠️ No relevant context found for this query."
    answer, metadata = rag.generate_answer(
        question=question,
        context_chunks=retrieved_chunks,
        use_summarization=True,
        self_consistency_n=3,
        grounding_threshold=0.55,
        answer_style="concise"
    )
    evaluation = rag.evaluate_answer(question, answer, retrieved_chunks)
    return {
        "question": question,
        "answer": answer,
        "evaluation": evaluation,
        "metadata": metadata,
    }

# --- Health + SSE Routes ---
sse = SseServerTransport("/messages/")

async def handle_sse(request: Request):
    _server = mcp._mcp_server
    async with sse.connect_sse(
        request.scope,
        request.receive,
        request._send,
    ) as (reader, writer):
        await _server.run(reader, writer, _server.create_initialization_options())

async def health_check(request: Request):
    return JSONResponse({"status": "ok", "message": "MCP Server is alive!"})

app = Starlette(
    debug=True,
    routes=[
        Route("/health", endpoint=health_check),
        Route("/sse", endpoint=handle_sse),
        Route("/messages/", endpoint=sse.handle_post_message, methods=["POST"]),
    ],
)

# Function to run the Uvicorn server
def run_server():
    config = uvicorn.Config(app, host="0.0.0.0", port=8000, loop="asyncio")
    server = uvicorn.Server(config)
    # Use the existing event loop if available, otherwise create a new one
    try:
        asyncio.get_running_loop()
    except RuntimeError:  # No running loop
        asyncio.set_event_loop(asyncio.new_event_loop())

    asyncio.get_event_loop().run_until_complete(server.serve())


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("🚀 MCP RAG Server Starting (Colab-Compatible)")
    print("=" * 70)
    print("📡 SSE Endpoint: http://localhost:8000/sse")
    print("📬 Messages Endpoint: http://localhost:8000/messages/")
    print("💓 Health Endpoint: http://localhost:8000/health")
    print(f"🔑 GROQ API Key: {'set' if GROQ_API_KEY else 'missing'}")
    print("=" * 70 + "\n")

    # Run the server in a separate thread
    thread = threading.Thread(target=run_server)
    thread.daemon = True # Allow the main program to exit even if thread is running
    thread.start()

    # Keep the main thread alive
    try:
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Shutting down gracefully...")
        # In a real application, you'd need a proper way to signal the thread to stop
        # For this example, we rely on the main thread exiting to stop daemon threads.