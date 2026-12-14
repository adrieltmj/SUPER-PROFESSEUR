"""Illustrative cell anatomy and exact single-locus Mendelian crosses.

No clinical predictions, real organism sequence analysis or wet-lab protocols.
"""
from collections import Counter
from fractions import Fraction
from copy import deepcopy

ORGANELLES={
 "membrane":("Membrane plasmique","Délimite la cellule et régule les échanges."),
 "nucleus":("Noyau","Contient la majorité de l’ADN de la cellule eucaryote."),
 "mitochondria":("Mitochondries","Participent à la production d’ATP par la respiration cellulaire."),
 "ribosomes":("Ribosomes","Assemblent les protéines à partir des ARN messagers."),
 "golgi":("Appareil de Golgi","Modifie, trie et dirige certaines protéines et certains lipides."),
 "er":("Réticulum endoplasmique","Participe à la synthèse et au transport de molécules."),
 "wall":("Paroi cellulaire","Contribue au soutien mécanique de la cellule végétale."),
 "chloroplast":("Chloroplastes","Assurent la photosynthèse dans les cellules végétales qui en possèdent."),
 "vacuole":("Vacuole centrale","Participe au stockage et au maintien de la turgescence."),
}
def cell(kind):
    if kind not in ("animal","plant"):raise ValueError("Unknown cell model")
    keys=["membrane","nucleus","mitochondria","ribosomes","golgi","er"]
    if kind=="plant":keys+=["wall","chloroplast","vacuole"]
    return {"kind":kind,"organelles":[{"id":key,"name":ORGANELLES[key][0],"role":ORGANELLES[key][1]} for key in keys],
            "schematic":True,"scale_certified":False}

def cross(parent1,parent2):
    allowed=("AA","Aa","aa")
    if parent1 not in allowed or parent2 not in allowed:raise ValueError("Unsupported genotype")
    squares=["".join(sorted((a,b))) for a in parent1 for b in parent2]
    counts=Counter(squares)
    genotypes={k:str(Fraction(counts[k],4)) for k in allowed}
    dominant=Fraction(counts["AA"]+counts["Aa"],4)
    return {"parents":[parent1,parent2],"gametes":[list(parent1),list(parent2)],
            "squares":[squares[:2],squares[2:]],"genotype_probabilities":genotypes,
            "phenotype_probabilities":{"dominant":str(dominant),"recessive":str(1-dominant)},
            "assumptions":"single diploid locus, two alleles, equal segregation, random fertilization, complete dominance",
            "clinical_prediction":False}

MITOSIS=[
 ("Prophase","Les chromosomes se condensent ; le fuseau commence à se former."),
 ("Prométaphase","L’enveloppe nucléaire se désassemble dans ce modèle ; les microtubules s’attachent aux chromosomes."),
 ("Métaphase","Les chromosomes se placent près du plan équatorial."),
 ("Anaphase","Les chromatides sœurs se séparent vers les pôles opposés."),
 ("Télophase","De nouvelles enveloppes nucléaires se reforment."),
 ("Cytocinèse","Le cytoplasme se divise ; deux cellules filles sont représentées."),
]
DNA_EXAMPLE="ATGCATGCTAAC"
def reference():
    return {"mitosis":[{"name":n,"description":d} for n,d in MITOSIS],
            "dna":{"strand":DNA_EXAMPLE,"complement":DNA_EXAMPLE.translate(str.maketrans("ATGC","TACG")),
                   "orientation":["5′ → 3′","3′ → 5′"],"schematic":True,
                   "biological_function_known":False},
            "microscopy":"schematic zoom only; no optical specimen or calibrated scale"}
