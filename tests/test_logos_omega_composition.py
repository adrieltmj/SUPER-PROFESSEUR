import pytest
from super_professeur.logos_omega_composition import calculate,verify

def step(id,op,*args):return {"id":id,"op":op,"args":list(args)}
def quantity(value,unit):return {"value":value,"unit":unit}

def test_energy_then_power():
    inputs={"mass":quantity(4,"kg"),"speed":quantity(3,"m/s"),
            "two":quantity(2,"1"),"duration":quantity(6,"s")}
    steps=[step("speed_squared","square","speed"),step("product","mul","mass","speed_squared"),
           step("energy","div","product","two"),step("power","div","energy","duration")]
    p=calculate(inputs,steps,"power")
    assert p["value"]=="3" and p["unit"]=="W"
    assert p["trace"][2]["value"]=="18"
    assert verify(inputs,steps,"power",p)
    p["trace"][2]["value"]="19"
    assert not verify(inputs,steps,"power",p)

def test_electricity_and_statistics():
    inputs={"r":quantity(10,"Ω"),"i":quantity("3/2","A"),"t":quantity(20,"s"),
            "other":quantity(35,"W")}
    steps=[step("voltage","mul","r","i"),step("power","mul","voltage","i"),
           step("average","mean","power","other"),step("energy","mul","average","t")]
    p=calculate(inputs,steps,"energy")
    assert p["unit"]=="J" and p["value"]=="575"
    assert verify(inputs,steps,"energy",p)

def test_invalid_programs():
    inputs={"mass":quantity(4,"kg"),"speed":quantity(3,"m/s"),"zero":quantity(0,"1")}
    for steps in ([step("bad","add","mass","speed")],
                  [step("bad","div","mass","zero")],
                  [step("bad","mul","mass","later"),step("later","square","speed")],
                  [step("mass","square","speed")],
                  [step("bad","exec","mass")]):
        with pytest.raises(ValueError):
            calculate(inputs,steps,steps[-1]["id"])
    with pytest.raises(ValueError):
        calculate(inputs,[step("x"+str(i),"square","speed") for i in range(17)],"x16")

def test_exact_rational_and_unlisted_dimension():
    p=calculate({"a":quantity("1/3","m"),"b":quantity("2/7","m")},
                [step("area","mul","a","b"),step("volume","mul","area","b")],"volume")
    assert p["value"]=="4/147" and p["unit"] is None and p["dimension"]==[0,3,0,0]
