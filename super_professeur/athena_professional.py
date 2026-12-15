"""Reproducible educational design exercises and structured alternative comparison."""
from fractions import Fraction as F
from .cosmos_compute import number
from .cosmos_design import solid,drawing
from .science import digest

def design_workshop(length,width,height,density):
    result=solid(length,width,height,density)
    views=drawing(length,width,height)
    data={"title":"Concevoir et documenter une pièce rectangulaire",
          "objectives":["Calculer un volume","Convertir les unités","Établir trois vues","Vérifier la masse théorique"],
          "workflow":[{"step":1,"task":"Définir les dimensions en millimètres."},
                      {"step":2,"task":"Calculer longueur × largeur × hauteur."},
                      {"step":3,"task":"Convertir le volume en mètres cubes avant de multiplier par la masse volumique."},
                      {"step":4,"task":"Tracer les trois vues orthographiques à une échelle commune."},
                      {"step":5,"task":"Comparer ses résultats au dossier de contrôle."}],
          "reference":result,"drawing":views,"scope":"educational_rectangular_part",
          "professional_qualification_certified":False,"manufacturing_certified":False}
    return data|{"report_sha256":digest(data)}

def alternatives(target_volume_mm3,max_length_mm,max_width_mm,max_height_mm,candidates):
    volume,L,W,H=map(number,(target_volume_mm3,max_length_mm,max_width_mm,max_height_mm))
    if min(volume,L,W,H)<=0 or not isinstance(candidates,list) or not 2<=len(candidates)<=12:
        raise ValueError("Invalid design constraints")
    rows=[];seen=set()
    for item in candidates:
        if not isinstance(item,dict) or set(item)!={"length","width","height"}:raise ValueError("Invalid candidate")
        l,w,h=map(number,(item["length"],item["width"],item["height"]))
        if min(l,w,h)<=0:raise ValueError("Positive dimensions required")
        key=(l,w,h)
        if key in seen:raise ValueError("Duplicate design")
        seen.add(key)
        actual=l*w*h;surface=2*(l*w+l*h+w*h)
        failed=[]
        if actual!=volume:failed.append("volume")
        if l>L or w>W or h>H:failed.append("envelope")
        rows.append({"dimensions_mm":list(map(str,key)),"volume_mm3":str(actual),"surface_mm2":str(surface),
                     "feasible":not failed,"failed_constraints":failed})
    valid=sorted((r for r in rows if r["feasible"]),key=lambda r:(F(r["surface_mm2"]),r["dimensions_mm"]))
    data={"alternatives":rows,"best_submitted_candidate":valid[0] if valid else None,
          "reflection_questions":["Quelles contraintes éliminent certaines solutions ?",
                                  "Pourquoi deux volumes égaux peuvent-ils avoir des surfaces différentes ?",
                                  "Quelles propriétés physiques manquent pour décider d'une fabrication ?"],
          "objective":"minimize_surface_among_submitted_feasible_candidates",
          "global_design_optimum_proved":False,"creativity_measured":False,"industrial_certification":False}
    return data|{"report_sha256":digest(data)}
