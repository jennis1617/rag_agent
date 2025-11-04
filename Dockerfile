# ==============================
# 1️⃣ Base Image (Python + system deps)
# ==============================
FROM python:3.10-slim

# Avoid interactive prompts during install
ENV DEBIAN_FRONTEND=noninteractive

# Set working directory
WORKDIR /app

# ==============================
# 2️⃣ System Dependencies
# ==============================
RUN apt-get update && apt-get install -y \
    build-essential \
    git \
    wget \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ==============================
# 3️⃣ Install Python dependencies
# ==============================
COPY requirements.txt .

# Upgrade pip + install deps cleanly
RUN pip install --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt

# ==============================
# 4️⃣ Copy App Files
# ==============================
COPY . .

# Expose Streamlit and FastAPI default ports
EXPOSE 8501 8000

# ==============================
# 5️⃣ Environment Variables
# ==============================
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# ==============================
# 6️⃣ Entrypoint (Streamlit + FastAPI)
# ==============================
# You can adjust depending on your project’s structure
CMD ["sh", "-c", "uvicorn mcp_server:app --host 0.0.0.0 --port 8000 & streamlit run app.py --server.port 8501 --server.address 0.0.0.0"]



