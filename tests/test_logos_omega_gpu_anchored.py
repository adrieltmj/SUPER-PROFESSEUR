from collections import Counter
import pytest
from super_professeur.logos_omega_gpu_anchored import anchored_selection,supervised_kl
from super_professeur.logos_omega_foundation import DOMAINS,digest,parse
from super_professeur.logos_omega_data import protected_keys,recompute
from super_professeur.logos_omega_rescore import tolerant

def test_final_recipe_unique_balanced_and_protected():
    s=anchored_selection();rows=s["rows"]
    assert len(rows)==144
    assert len({r["canonical_problem_id"] for r in rows})==144
    assert not ({r["canonical_problem_id"] for r in rows}&protected_keys())
    assert s["curriculum_sha256"]==digest(rows)==anchored_selection()["curriculum_sha256"]
    assert Counter(r["supervision_mode"] for r in rows)=={"exact":72,"worked":72}
    assert set(Counter((r["topic"],r["language"],r["level"],r["supervision_mode"]) for r in rows).values())=={2}
    for i in range(0,144,6):
        assert {r["topic"] for r in rows[i:i+6]}==set(DOMAINS)
    assert all(tolerant(r["chosen"],r["topic"])==parse(recompute(r),r["topic"]) for r in rows)
    assert not s["reserved_used_for_selection"] and not s["audit_used_for_selection"]

def test_frozen_teacher_kl_masks_unsupervised_and_preserves_gradient():
    torch=pytest.importorskip("torch")
    torch.manual_seed(1)
    teacher=torch.randn(1,4,8,requires_grad=True)
    student=teacher.detach().clone().requires_grad_(True)
    labels=torch.tensor([[-100,-100,2,3]])
    assert abs(float(supervised_kl(student,teacher,labels)))<1e-6
    with torch.no_grad():student[0,1,0]+=2
    kl=supervised_kl(student,teacher,labels)
    assert float(kl)>0
    kl.backward()
    assert teacher.grad is None
    assert torch.count_nonzero(student.grad[:,0,:])==0
    assert torch.count_nonzero(student.grad[:,-1,:])==0
    assert torch.count_nonzero(student.grad[:,1,:])>0
    with pytest.raises(ValueError):supervised_kl(student,teacher,torch.full_like(labels,-100))
