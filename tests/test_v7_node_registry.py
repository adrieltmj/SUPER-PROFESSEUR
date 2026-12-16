import concurrent.futures
import pytest
from super_professeur.sapiens_v7_node_registry import NodeRegistry, NodeUnavailable, MIB


def registry():
    now = [0]
    r = NodeRegistry(['a','b'], clock=lambda:now[0])
    r.observe('a',['cpu','cuda'],2,2048*MIB)
    r.observe('b',['cpu'],1,1024*MIB)
    return r, now


def test_allowlist_and_authorization():
    r,_=registry()
    with pytest.raises(NodeUnavailable):r.observe('c',['cpu'],1,MIB)
    with pytest.raises(NodeUnavailable):r.reserve('cpu',MIB)
    assert r.status()['reservations']==0
    assert not r.status()['remote_execution_authorized']


def test_placement_and_capacity():
    r,_=registry()
    a=r.reserve('cuda',1024*MIB,authorized=True)
    b=r.reserve('cpu',1024*MIB,authorized=True)
    c=r.reserve('cuda',1024*MIB,authorized=True)
    assert (a.node,b.node,c.node)==('a','b','a')
    with pytest.raises(NodeUnavailable):r.reserve('cpu',MIB,authorized=True)
    r.release(a.token,stopped=True)
    assert r.reserve('cuda',MIB,authorized=True).node=='a'


def test_expiry_quarantines_until_confirmation():
    r,now=registry()
    a=r.reserve('cuda',MIB,authorized=True,seconds=5)
    now[0]=6
    r.observe('a',['cuda'],2,2048*MIB)
    assert r.status()['expired_unconfirmed']==1
    with pytest.raises(NodeUnavailable):r.reserve('cuda',MIB,authorized=True)
    with pytest.raises(NodeUnavailable):r.release(a.token)
    r.release(a.token,stopped=True)
    assert r.reserve('cuda',MIB,authorized=True).node=='a'


def test_stale_and_capacity_shrink():
    r,now=registry();now[0]=16
    with pytest.raises(NodeUnavailable):r.reserve('cpu',MIB,authorized=True)
    r.observe('a',['cpu'],2,2048*MIB)
    a=r.reserve('cpu',1024*MIB,authorized=True)
    r.observe('a',['cpu'],1,512*MIB)
    with pytest.raises(NodeUnavailable):r.reserve('cpu',MIB,authorized=True)
    assert r.status()['reservations']==1
    r.release(a.token,stopped=True)
    assert r.reserve('cpu',MIB,authorized=True).node=='a'


def test_invalid_and_duplicate_release():
    r,_=registry()
    for args in (['a',['cpu','cpu'],1,MIB],['a',['x'],1,MIB],['a',['cpu'],True,MIB],['a',['cpu'],1,-1]):
        with pytest.raises(ValueError):r.observe(*args)
    for ram in (True,0,2**51):
        with pytest.raises(ValueError):r.reserve('cpu',ram,authorized=True)
    a=r.reserve('cpu',MIB,authorized=True);r.release(a.token,stopped=True)
    with pytest.raises(NodeUnavailable):r.release(a.token,stopped=True)


def test_concurrent_reservation_cannot_oversubscribe():
    r,_=registry()
    def attempt(_):
        try:return r.reserve('cpu',1024*MIB,authorized=True)
        except NodeUnavailable:return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        values=list(pool.map(attempt,range(20)))
    leases=[x for x in values if x is not None]
    assert len(leases)==3 and len({x.token for x in leases})==3
    assert r.status()['reservations']==3
