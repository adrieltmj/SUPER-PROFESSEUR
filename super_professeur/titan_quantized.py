"""Bounded offline INT8 weight-only affine inference; not an LLM quantizer."""
from fractions import Fraction as F
from .math_tools import rational
from .science import digest

def num(x):
    v=rational(x)
    if abs(v)>1000 or v.denominator>1000000:raise ValueError("Value outside quantization bounds")
    return v

def quantize(weights,bias):
    if not isinstance(weights,list) or not 1<=len(weights)<=64 or not isinstance(weights[0],list) or not 1<=len(weights[0])<=128:raise ValueError("Invalid layer size")
    n=len(weights[0]);m=len(weights)
    if any(not isinstance(r,list) or len(r)!=n for r in weights) or not isinstance(bias,list) or len(bias)!=m:raise ValueError("Invalid affine layer shape")
    w=[[num(x) for x in r] for r in weights];b=list(map(num,bias))
    scales=[];q=[]
    for row in w:
        peak=max(map(abs,row));s=peak/127 if peak else F(1)
        scales.append(str(s));q.append([round(x/s) for x in row])
    data={"version":"titan-int8-affine-v1","shape":[m,n],"weights_int8":q,"scales":scales,"bias":list(map(str,b)),
          "original_sha256":digest({"weights":weights,"bias":bias}),
          "weight_payload_bytes_int8":m*n,"weight_payload_bytes_fp32":m*n*4,
          "packed_storage_created":False,"full_model_quantized":False}
    return data|{"model_sha256":digest(data)}

def infer(model,inputs):
    if not isinstance(model,dict):raise ValueError("Invalid model")
    data={k:v for k,v in model.items() if k!="model_sha256"}
    if model.get("model_sha256")!=digest(data) or data.get("version")!="titan-int8-affine-v1":raise ValueError("Model identity mismatch")
    shape=data.get("shape")
    if not isinstance(shape,list) or len(shape)!=2 or any(type(i) is not int for i in shape):raise ValueError("Invalid shape")
    m,n=shape
    if not 1<=m<=64 or not 1<=n<=128 or not isinstance(inputs,list) or len(inputs)!=n:raise ValueError("Invalid inference shape")
    q=data.get("weights_int8");s=data.get("scales");b=data.get("bias")
    if not isinstance(q,list) or len(q)!=m or any(not isinstance(r,list) or len(r)!=n or any(type(x) is not int or not -127<=x<=127 for x in r) for r in q):raise ValueError("Invalid quantized weights")
    if not isinstance(s,list) or not isinstance(b,list) or len(s)!=m or len(b)!=m:raise ValueError("Invalid affine parameters")
    scales=list(map(rational,s));bias=list(map(num,b));x=list(map(num,inputs))
    if any(not 0<v<=1000 or v.denominator>127000000 for v in scales):raise ValueError("Invalid scale")
    values=[str(scale*sum(w*v for w,v in zip(row,x))+offset) for row,scale,offset in zip(q,scales,bias)]
    return {"outputs":values,"model_sha256":model["model_sha256"],"network_used":False,
            "integer_weight_inference":True,"integer_activation_inference":False,"general_language_model":False}

def qualify(weights,bias,samples):
    if not isinstance(samples,list) or not 1<=len(samples)<=32:raise ValueError("Expected 1–32 reference inputs")
    model=quantize(weights,bias);w=[[num(x) for x in row] for row in weights];b=list(map(num,bias))
    checks=[]
    for inputs in samples:
        actual=infer(model,inputs);x=list(map(num,inputs))
        expected=[sum(a*v for a,v in zip(row,x))+off for row,off in zip(w,b)]
        error=max(abs(F(y)-v) for y,v in zip(actual["outputs"],expected))
        # Round-to-nearest weight quantization contributes at most scale/2 per weight.
        bound=max(F(s)*sum(map(abs,x))/2 for s in model["scales"])
        checks.append({"max_absolute_error":str(error),"theoretical_bound":str(bound),"within_bound":error<=bound})
    data={"model":model,"checks":checks,"all_bounds_passed":all(r["within_bound"] for r in checks),
          "accuracy_on_real_tasks_measured":False,"speedup_measured":False,"llm_qualified":False}
    return data|{"report_sha256":digest(data)}
