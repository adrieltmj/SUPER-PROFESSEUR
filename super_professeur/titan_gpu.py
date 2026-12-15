"""Optional torch dense solver. No model download or GPU provisioning."""
import math
from .math_tools import rational

def prepare(matrix,vector):
    if not isinstance(matrix,list) or not 1<=len(matrix)<=128:
        raise ValueError("Matrix dimension must be 1–128")
    n=len(matrix)
    if any(not isinstance(r,list) or len(r)!=n for r in matrix) or not isinstance(vector,list) or len(vector)!=n:
        raise ValueError("Square matrix and matching vector required")
    def number(v):
        x=rational(v)
        if abs(x)>10000 or x.denominator>10000:
            raise ValueError("Number exceeds bounds")
        return float(x)
    return [[number(v) for v in row] for row in matrix],[number(v) for v in vector]

def choose_device(n,cuda,free_bytes,allow_gpu):
    if allow_gpu is True and cuda and n>=32 and free_bytes>=512*1024**2:
        return "cuda:0"
    return "cpu"

def residual(matrix,vector,solution):
    if len(solution)!=len(vector) or any(not math.isfinite(v) for v in solution):
        raise ValueError("Invalid numerical solution")
    error=max(abs(math.fsum(a*x for a,x in zip(row,solution))-b) for row,b in zip(matrix,vector))
    scale=max(math.fsum(abs(a) for a in row) for row in matrix)*max(abs(x) for x in solution)+max(abs(b) for b in vector)
    return error, error/scale if scale else error

def solve(matrix,vector,*,allow_gpu=False):
    A,b=prepare(matrix,vector)
    import torch
    cuda=allow_gpu is True and torch.cuda.is_available()
    free=torch.cuda.mem_get_info(0)[0] if cuda else 0
    device=choose_device(len(A),cuda,free,allow_gpu)
    with torch.inference_mode():
        m=torch.tensor(A,dtype=torch.float64,device=device)
        v=torch.tensor(b,dtype=torch.float64,device=device)
        try:
            x=torch.linalg.solve(m,v).cpu().tolist()
        except RuntimeError as exc:
            raise ValueError("Numerical solve failed; singularity or backend error") from exc
    error,relative=residual(A,b,x)
    return {"device":device,"dimension":len(A),"solution":x,"absolute_residual":error,
            "relative_backward_error":relative,"residual_threshold_passed":relative<=1e-10,
            "condition_number_estimated":False,"forward_accuracy_certified":False,
            "gpu_speedup_measured":False,"method":"torch_float64_dense_solve"}
