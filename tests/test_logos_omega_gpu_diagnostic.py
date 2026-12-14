from super_professeur.logos_omega_gpu_diagnostic import gate,MODEL,REVISION,MAX_OUTPUT

def test_gate_requires_both_partitions():
    assert MAX_OUTPUT==384 and len(REVISION)==40 and MODEL.endswith("7B-Instruct")
    good={"total":12,"strict_correct":6}
    assert not gate({"diagnostic":good})
    assert not gate({"diagnostic":good,"reserved":{"total":12,"strict_correct":5}})
    assert gate({"diagnostic":good,"reserved":good})
    assert not gate({"diagnostic":good,"reserved":{"total":11,"strict_correct":11}})
