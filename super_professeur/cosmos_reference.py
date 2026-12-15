"""Internal mathematical reference suite, not an independent engineering audit."""
from fractions import Fraction as F
from .cosmos_cad import tube
from .cosmos_thermoelastic import compare
from .cosmos_professional import taylor,conjugate_gradient,rc_step,stoichiometry
from .science import digest
import math

def qualify():
    cases=[]
    def check(name,actual,expected,ok):
        cases.append({"id":name,"actual":actual,"expected":expected,"passed":bool(ok)})
    m=tube("10","8","20","1","1000",2)
    check("tube_volume",m["volume_mm3"],"640",m["volume_mm3"]=="640")
    check("tube_surface",m["surface_mm2"],"1344",m["surface_mm2"]=="1344")
    check("tube_topology",len(m["triangles"]),32,len(m["triangles"])==32 and m["closed_oriented_boundary_verified"])
    r=compare("100","10","50","200","10",[{"id":"a","alpha_per_K":"1/100000","young_mpa":"200000","cost":"5"}])
    s=r["candidates"][0]
    check("restrained_stress",s["restrained_stress_mpa"],"-100",s["restrained_stress_mpa"]=="-100")
    check("elastic_energy",s["elastic_energy_J"],"1/40",F(s["elastic_energy_J"])==F(1,40))
    r=taylor(["0","0","1"],"1","3",1)
    check("taylor_remainder",r["exact_remainder"],"4",r["exact_remainder"]=="4")
    r=conjugate_gradient(["4","4","4"],["-1","-1"],["2","4","10"])
    check("sparse_system",r["solution"],[1,2,3],r["converged"] and max(abs(a-b) for a,b in zip(r["solution"],[1,2,3]))<1e-8)
    r=rc_step("2","1/2","10","0","1",8)
    expected=10*(1-math.exp(-1))
    check("rc_voltage",r["samples"][-1]["capacitor_voltage_V"],expected,abs(r["samples"][-1]["capacitor_voltage_V"]-expected)<1e-9)
    r=stoichiometry([{"id":"A","atoms":{"A":1},"coefficient":"-2","initial_mol":"4"},
                     {"id":"A2","atoms":{"A":2},"coefficient":"1","initial_mol":"0"}])
    check("atom_balance",r["extent_mol"],"2",r["balanced"] and r["extent_mol"]=="2")
    data={"cases":cases,"passed":sum(x["passed"] for x in cases),"total":len(cases),
          "internal_reference_suite":True,"independent_reference_validation":False,"industrial_certification":False}
    return data|{"report_sha256":digest(data)}
