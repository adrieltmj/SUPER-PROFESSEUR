"""Exact two-factor hypotheses, prospective tests and discrete enclosure design."""
from fractions import Fraction as F
from itertools import combinations_with_replacement,product
from .logos_dimension_plan import bounded
from .science import digest

def seal(data):return data|{"report_sha256":digest(data)}
def num(v):
    x=bounded(v)
    if abs(x)>10000 or x.denominator>10000:raise ValueError("Input exceeds experiment bounds")
    return x

def observations(rows,minimum,maximum):
    if not isinstance(rows,list) or not minimum<=len(rows)<=maximum:raise ValueError("Invalid observation count")
    out={}
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"x","z","y"}:raise ValueError("Expected x, z, y")
        x,z,y=map(num,(r["x"],r["z"],r["y"]))
        if (x,z) in out:raise ValueError("Duplicate factor coordinates")
        out[x,z]=y
    return out

def grid(rows):
    if not isinstance(rows,list) or not 2<=len(rows)<=12:raise ValueError("Expected 2–12 prospective points")
    values=[]
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"x","z"}:raise ValueError("Expected x and z")
        values.append((num(r["x"]),num(r["z"])))
    if len(set(values))!=len(values):raise ValueError("Duplicate prospective point")
    return sorted(values)

def points_out(rows):return [{"x":str(x),"z":str(z),"y":str(y)} for (x,z),y in sorted(rows.items())]
def grid_out(rows):return [{"x":str(x),"z":str(z)} for x,z in rows]

def hypotheses(training,validation,tolerance="0"):
    # Four corners of a two-level factorial grid; two competing response surfaces.
    fit=observations(training,4,4);held=observations(validation,2,12);tol=num(tolerance)
    xs=sorted({x for x,z in fit});zs=sorted({z for x,z in fit})
    if len(xs)!=2 or len(zs)!=2 or set(fit)!=set(product(xs,zs)) or set(fit)&set(held) or tol<0:
        raise ValueError("Complete 2x2 factorial grid, disjoint validation and nonnegative tolerance required")
    x0,x1=xs;z0,z1=zs
    if any(not x0<=x<=x1 or not z0<=z<=z1 for x,z in held):raise ValueError("Validation outside fitted rectangle")
    y00,y01,y10,y11=(fit[x,z] for x,z in product(xs,zs))
    interaction=(y11-y10-y01+y00)/((x1-x0)*(z1-z0))
    b=(y10-y00)/(x1-x0)-interaction*z0
    c=(y01-y00)/(z1-z0)-interaction*x0
    a=y00-b*x0-c*z0-interaction*x0*z0
    # Additive least-squares fit on balanced factorial corners using marginal means.
    ba=(y10+y11-y00-y01)/(2*(x1-x0));ca=(y01+y11-y00-y10)/(2*(z1-z0))
    aa=(y00+y01+y10+y11)/4-ba*(x0+x1)/2-ca*(z0+z1)/2
    models=[]
    for name,coeff in (("additive",[aa,ba,ca,F(0)]),("bilinear",[a,b,c,interaction])):
        def predict(x,z):return coeff[0]+coeff[1]*x+coeff[2]*z+coeff[3]*x*z
        errors=[y-predict(x,z) for (x,z),y in fit.items()]
        if name=="bilinear" and any(errors):raise RuntimeError("Interpolation check failed")
        if name=="additive":
            for basis in (lambda x,z:1,lambda x,z:x,lambda x,z:z):
                if sum(e*basis(*k) for k,e in zip(fit,errors)):raise RuntimeError("Normal equation check failed")
        ve=[y-predict(x,z) for (x,z),y in sorted(held.items())]
        models.append({"family":name,"coefficients":list(map(str,coeff)),
                       "training_mse":str(sum(e*e for e in errors)/4),
                       "validation_mse":str(sum(e*e for e in ve)/len(ve)),
                       "within_validation_tolerance":all(abs(e)<=tol for e in ve)})
    models.sort(key=lambda r:(F(r["validation_mse"]),r["family"]!="additive"))
    return seal({"training":points_out(fit),"validation":points_out(held),"tolerance":str(tol),"models":models,
                 "interaction_coefficient":str(interaction),"preferred_candidate":models[0]["family"] if models[0]["within_validation_tolerance"] else None,
                 "domain":{"x":list(map(str,xs)),"z":list(map(str,zs))},
                 "model_selection_uses_validation":True,"causal_interaction_proved":False,"scientific_novelty_verified":False})

