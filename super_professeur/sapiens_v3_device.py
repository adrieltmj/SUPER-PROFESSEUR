"""Explicit accelerator admission for the small V3 FP32 pilot."""
MIN_FREE_BYTES=6*1024**3

def check_device(torch,device):
    if device=="cpu":return "cpu"
    if device!="cuda:0":raise ValueError("Choose cpu or cuda:0 explicitly")
    if not torch.cuda.is_available() or torch.cuda.device_count()<1:
        raise RuntimeError("CUDA unavailable; no silent CPU fallback")
    free,total=torch.cuda.mem_get_info(0)
    if free<MIN_FREE_BYTES:
        raise RuntimeError("Insufficient free CUDA memory for this experimental pilot")
    return "cuda:0"
