# serverv2: tool calling + general chat

The gateway for the **SFT + DPO** model: LangGraph routing, guardrails, Langfuse tracing and a Gradio chat UI.
Ask it something a tool can answer ("weather in Delhi", "convert 500 INR to USD") and it calls the tool.
Ask it anything else ("tell me a joke") and it answers as a normal chatbot.

This page walks through **everything on Windows, step by step, in PowerShell**, including the one-time setup.
If you've never used a terminal much, follow it top to bottom and copy-paste the commands.

---

## Contents
1. [How the pieces fit](#1-how-the-pieces-fit)
2. [What you need](#2-what-you-need)
3. [One-time setup](#3-one-time-setup)
4. [Start everything (every time)](#4-start-everything-every-time)
5. [Check it works](#5-check-it-works)
6. [Using the chat UI](#6-using-the-chat-ui)
7. [Export your 👍 / 👎 feedback](#7-export-your---feedback)
8. [Stop everything](#8-stop-everything)
9. [Settings](#9-settings-environment-variables)
10. [Troubleshooting](#10-troubleshooting)
11. [How it works inside](#11-how-it-works-inside)

---

## 1. How the pieces fit

Three programs run at the same time, each in its own window:

```
 Browser  ──►  Gradio UI (:7860)  ──►  Gateway (:8100)  ──►  Model server (:8000 vLLM  or  :11434 Ollama)
                python -m serverv2.ui    uvicorn serverv2.gateway   the fine-tuned Qwen2.5-0.5B
                                              │
                                              └──► Langfuse (cloud): every request traced + scored
```

| Piece | What it does | Port |
|---|---|---|
| **Model server** | Runs the model. Only turns text into text. | 8000 (vLLM) or 11434 (Ollama) |
| **Gateway** | Builds the prompt, checks the model's JSON, runs guardrails and tools, falls back to chat | 8100 |
| **UI** | The chat page you open in the browser | 7860 |

You need **one** model server: **vLLM** (faster, needs WSL + a GPU) **or Ollama** (easiest, works on any PC).

---

## 2. What you need

| Thing | Why | Get it |
|---|---|---|
| Windows 10/11 + PowerShell | All commands below are PowerShell | built in |
| Git | to download the repo | https://git-scm.com/download/win |
| Miniconda (Python manager) | creates a clean Python 3.12 environment | https://docs.conda.io/en/latest/miniconda.html |
| **Either** Ollama | easiest model server | https://ollama.com/download |
| **or** WSL2 + an NVIDIA GPU (6 GB+) | for vLLM (Linux only, so it runs inside WSL) | see [3.4b](#34b-model-server-option-b-vllm-in-wsl) |
| A free Langfuse account (optional) | tracing + saving 👍/👎 | https://cloud.langfuse.com |

> **Use Python 3.12.** Newer versions (3.13/3.14) may not have ready-made packages for everything yet.

---

## 3. One-time setup

Do this section **once**. After that, only [section 4](#4-start-everything-every-time) is needed.

### 3.1 Download the repo

Open **PowerShell** (Start menu → type "PowerShell") and run:

```powershell
cd $HOME\Documents
git clone https://github.com/SwapnilS-15/Toolcaller-SLM.git
cd Toolcaller-SLM
```

Every later command assumes you are **inside this folder** (the "repo root").
To get back to it in a new window: `cd $HOME\Documents\Toolcaller-SLM`

### 3.2 Create the Python environment

```powershell
# first time using conda in PowerShell only: lets `conda activate` work, then CLOSE and REOPEN PowerShell
conda init powershell

conda create -n serve python=3.12 -y
conda activate serve
pip install -r requirements-serve.txt
pip install gradio
```

- `serve` is just the environment's name. Your prompt now starts with `(serve)`.
- `requirements-serve.txt` has the gateway packages; `gradio` is only for the chat UI, so it's installed separately.
- **Every new PowerShell window:** run `conda activate serve` before the Python commands below.

<details>
<summary>No conda? Use Python's built-in venv instead</summary>

```powershell
# install Python 3.12 from python.org first, then:
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned   # once, allows the activate script to run
.\.venv\Scripts\Activate.ps1
pip install -r requirements-serve.txt
pip install gradio
```
In every new window use `.\.venv\Scripts\Activate.ps1` instead of `conda activate serve`.
</details>

### 3.3 Langfuse keys (optional, but needed for tracing and 👍/👎)

Without keys everything still runs; you just don't get traces or saved feedback.

1. Sign up at https://cloud.langfuse.com, create a project, then **Settings → API Keys → Create**.
2. Create the `.env` file in the **repo root** from the template and open it:

   ```powershell
   Copy-Item server\.env.example .env
   notepad .env
   ```
3. Fill it in and save:

   ```
   LANGFUSE_PUBLIC_KEY=pk-lf-...      # starts with pk-
   LANGFUSE_SECRET_KEY=sk-lf-...      # starts with sk-
   LANGFUSE_HOST=https://cloud.langfuse.com
   ```
   - Use the host of **your** region: `https://cloud.langfuse.com` (EU), `https://us.cloud.langfuse.com` (US),
     `https://jp.cloud.langfuse.com` (Japan). It's in your browser's address bar when you're logged in.
   - Don't swap the two keys: **pk** = public, **sk** = secret. Swapped keys give `401 Unauthorized`.
   - `.env` is git-ignored, so your keys never get pushed to GitHub.

### 3.4a Model server option A: Ollama (easiest)

1. Install Ollama from https://ollama.com/download and start it (it runs in the system tray).
2. Download the model (≈ 530 MB, once):

   ```powershell
   ollama pull Avahan/qwen2.5_0.5b-instruct-fc-Chat:dpo
   ```
3. Tell the gateway to use this name (it looks for `qwen2.5_0.5b-instruct-fc-Chat:dpo` by default):

   ```powershell
   notepad .env
   ```
   and add the line:
   ```
   OLLAMA_MODEL=Avahan/qwen2.5_0.5b-instruct-fc-Chat:dpo
   ```

In the UI you'll then pick **ollama** as the backend.

### 3.4b Model server option B: vLLM in WSL

vLLM only runs on Linux, so it runs inside **WSL** (a Linux system built into Windows). Faster than Ollama, needs an NVIDIA GPU.

**1. Install Ubuntu** (PowerShell, then restart the PC if asked):
```powershell
wsl --install -d Ubuntu-24.04
```
It asks you to create a Linux username + password. You land in a Linux shell (prompt like `you@PC:~$`).
To open it again later: `wsl -d Ubuntu-24.04`

**2. Check the GPU is visible inside Linux:**
```bash
nvidia-smi
```
You should see your GPU. **Never install an NVIDIA driver inside Ubuntu**; the Windows driver is shared automatically.

**3. Install build tools + vLLM** (still in the Linux shell; takes a while, several GB):
```bash
sudo apt update
sudo apt install -y build-essential python3-dev       # vLLM compiles small kernels at start-up and needs a C compiler
curl -LsSf https://astral.sh/uv/install.sh | sh        # fast pip replacement
source ~/.bashrc
uv venv ~/vllm-env --python 3.12
source ~/vllm-env/bin/activate
uv pip install vllm --torch-backend=auto
```

**4. Create the start script** so you never retype the long command:
```bash
nano ~/start_dpo_vllm.sh
```
Paste this, then save with `Ctrl+O`, `Enter`, and exit with `Ctrl+X`:
```bash
#!/bin/bash
source ~/vllm-env/bin/activate
export VLLM_USE_FLASHINFER_SAMPLER=0     # avoids needing the full CUDA toolkit (nvcc)
vllm serve SwapniL-pr1117/qwen2.5-0.5b-instructv2-fc \
  --served-model-name dpo-toolcaller \
  --dtype bfloat16 \
  --max-model-len 4096 \
  --gpu-memory-utilization 0.7 \
  --generation-config vllm
```
Then make it runnable (once):
```bash
chmod +x ~/start_dpo_vllm.sh
```

- The first run downloads the model from Hugging Face (≈ 1 GB) into `~/.cache/huggingface`.
- If you trained the model yourself, replace the Hugging Face name with the path to your `merged` folder, e.g.
  `"/mnt/c/Users/<you>/.../notebooks/5_DPO_Training/outputs/dpo_qwen2.5-0.5b/merged"`
  (Windows `C:\` is `/mnt/c/` inside WSL; copying the folder into Linux, e.g. `~/models/`, loads faster).
- `--gpu-memory-utilization 0.7` leaves room for Windows on a 6 GB card. On a bigger GPU you can raise it.
- `--generation-config vllm` stops the model's default sampling settings (temperature 0.7, repetition penalty)
  from being applied, which would hurt JSON accuracy.
- `--served-model-name dpo-toolcaller` must match `VLLM_MODEL` in the gateway (that's the default).

---

## 4. Start everything (every time)

Open **three PowerShell windows**. Order matters: model → gateway → UI.

**Window 1: model server**

*vLLM:*
```powershell
wsl -d Ubuntu-24.04
```
```bash
~/start_dpo_vllm.sh
```
Wait for `Application startup complete` (first start ≈ 1–3 min). Leave the window open.

*Ollama:* nothing to do if the Ollama app is running (tray icon). Check with `ollama list`.

**Window 2: gateway**
```powershell
cd $HOME\Documents\Toolcaller-SLM
conda activate serve
uvicorn serverv2.gateway:app --port 8100 --reload
```
Wait for `Application startup complete`. `--reload` restarts it automatically when you edit a `.py` file
(but **not** when you edit `.env`: then press `Ctrl+C` and run the command again).

**Window 3: chat UI**
```powershell
cd $HOME\Documents\Toolcaller-SLM
conda activate serve
python -m serverv2.ui
```
Open **http://localhost:7860** in your browser.

---

## 5. Check it works

| Check | How | Expected |
|---|---|---|
| Model server (vLLM) | `curl.exe http://localhost:8000/v1/models` | JSON listing `dpo-toolcaller` |
| Model server (Ollama) | `ollama list` | `Avahan/qwen2.5_0.5b-instruct-fc-Chat:dpo` |
| Gateway alive | open http://localhost:8100/health | `{"status":"ok","tracing":true}` (`false` = no Langfuse keys) |
| Gateway API page | open http://localhost:8100/docs | interactive page, try **POST /chat** |
| Model answers correctly | `python -m serverv2.smoke_test` | tool calls for tool questions, `[]` for "Tell me a joke" (vLLM only) |
| The flow diagram | open http://localhost:8100/graph | Mermaid text, paste into https://mermaid.live |

A test request straight from PowerShell, no UI needed:
```powershell
Invoke-RestMethod -Uri http://localhost:8100/chat -Method Post -ContentType "application/json" `
  -Body '{"query": "What is the weather in Prayagraj?", "backend": "vllm"}'
```
Use `"backend": "ollama"` if you chose Ollama.

---

## 6. Using the chat UI

- **Backend** (right side): `vllm` or `ollama`, whichever model server you started.
- **Approve risky actions**: tick it to let `send_email` run (it's simulated, nothing is sent).
  Without it, the gateway asks for confirmation first.
- **Details panel** (right): guardrail result, the path through the graph, what the model saw (PII masked),
  the raw tool calls, latency and the Langfuse trace ID.
- **👍 Correct / 👎 Wrong**: rates the last answer. It's saved as a `user_feedback` score (1 / 0) on that
  request's Langfuse trace. The UI says *"Saved to Langfuse"* when it worked.
- Example prompts are under the chat box: tool calls, multi-tool, Hinglish, PII, prompt injection, plain chat.

**Where to see it in Langfuse:** your project → **Tracing**. Each chat message is one trace named `chat`, with one
row per step (`input_guard`, `call_model`, `validate`, ...). Click the `chat` row → **Scores**, or use
**Evaluation → Scores** and filter Name = `user_feedback`.

---

## 7. Export your 👍 / 👎 feedback

Turns the rated chats into a JSONL file you can use as training data (e.g. new DPO pairs). Run from the **repo root**
with the gateway's `.env` in place (the script reads the same Langfuse keys):

```powershell
cd $HOME\Documents\Toolcaller-SLM
conda activate serve
python scripts/export_feedback.py --value all   # 👍 and 👎  -> data\feedback\feedback_all.jsonl
python scripts/export_feedback.py               # 👍 only    -> data\feedback\feedback_good.jsonl
python scripts/export_feedback.py --value 0     # 👎 only    -> data\feedback\feedback_bad.jsonl
```

- The `data\feedback\` folder is created automatically. It's git-ignored (it holds real user queries).
- Custom location: `python scripts/export_feedback.py --value all --out my_folder\feedback.jsonl`
- Each line: `trace_id`, `rating` (1 = 👍, 0 = 👎), `comment`, `timestamp`, `query` (PII-masked), `reply`,
  `raw_model_output`, `tool_calls`, `path`.
- Open it in VS Code, or peek at the first line: `Get-Content data\feedback\feedback_all.jsonl -TotalCount 1`
- How to use it: 👍 rows are verified-good answers (*chosen*); 👎 rows are bad answers (*rejected*). Write the
  correct answer for each 👎 and you have new DPO preference pairs.

---

## 8. Stop everything

- UI and gateway windows: `Ctrl+C`.
- vLLM: `Ctrl+C` in the WSL window. To free all of WSL's memory/GPU: `wsl --shutdown` (PowerShell).
- Ollama: right-click the tray icon → Quit (or leave it; it unloads the model after a few idle minutes).

> Stop vLLM before running training or export notebooks: it holds ~4 GB of GPU memory.

---

## 9. Settings (environment variables)

All optional. Put them in `.env` (repo root) **or** set them for the current window with `$env:NAME="value"`
**before** starting the gateway / UI. Restart the gateway after changing `.env`.

| Variable | Default | Used by | Meaning |
|---|---|---|---|
| `VLLM_URL` | `http://localhost:8000/v1` | gateway | where vLLM runs |
| `VLLM_MODEL` | `dpo-toolcaller` | gateway, smoke test | vLLM's `--served-model-name` (`sft-toolcaller` for the older SFT model) |
| `OLLAMA_URL` | `http://localhost:11434/v1` | gateway | where Ollama runs |
| `OLLAMA_MODEL` | `qwen2.5_0.5b-instruct-fc-Chat:dpo` | gateway | Ollama model name (see `ollama list`) |
| `CHAT_ENABLED` | `1` | gateway | `0` = old canned "no tool" reply instead of general chat |
| `CHAT_TEMPERATURE` | `0.3` | gateway | chat answers only; tool calls always use 0 |
| `CHAT_MAX_TOKENS` | `300` | gateway | max length of a chat answer |
| `GATEWAY_URL` | `http://localhost:8100` | UI | where the UI finds the gateway (change if you change the port) |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` / `LANGFUSE_HOST` | none | gateway, export script | Langfuse keys; no keys = tracing off |

Example, gateway on another port:
```powershell
uvicorn serverv2.gateway:app --port 8090 --reload      # window 2
$env:GATEWAY_URL="http://localhost:8090"; python -m serverv2.ui   # window 3
```

---

## 10. Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `conda : The term 'conda' is not recognized` | conda not set up for PowerShell | run `conda init powershell` from the **Anaconda Prompt**, reopen PowerShell |
| `No module named 'serverv2'` / `'src'` | not in the repo root | `cd $HOME\Documents\Toolcaller-SLM` first |
| `No module named 'gradio'` (or fastapi, langgraph...) | env not active or packages missing | `conda activate serve`, then `pip install -r requirements-serve.txt` and `pip install gradio` |
| `[WinError 10013] An attempt was made to access a socket...` | Windows reserved that port (happens after WSL/Docker start) | admin PowerShell: `net stop winnat` then `net start winnat`; or use another port (see section 9) |
| `TypeError: OTLPSpanExporter... unexpected keyword argument 'max_request_size'` | `langfuse` updated, OpenTelemetry packages too old | `pip install -U opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp-proto-http` |
| `Failed to export spans ... 401 Unauthorized` | wrong / swapped Langfuse keys or wrong region host | check `.env` (pk = public, sk = secret, your region's host), restart the gateway |
| `/health` shows `"tracing": false` | `.env` not found or edited after start | `.env` must be in the repo root; restart the gateway |
| UI: *"Gateway error"* | gateway not running or other port | start window 2; check `GATEWAY_URL` |
| `Connection refused` / `Connection error` on port 8000 | vLLM not started yet or still loading | wait for `Application startup complete` in the WSL window |
| Ollama backend: `model ... not found` | name mismatch | `ollama list`, then set `OLLAMA_MODEL` in `.env` to that exact name |
| vLLM: `Failed to find C compiler` | build tools missing in Ubuntu | `sudo apt install -y build-essential python3-dev` |
| vLLM: `Could not find nvcc` | FlashInfer sampler needs the CUDA toolkit | keep `export VLLM_USE_FLASHINFER_SAMPLER=0` in the start script |
| vLLM: out of memory at start-up | other apps use the GPU | close GPU apps / Ollama, or lower `--gpu-memory-utilization` to 0.6 |
| `Permission denied: ./start_dpo_vllm.sh` | script not executable | `chmod +x ~/start_dpo_vllm.sh` |
| `export_feedback.py`: `KeyError: 'LANGFUSE_PUBLIC_KEY'` | no `.env` in the current folder | run it from the repo root with `.env` there |
| Langfuse shows no `user_feedback` | no button clicked yet, or click failed | click 👍/👎, wait for *"Saved to Langfuse"*, refresh Langfuse |

---

## 11. How it works inside

### Why chat fallback works now
- The SFT model never returned `[]`: "Tell me a joke" became `get_weather(New York)`.
- The DPO model returns `[]` when no tool fits (82% on 300 frozen questions, `09_eval_base_sft_dpo`),
  so `[]` is a reliable signal for "this is chat, not a tool request".
- In plain chat (no tool system prompt) it answers in text: 0% tool-JSON leakage on 50 prompts.

### Flow
```
input_guard ─(injection)─► blocked
     │
call_model (tool prompt) ─► validate ─(bad JSON / wrong args)─► refuse
                                 │  └─(returned [])─► general_chat   same model, NO tool prompt
                                 ▼
                          output_guard ─(ungrounded)─► refuse
                                 │      └─(risky tool)─► confirm
                                 ▼
                           execute ─► respond
```
- `general_chat` only sees the **masked** query (PII placeholders), after the injection check.
- Safety net: if a chat answer still comes back as tool JSON, the old canned reply is shown instead.
- Every response has a `mode`: `tool` | `chat` | `no_tool` | `other`, also logged to Langfuse as a score.

### Files
| File | What's in it |
|---|---|
| `gateway.py` | FastAPI app: `/chat`, `/feedback`, `/health`, `/graph` |
| `graph.py` | the LangGraph flow above, model backends, chat fallback |
| `guardrails.py` | prompt-injection check, PII masking, argument grounding |
| `tools.py` | the real tools: weather (Open-Meteo), currency (Frankfurter), calculator, simulated email |
| `tracing.py` | Langfuse trace + automatic scores + `user_feedback` |
| `ui.py` | Gradio chat UI |
| `smoke_test.py` | a few direct questions to vLLM |
| `../scripts/export_feedback.py` | export rated chats from Langfuse (section 7) |

### Endpoints
| Method | Path | Body / result |
|---|---|---|
| POST | `/chat` | `{"query": "...", "backend": "vllm" \| "ollama", "confirm": false}` → reply, mode, guardrail, tool calls, trace ID |
| POST | `/feedback` | `{"trace_id": "...", "good": true}` → saves 👍/👎 to Langfuse |
| GET | `/health` | status + whether tracing is on |
| GET | `/graph` | Mermaid diagram of the graph |
| GET | `/docs` | interactive API page |

### Docker (gateway only)
```powershell
docker run -p 8100:8100 --env-file .env -e VLLM_URL=http://host.docker.internal:8000/v1 `
  ghcr.io/swapnils-15/toolcaller-slm-gateway
```
The model server still runs separately (vLLM/Ollama on your PC). Then start the UI as in section 4.

`server/` (v1, SFT model, tool calls only) is unchanged and still works; see [`../server/README.md`](../server/README.md).
