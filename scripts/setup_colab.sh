#!/usr/bin/env bash
# One-time setup on Google Colab (T4 GPU) or a Linux laptop:
# installs Ollama, starts the server, downloads the open-weight models and Python deps.
set -e
cd "$(dirname "$0")/.."

if ! command -v ollama >/dev/null 2>&1; then
  (apt-get update -qq && apt-get install -y -qq zstd pciutils lshw) >/dev/null 2>&1 || true
  curl -fsSL https://ollama.com/install.sh | sh
fi

if ! curl -s http://localhost:11434/api/version >/dev/null; then
  OLLAMA_MAX_LOADED_MODELS=3 OLLAMA_KEEP_ALIVE=30m nohup ollama serve > ollama.log 2>&1 &
  for i in $(seq 1 30); do curl -s http://localhost:11434/api/version >/dev/null && break; sleep 1; done
fi

ollama pull qwen2.5:3b      # router + off-topic (~1.9 GB)
ollama pull qwen2.5:7b      # explanations, exercises, hints (~4.7 GB)
ollama pull bge-m3          # multilingual embeddings (~1.2 GB)

pip install -q -r requirements.txt
echo "Setup done. Next: python scripts/build_index.py"
