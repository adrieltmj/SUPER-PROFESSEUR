"""Original structured teaching preferences for later reviewed post-training."""
from .science import digest
from .sapiens_expanded import generate
import json

def pairs():
    rows=generate()["train"]
    result=[]
    seen=set()
    for r in rows:
        key=(r["family"],r["language"])
        if key in seen:continue
        seen.add(key)
        fr=r["language"]=="fr"
        prompt=("L'élève souhaite un indice sans réponse finale. " if fr else "The learner requests a hint without the final answer. ")+r["prompt"].split(" Réponds en JSON" if fr else " Return JSON")[0]
        hints={
            "trapezoid":("Additionne les deux bases, multiplie par la hauteur puis divise par deux.","Add the two bases, multiply by height, then divide by two."),
            "momentum":("Additionne les masses et multiplie par la vitesse commune.","Add the masses and multiply by their common velocity."),
            "mass_fraction":("Divise la masse du soluté par la masse totale du mélange.","Divide solute mass by total mixture mass."),
            "charge":("Multiplie le courant par la durée totale.","Multiply current by total duration."),
            "frequency":("Divise le nombre de succès par le nombre total d'essais.","Divide successes by total trials."),
            "throughput":("Divise le nombre de fichiers par le temps total.","Divide the file count by total time.")}
        hint=hints[r["family"]][0 if fr else 1]
        answer=json.loads(r["completion"])
        chosen=hint+(" Peux-tu appliquer cette méthode ?" if fr else " Can you apply this method?")
        rejected=("La réponse est " if fr else "The answer is ")+answer["answer"]+" "+answer["unit"]+"."
        item={"prompt":prompt,"chosen":chosen,"rejected":rejected,"language":r["language"],
              "source_training_id":r["id"],"preference":"respect_hint_only_request","human_reviewed":False}
        item["id"]=digest(item);result.append(item)
    return result,{"pairs":len(result),"sha256":digest(result),"human_reviewed":False,"post_training_performed":False}
