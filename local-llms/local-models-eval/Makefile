# Serve a model with llama-server for a local coding agent (e.g. Claude Code).
#   make serve-glimmer  # Pi: /login llama.cpp, then /model glimmer
#   make list-models
#   make serve-model NAME=gemma-4-26b-a4b CTX=32768 PORT=8091
#   make serve-ornith  # legacy shortcut; override LLAMA_SERVER / MODEL for local files

LLAMA_SERVER ?= $(or $(firstword $(wildcard .bin/linux/llama-b*/llama-server)),llama-server)
MODEL ?= models/ornith-1.5-35b-a3b/Ornith-1.5-35B-Q4_K_M.gguf
PORT  ?= 8090

# llama.cpp CUDA build on Linux needs the pip-installed CUDA 13 libs, if present.
CUDA_LIBS := $(wildcard .bin/cuda13/nvidia/*/lib)
export LD_LIBRARY_PATH := $(subst $(eval) ,:,$(CUDA_LIBS)):$(LD_LIBRARY_PATH)

.DEFAULT_GOAL := serve-ornith
.PHONY: list-models serve-model serve-ornith context-grid-linux context-grid-windows context-grid-all watch-gpu
list-models:
	uv run e2e-linux.py --list-models

serve-model:
	@test -n "$(NAME)" || { echo 'Set NAME to a model from make list-models' >&2; exit 1; }
	uv run e2e-linux.py --serve "$(NAME)" --port "$(PORT)" $(if $(CTX),--ctx "$(CTX)") $(if $(ALIAS),--alias "$(ALIAS)")

.PHONY: serve-glimmer
serve-glimmer: PORT = 9931
serve-glimmer: LLAMA_SERVER := $(or $(wildcard .bin/b13638/llama-server.exe),$(LLAMA_SERVER))
serve-glimmer: glimmer.ini
	"$(LLAMA_SERVER)" --models-preset "$<" --no-models-autoload --host 127.0.0.1 --port "$(PORT)" -ngl 99 -np 1 -c "$(or $(CTX),65536)"

serve-ornith: $(MODEL)
	$(LLAMA_SERVER) -m "$(MODEL)" --alias "$(or $(ALIAS),ornith)" --jinja -ngl 99 -c "$(or $(CTX),131072)" --port "$(PORT)"

# Full defaults are 16K,32K,...,256K on both axes. Override MAX_CTXS / USED_CTXS
# for a short smoke test, e.g. MAX_CTXS=16k,32k USED_CTXS=16k,32k.
context-grid-linux:
	@test -n "$(NAME)" || { echo 'Set NAME to a model from make list-models' >&2; exit 1; }
	uv run context-grid-linux.py --model "$(NAME)" $(if $(MAX_CTXS),--max-contexts "$(MAX_CTXS)") $(if $(USED_CTXS),--used-contexts "$(USED_CTXS)") $(if $(RUNS),--runs "$(RUNS)") $(if $(DECODE_TOKENS),--decode-tokens "$(DECODE_TOKENS)")

context-grid-windows:
	@test -n "$(NAME)" || { echo 'Set NAME to a model from config.yaml' >&2; exit 1; }
	uv run context-grid-windows.py --model "$(NAME)" --backend "$(or $(BACKEND),llama)" $(if $(MAX_CTXS),--max-contexts "$(MAX_CTXS)") $(if $(USED_CTXS),--used-contexts "$(USED_CTXS)") $(if $(RUNS),--runs "$(RUNS)") $(if $(DECODE_TOKENS),--decode-tokens "$(DECODE_TOKENS)")

context-grid-all:
	uv run run-context-grid-all.py $(if $(BACKEND),--backend "$(BACKEND)") $(if $(MAX_CTXS),--max-contexts "$(MAX_CTXS)") $(if $(USED_CTXS),--used-contexts "$(USED_CTXS)") $(if $(RUNS),--runs "$(RUNS)") $(if $(DECODE_TOKENS),--decode-tokens "$(DECODE_TOKENS)")

# The agent side lives outside this repo: ~/.local/bin/claude-local (run it from any project dir).

# Live VRAM + PCIe view while the agent works: sm = GPU busy %, rxpci/txpci = MB/s, fb = VRAM MB.
watch-gpu:
	nvidia-smi dmon -i 0 -s utm -d 1
