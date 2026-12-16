"""Process-local cache for deterministic V4 corpus builders.

Store only private snapshots; callers always receive independent deep copies.
No disk cache, model state, or untrusted caller input is retained.
"""
from copy import deepcopy
from functools import lru_cache, wraps
from .sapiens_curriculum import generate as _v1
from .sapiens_curriculum_v2 import generate as _v2
from .sapiens_curriculum_v3 import generate as _v3
from .sapiens_v3_evaluation import suites as _suites
from .sapiens_multidisciplinary import generate as _direct_eval
from .sapiens_multidisciplinary_training import direct_rows as _direct_rows

def canonical(builder):
    @lru_cache(maxsize=1)
    def snapshot():
        return deepcopy(builder())
    @wraps(builder)
    def copy_out():
        return deepcopy(snapshot())
    return copy_out

v1=canonical(_v1)
v2=canonical(_v2)
v3=canonical(_v3)
suites=canonical(_suites)
direct_eval=canonical(_direct_eval)
direct_rows=canonical(_direct_rows)
