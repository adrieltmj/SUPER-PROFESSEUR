"""Bounded structured-claim consistency checks, not free-text fact verification."""
from dataclasses import dataclass
from fractions import Fraction
import re
from .knowledge import SEEDS
from .knowledge_bridges import eligible_documents

UNITS={
    "1":("ratio",Fraction(1)), "%":("ratio",Fraction(1,100)),
    "m":("length",Fraction(1)), "cm":("length",Fraction(1,100)),
    "mm":("length",Fraction(1,1000)),
    "s":("duration",Fraction(1)), "min":("duration",Fraction(60)),
    "kg":("mass",Fraction(1)), "g":("mass",Fraction(1,1000)),
}
KEY=re.compile(r"[a-z][a-z0-9_-]{0,79}")
NUMBER=re.compile(r"[+-]?(?:[0-9]{1,12}(?:\.[0-9]{1,12})?|[0-9]{1,12}/[0-9]{1,12})")
def number(value):
    if not isinstance(value,str) or not NUMBER.fullmatch(value):
        raise ValueError("Expected bounded exact decimal or fraction")
    try:return Fraction(value)
    except ZeroDivisionError as exc:raise ValueError("Zero denominator") from exc

@dataclass(frozen=True)
class QuantityClaim:
    subject: str
    quantity: str
    context: str
    low: str
    high: str
    unit: str
    def __post_init__(self):
        for key in (self.subject,self.quantity,self.context):
            if not isinstance(key,str) or not KEY.fullmatch(key):
                raise ValueError("Explicit controlled identifiers required")
        if self.unit not in UNITS:
            raise ValueError("Unsupported unit")
        if number(self.low)>number(self.high):
            raise ValueError("Reversed interval")
    @property
    def dimension(self):
        return UNITS[self.unit][0]
    def interval(self):
        factor=UNITS[self.unit][1]
        return number(self.low)*factor,number(self.high)*factor

def compare(left,right):
    if not isinstance(left,QuantityClaim) or not isinstance(right,QuantityClaim):
        raise ValueError("Structured quantity claims required")
    result={"status":"not_comparable","reason":"different_subject_quantity_or_context",
            "scientific_truth_verified":False,"independently_validated":False}
    if (left.subject,left.quantity,left.context)!=(right.subject,right.quantity,right.context):
        return result
    if left.dimension!=right.dimension:
        result["reason"]="incompatible_units"
        return result
    a,b=left.interval(),right.interval()
    result["normalized_intervals"]=[[str(x) for x in a],[str(x) for x in b]]
    result["dimension"]=left.dimension
    if a[1]<b[0] or b[1]<a[0]:
        result.update(status="structured_conflict",reason="disjoint_intervals")
    elif a==b:
        result.update(status="equivalent",reason="identical_normalized_intervals")
    else:
        result.update(status="compatible",reason="overlapping_intervals")
    return result

# These are manually encoded worked examples, not automatically extracted facts.
# Scope IDs are deliberately exact: no inference that different contexts are equivalent.
EXAMPLES=(
    ("geometric-series-example","math-geometric-series",QuantityClaim("geometric-series","sum","a-1-r-half","2","2","1")),
    ("classifier-precision-example","ai-precision-recall",QuantityClaim("classifier","precision","tp-8-fp-2-fn-4","4/5","4/5","1")),
    ("classifier-recall-example","ai-precision-recall",QuantityClaim("classifier","recall","tp-8-fp-2-fn-4","2/3","2/3","1")),
    ("bayes-example","stats-bayes",QuantityClaim("bayes-event-a","conditional-probability","pa-02-pbga-05-pb-025","2/5","2/5","1")),
    ("transformer-example","elecgen-transformer",QuantityClaim("ideal-transformer","secondary-primary-voltage-ratio","primary-200-secondary-100","1/2","1/2","1")),
    ("strain-example","eng-strain",QuantityClaim("elongated-object","longitudinal-strain","length-1m-extension-1mm","1/1000","1/1000","1")),
)
EXPECTED={d.id:d.digest for d in SEEDS}
EXAMPLE_MAP={ident:(source,claim) for ident,source,claim in EXAMPLES}
def check_example(docs,example_id,proposal):
    if example_id not in EXAMPLE_MAP:
        raise LookupError("Example unavailable")
    ident,reference=EXAMPLE_MAP[example_id]
    current=eligible_documents(docs)
    if ident not in current or current[ident].digest!=EXPECTED[ident]:
        return {"status":"reference_unavailable","scientific_truth_verified":False,"independently_validated":False}
    result=compare(reference,proposal)
    result["reference"]=current[ident].public()
    result["scope"]="manual_numeric_example_not_general_fact_check"
    return result
