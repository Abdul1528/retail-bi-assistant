FROM debian:bookworm-slim AS builder
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates cmake g++
RUN git clone --depth 1 --branch b13580 https://github.com/ggml-org/llama.cpp /src
RUN cmake -S /src -B /build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_CURL=OFF && cmake --build /build --target llama-completion -j 1

FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends default-mysql-client libgomp1
COPY --from=builder /build/bin/llama-completion /usr/local/bin/llama-completion
ENV RETAIL_LLAMA=/usr/local/bin/llama-completion RETAIL_MYSQL_FILE=/run/secrets/mysql.cnf
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 retail && mkdir .local-llm && chown retail /app .local-llm
COPY *.py knowledge.md ./
USER retail
EXPOSE 8011
CMD ["python","-m","uvicorn","api:app","--host","0.0.0.0","--port","8011","--workers","1"]
