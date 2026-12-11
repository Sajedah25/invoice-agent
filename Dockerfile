FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-ara libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN sed -i 's|<title>Streamlit</title>|<title>Invoice Agent</title>|' $(python -c "import streamlit,os;print(os.path.dirname(streamlit.__file__))")/static/index.html
COPY . .

CMD streamlit run dashboard.py --server.port ${PORT:-8501} --server.address 0.0.0.0 --server.headless true
