# Serve Ornith with llama-server for a local coding agent (e.g. Claude Code).
#   make serve-ornith
#   make serve-ornith CTX=32768 PORT=8091
# The model is downloaded from Hugging Face into models/ on first use.
# Override LLAMA_SERVER / MODEL to use files that live elsewhere.

LLAMA_SERVER ?= $(or $(firstword $(wildcard .bin/linux/llama-b*/llama-server)),llama-server)
MODEL ?= models/ornith-1.5-35b-a3b/Ornith-1.5-35B-Q4_K_M.gguf
ALIAS ?= ornith
REPO  ?= ornith-ai/Ornith-1.5-35B-A3B-GGUF
QUANT ?= *Q4_K_M*
CTX   ?= 131072
PORT  ?= 8090

# llama.cpp CUDA build on Linux needs the pip-installed CUDA 13 libs, if present.
CUDA_LIBS := $(wildcard .bin/cuda13/nvidia/*/lib)
export LD_LIBRARY_PATH := $(subst $(eval) ,:,$(CUDA_LIBS)):$(LD_LIBRARY_PATH)

.PHONY: serve-ornith watch-gpu
serve-ornith: $(MODEL)
	$(LLAMA_SERVER) -m "$(MODEL)" --alias $(ALIAS) --jinja -ngl 99 -c $(CTX) --port $(PORT)

# The agent side lives outside this repo: ~/.local/bin/claude-local (run it from any project dir).

# Live VRAM + PCIe view while the agent works: sm = GPU busy %, rxpci/txpci = MB/s, fb = VRAM MB.
watch-gpu:
	nvidia-smi dmon -i 0 -s utm -d 1