def register(training,validation,test_points,tolerance="0"):
    h=hypotheses(training,validation,tolerance);g=grid(test_points)
    used=set(observations(training,4,4))|set(observations(validation,2,12))
    x0,x1=map(F,h["domain"]["x"]);z0,z1=map(F,h["domain"]["z"])
    if set(g)&used or any(not x0<=x<=x1 or not z0<=z<=z1 for x,z in g):raise ValueError("Fresh points inside fitted rectangle required")
    predictions={}
    for row in h["models"]:
        a,b,c,d=map(F,row["coefficients"])
        predictions[row["family"]]=[str(a+b*x+c*z+d*x*z) for x,z in g]
    tol=F(h["tolerance"])
    discriminating=[r for i,r in enumerate(grid_out(g)) if abs(F(predictions["additive"][i])-F(predictions["bilinear"][i]))>2*tol]
    data={"version":"creator-factorial-v1","training":h["training"],"validation":h["validation"],
          "tolerance":h["tolerance"],"test_points":grid_out(g),"hypotheses_sha256":h["report_sha256"],
          "predictions":predictions,"distinguishing_points":discriminating,
          "experiment_performed":False,"independent_timestamp_verified":False}
    return data|{"commitment_sha256":digest(data)}

def compare(registration,measured):
    if not isinstance(registration,dict):raise ValueError("Invalid registration")
    try:r=register(registration["training"],registration["validation"],registration["test_points"],registration["tolerance"])
    except (KeyError,TypeError) as exc:raise ValueError("Invalid registration") from exc
    if r!=registration:raise ValueError("Registration fingerprint mismatch")
    obs=observations(measured,2,12);g=grid(r["test_points"]);tol=F(r["tolerance"])
    if set(obs)!=set(g):raise ValueError("Complete registered measurements required")
    results=[]
    for name,predictions in sorted(r["predictions"].items()):
        errors=[obs[k]-F(p) for k,p in zip(g,predictions)]
        results.append({"family":name,"residuals":list(map(str,errors)),"mse":str(sum(e*e for e in errors)/len(errors)),
                        "status":"not_refuted" if all(abs(e)<=tol for e in errors) else "fails_tolerance"})
    return seal({"registration_sha256":r["commitment_sha256"],"observations":points_out(obs),"comparisons":results,
                 "observation_provenance_verified":False,"physical_validation":False,"scientific_claim_verified":False})

def reproduce(registration,measured,expected_sha256):
    report=compare(registration,measured)
    if report["report_sha256"]!=expected_sha256:raise ValueError("Comparison fingerprint mismatch")
    return seal({"comparison_sha256":expected_sha256,"same_implementation_reproduced":True,
                 "independent_reproduction":False,"physical_validation":False})

def enclosure(dimensions,min_volume,max_dimension,material_cost_per_m2,surface_budget,cost_budget):
    """Ideal closed rectangular enclosure, internal dimensions in metres, zero wall thickness."""
    if not isinstance(dimensions,list) or not 1<=len(dimensions)<=12:raise ValueError("Expected 1–12 discrete dimensions")
    sizes=sorted(map(num,dimensions));V,D,C,S,B=map(num,(min_volume,max_dimension,material_cost_per_m2,surface_budget,cost_budget))
    if len(set(sizes))!=len(sizes) or min(sizes)<=0 or min(V,D,S)<=0 or min(C,B)<0:raise ValueError("Invalid design bounds")
    rows=[]
    for x,y,z in combinations_with_replacement(sizes,3):
        volume=x*y*z;surface=2*(x*y+x*z+y*z);cost=C*surface
        if volume!=z*(x*y) or surface!=2*x*y+2*z*(x+y):raise RuntimeError("Geometry verification failed")
        if volume>=V and z<=D and surface<=S and cost<=B:
            rows.append({"dimensions_m":list(map(str,(x,y,z))),"volume_m3":str(volume),"surface_m2":str(surface),"cost":str(cost)})
    def metric(r):return (F(r["surface_m2"]),F(r["cost"]),-F(r["volume_m3"]))
    front=[r for r in rows if not any(all(a<=b for a,b in zip(metric(s),metric(r))) and any(a<b for a,b in zip(metric(s),metric(r))) for s in rows)]
    front.sort(key=lambda r:(metric(r),tuple(map(F,r["dimensions_m"]))))
    n=len(sizes)
    return seal({"inputs":{"dimensions":list(map(str,sizes)),"min_volume":str(V),"max_dimension":str(D),"material_cost_per_m2":str(C),"surface_budget":str(S),"cost_budget":str(B)},
                 "enumerated_candidates":n*(n+1)*(n+2)//6,"feasible_count":len(rows),"pareto_front":front,
                 "selected":front[0] if front else None,"objective":"minimum_surface_then_cost_then_maximum_volume",
                 "finite_grid_optimal":True,"assumptions":["Closed ideal rectangular box","Zero wall thickness","Uniform material cost per surface area","No waste or manufacturing losses"],
                 "manufacturing_validated":False,"structural_safety_certified":False,"novelty_verified":False})
