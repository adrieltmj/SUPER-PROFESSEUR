"""Opt-in bibliographic lookup, metadata only; no learning or automatic ingestion."""
import os
from threading import Lock
from time import monotonic
from . import crossref
from .science import digest, Publication
from .professor_workspace_documents import clean

class NetworkDisabled(Exception):
    pass

class SearchBusy(Exception):
    pass

class Bibliography:
    def __init__(self):
        self._lock=Lock()
        self._next=0.0

    @staticmethod
    def enabled():
        return os.environ.get("SP_WORKSPACE_RESEARCH_NETWORK")=="1"

    def search(self,query,rows,consent):
        if consent is not True or not self.enabled():
            raise NetworkDisabled("Explicit operator and request authorization required")
        q=clean(query,300,True,True)
        if type(rows) is not int or not 1<=rows<=20:raise ValueError("Invalid row limit")
        if not self._lock.acquire(blocking=False):raise SearchBusy("Search already running")
        try:
            if monotonic()<self._next:raise SearchBusy("Search cooldown")
            publications=crossref.acquire(q,rows)
            if not isinstance(publications,list) or len(publications)>rows:
                raise crossref.AcquisitionError("Invalid publication batch")
            records=[];seen=set()
            for p in publications:
                if not isinstance(p,Publication) or p.doi in seen:continue
                try:
                    title=clean(p.title,500,True,True)
                    kind=clean(p.kind,80,True,True)
                    # Reject controls and malformed Unicode before serializing any metadata.
                    clean(p.doi,310,True,True)
                    data=Publication(p.doi,title,p.year,kind).record()
                except (ValueError,TypeError,UnicodeError):
                    continue
                records.append({**data,"sha256":digest(data)})
                seen.add(p.doi)
            return {"provider":"crossref","records":records,"count":len(records),
                    "metadata_only":True,"scientific_claim_verified":False,
                    "full_text_retrieved":False,"retraction_checked":False,
                    "training_authorized":False,"stored":False}
        finally:
            self._next=monotonic()+2.0
            self._lock.release()
