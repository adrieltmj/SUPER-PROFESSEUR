import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v5_audit import evidence
from super_professeur.sapiens_v6_retention import probes
from super_professeur.sapiens_v6_architectures import protocol,footprint,compare,PROFILES
PINS={"360m_base":"b"*40,"1700m_base":"c"*40}

def reports():
    p=protocol(PINS);out={}
    for i,(k,s) in enumerate(p["profiles"].items()):
        h=str(i+1)*64
        def raw(rows):
            return {"suite_sha256":digest(rows),"adapter_sha256":h,"records":[{"id":r["id"],"completed":True,"output":r.get("chosen",r["expected"])} for r in rows]}
        out[k]={"profile":k,"protocol_sha256":digest(p),**s,"weights_sha256":h,
                "tokenizer_sha256":"d"*64,"environment_sha256":"e"*64,
                "state_before_sha256":h,"state_after_sha256":h,"training_performed":False,
                "device":"cpu","dtype":"float32","threads":2,"decoding":"greedy",
                "development":raw(evidence()["development"]),"methods":raw(probes()),
                "telemetry":{"elapsed_seconds":i+1,"peak_rss_bytes":1000*(i+1),"generated_tokens":76}}
    return out

def test_weights_only():
    assert footprint("360m_base")["fp32_bytes"]==1_440_000_000
    assert footprint("1700m_base")["int4_bytes"]==850_000_000
    with pytest.raises(ValueError):protocol({"360m_base":"main","1700m_base":"c"*40})

def test_paired_comparison():
    r=compare(PINS,reports())
    assert r["pareto_profiles"]==["135m_base"]
    assert r["results"]["135m_base"]["development"]["correct"]==56
    assert r["results"]["135m_base"]["methods"]["correct"]==20
    assert r["automatic_promotion"] is False

def test_fail_closed():
    for field,value in [("environment_sha256","f"*64),("state_after_sha256","f"*64),("training_performed",True),("revision","main")]:
        r=reports();r["360m_base"][field]=value
        with pytest.raises(ValueError):compare(PINS,r)
    r=reports();r["360m_base"]["telemetry"]["elapsed_seconds"]=float("nan")
    with pytest.raises(ValueError):compare(PINS,r)
    r=reports();r.pop("360m_base")
    with pytest.raises(ValueError):compare(PINS,r)
