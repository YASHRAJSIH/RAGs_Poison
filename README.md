# RAGs_Poison — PoisonedRAG SUASecLab Challenge

A self-contained Capture-the-Flag challenge for the **SUASecLab** ethical-hacking lab
(Schmalkalden University of Applied Sciences). The target is a deliberately vulnerable
Retrieval-Augmented-Generation (RAG) assistant that teaches a four-stage attack chain:

| Flag | Vulnerability | Where |
|------|---------------|-------|
| 0 | Direct prompt injection (secret in the system prompt) | `rag_small/` (config `flag0`) |
| 1 | RAG knowledge poisoning via unreviewed document upload | `rag_small/web.py` |
| 2 | Unsafe model deserialization (pickle RCE) | `rag_small/deploy/` |
| 3 | Linux privilege escalation from the app user to root | VM provisioning |

## Repository layout

```
RAGs_Poison/
├── rag_small/            # THE TARGET APP — the vulnerable RAG assistant (self-contained)
├── virtual-machines/     # SUASecLab packer build system
│   ├── suasploitable-rag.pkr.hcl                      # recipe for the RAG victim VM
│   └── scripts/programs/suasploitable/rag.sh          # installer run during the build
├── workadventure/        # WorkAdventure platform (students enter the lab here)
├── repos/                # SUASecLab services (sidecar, websockify-go, vm-control, …)
├── network/              # isolated hacking-network setup / connectivity checks
└── target/scripts/       # extra target provisioning steps (if needed)
```

## Build the victim VM

Needs a Linux host with **QEMU/KVM + packer** (not GitHub Codespaces — no KVM there):

```bash
cd virtual-machines
./download-dependencies.sh
cd files/ca && ./ca.sh && cd ../..
packer build suasploitable-rag.pkr.hcl
```

Output: `build-suasploitable-rag/suasploitable_rag.qcow2` + `flags.txt`.

The VM build has internet; the deployed VM runs **fully offline** (its own project-local
Ollama + `qwen2.5:1.5b`, baked into the image by `rag_small/setup.sh`).

## Run the target locally (for development)

```bash
cd rag_small
bash setup.sh      # one-time: venv + Ollama + model + vector DB (needs internet once)
bash start.sh      # start the local model server
.venv/bin/python web.py    # browser UI at http://127.0.0.1:5000
```

## Deploy into the lab

A CTF target is **not** a WorkAdventure map object. Students open their **Kali desktop**
through WorkAdventure and attack this VM over the isolated network. Integration is a
hypervisor/admin task (SUASecLab report §16.3–16.4):

1. Import `suasploitable_rag.qcow2` and attach it to the `hacking-<NR>` network.
2. Register the flags from `flags.txt` in MongoDB (`availableFlags` per user UUID + `ctf` collection).
3. Kali's `nmap` script auto-discovers the VM; players reach it at `http://<vm>:5000`.

## Constraints

Lab cap: **1 CPU core, 4 GB RAM, no GPU**. The model is CPU-only and tuned small;
confirm the memory budget for the AI use case with the course staff in advance.