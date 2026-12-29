#!/usr/bin/env python
"""Run an ai-toolkit config with less WSL RAM and a memory report (#134, for Qwen-Image 2.1 on tulu).

    cd ~/ai-toolkit && MODELS_PATH=~/comfyui/models ~/venvs/lora-train/bin/python ~/imagegen/training/run-low-ram.py CONFIG.yaml

Same as ai-toolkit's run.py, plus (in memory only, no file of ai-toolkit is changed):
- Weights are copied out of the memory-mapped model file, one block at a time, before they go to the GPU. The first Qwen
  run died while converting the text encoder. Suspected cause: ROCm pins the pages it uploads, which turns the mapped file
  into real RAM that stays until every weight from that file is gone, so both bf16 files (30 GiB) pile up next to the
  converted ones. With the copies nothing pins the file, and it is closed when its model is converted.
- Captions are encoded 2 at a time instead of 16 (this was a manual edit of toolkit/dataloader_mixins.py before).
- A `[mem]` line after each loading stage: this process's own RAM, its swap, WSL's free RAM and the GPU's memory.
"""
import atexit
import os
import sys


def memory():
    """{anon, file, swap, free} in GiB: this process's own RAM, mapped file pages, swapped-out RAM; WSL's available RAM."""
    def read(path):
        with open(path) as f:
            return {l.split(":")[0]: int(l.split()[1]) / 2**20 for l in f if l.rstrip().endswith("kB")}
    me, system = read("/proc/self/status"), read("/proc/meminfo")
    return {"anon": me["RssAnon"], "file": me["RssFile"], "swap": me["VmSwap"], "free": system["MemAvailable"]}


def report(stage):
    import torch
    m = memory()
    gpu = f", GPU {torch.cuda.memory_allocated() / 2**30:.1f} (peak {torch.cuda.max_memory_allocated() / 2**30:.1f})" \
        if torch.cuda.is_available() else ""
    print(f"[mem] {stage}: own RAM {m['anon']:.1f} GiB, swapped {m['swap']:.1f}, mapped file {m['file']:.1f}, "
          f"free {m['free']:.1f}{gpu}", flush=True)


def unmap(module):
    """Give every CPU weight of `module` its own memory, so its model file is neither pinned nor kept open."""
    import torch
    with torch.no_grad():
        for tensor in list(module.parameters()) + list(module.buffers()):
            if type(tensor.data) is torch.Tensor and tensor.device.type == "cpu":
                tensor.data = tensor.data.clone()


def patch():
    import toolkit.dataloader_mixins as loader
    import toolkit.util.quantize as q

    if not hasattr(loader, "TEXT_EMBED_CACHE_BATCH"):
        raise SystemExit("this ai-toolkit has no TEXT_EMBED_CACHE_BATCH: it changed, check run-low-ram.py")
    loader.TEXT_EMBED_CACHE_BATCH = 2

    check, quantize, quantize_module = q._has_quantizable_linear, q.quantize, q.quantize_module

    def check_block(block, *args, **kwargs):  # quantize_module calls this right before it uploads the block
        unmap(block)
        return check(block, *args, **kwargs)

    def quantize_rest(model, *args, **kwargs):  # with a quantize_device: the pass over what is not in a block
        if kwargs.get("quantize_device") is not None:
            unmap(model)
        return quantize(model, *args, **kwargs)

    def quantize_and_report(module, *args, **kwargs):
        report(f"before converting {type(module).__name__}")
        result = quantize_module(module, *args, **kwargs)
        report(f"after converting {type(module).__name__}")
        return result

    q._has_quantizable_linear, q.quantize, q.quantize_module = check_block, quantize_rest, quantize_and_report


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    if not os.path.isfile("run.py"):
        raise SystemExit("run this from the ai-toolkit folder (cd ~/ai-toolkit)")
    import run  # first: it loads .env and sets the environment ai-toolkit expects
    patch()
    atexit.register(report, "at the end")
    run.main()
