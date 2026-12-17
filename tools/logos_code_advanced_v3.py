"""Original advanced coding references. Only execute bundled trusted code."""
import copy
import hashlib
import json

# name, split, contract, implementation, input/output cases
TASKS = [
('graph', 'train', 'Return the lexicographically smallest topological ordering of nodes 0..n-1, or None for a cycle. Edges are directed pairs.', '''def solve(n, edges):
    import heapq
    adj=[set() for _ in range(n)]; degree=[0]*n
    for a,b in edges:
        if b not in adj[a]: adj[a].add(b); degree[b]+=1
    q=[i for i,d in enumerate(degree) if d==0]; heapq.heapify(q); out=[]
    while q:
        a=heapq.heappop(q); out.append(a)
        for b in adj[a]:
            degree[b]-=1
            if degree[b]==0: heapq.heappush(q,b)
    return out if len(out)==n else None''', [([4,[[0,2],[1,2],[0,2]]],[0,1,2,3]),([2,[[0,1],[1,0]]],None),([0,[]],[])]),
('shortest_path','train','Return distances from source in a directed graph with nonnegative edge weights. Unreachable vertices are None.', '''def solve(n, edges, source):
    import heapq
    adj=[[] for _ in range(n)]
    for a,b,w in edges: adj[a].append((b,w))
    d=[None]*n; d[source]=0; q=[(0,source)]
    while q:
        cost,a=heapq.heappop(q)
        if cost!=d[a]: continue
        for b,w in adj[a]:
            v=cost+w
            if d[b] is None or v<d[b]: d[b]=v; heapq.heappush(q,(v,b))
    return d''', [([4,[[0,1,8],[0,2,2],[2,1,1]],0],[0,3,2,None]),([2,[[0,1,0]],0],[0,0]),([1,[],0],[0])]),
('numeric','train','Accurately sum finite floating point values, including cancellation; use the standard library.', '''def solve(values):
    import math
    return math.fsum(values)''', [([[1e16,1,-1e16]],1.0),([[]],0.0),([[0.5,0.25]],0.75)]),
('finance_decimal','train','Sum decimal strings exactly and round the final total to cents using half-even. Return a string with two decimal places.', '''def solve(values):
    from decimal import Decimal, ROUND_HALF_EVEN
    return str(sum(map(Decimal,values),Decimal(0)).quantize(Decimal('0.01'),rounding=ROUND_HALF_EVEN))''', [([['0.1','0.2']],'0.30'),([['1.005']],'1.00'),([['1.015']],'1.02'),([[]],'0.00')]),
('api_contract','train','Validate JSON-like user input: exactly name and age, nonblank string name, integer age 0..130 excluding bool. Return normalized name/age or None.', '''def solve(data):
    if not isinstance(data,dict) or set(data)!={'name','age'}: return None
    n,a=data['name'],data['age']
    if not isinstance(n,str) or not n.strip() or type(a) is not int or not 0<=a<=130: return None
    return {'name':n.strip(),'age':a}''', [([{'name':' Ada ','age':20}],{'name':'Ada','age':20}),([{'name':'X','age':True}],None),([{'name':' ','age':0}],None),([[]],None)]),
('sql_safe','train','Given strings and a lookup key, store values in SQLite memory and return matching values in insertion order. Use bound parameters for all input.', '''def solve(values,key):
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('CREATE TABLE item(value TEXT)')
        db.executemany('INSERT INTO item VALUES (?)',[(v,) for v in values])
        return [r[0] for r in db.execute('SELECT value FROM item WHERE value=? ORDER BY rowid',(key,))]''', [([['a','b','a'],'a'],['a','a']),([['a',"x' OR 1=1 --"],"x' OR 1=1 --"],["x' OR 1=1 --"]),([[],'a'],[])]),
('stream_json','train','Count valid JSON object lines containing an integer field x (not bool), and sum those x values. Ignore malformed lines. Return [count,total].', '''def solve(lines):
    import json
    n=s=0
    for line in lines:
        try: obj=json.loads(line)
        except (ValueError,TypeError): continue
        if isinstance(obj,dict) and type(obj.get('x')) is int: n+=1; s+=obj['x']
    return [n,s]''', [([['{"x":2}','bad','{"x":true}','{"x":-3}']],[2,-1]),([[]],[0,0]),([['[]','{"x":2.0}']],[0,0])]),
('retry','train','Simulate bounded retry from a sequence of outcomes: retry only transient, return ok or permanent immediately, otherwise exhausted. Return [status, attempts].', '''def solve(outcomes, limit):
    for i,status in enumerate(outcomes[:limit],1):
        if status in ('ok','permanent'): return [status,i]
        if status!='transient': raise ValueError('unknown status')
    return ['exhausted',min(len(outcomes),limit)]''', [([['transient','ok'],3],['ok',2]),([['permanent','ok'],3],['permanent',1]),([['transient','ok'],1],['exhausted',1]),([[],0],['exhausted',0])]),
('cache','train','Simulate an LRU cache with positive capacity and operations [get,key] or [put,key,value]. Return get results; absent is None. Access updates recency.', '''def solve(capacity,ops):
    from collections import OrderedDict
    cache=OrderedDict(); out=[]
    for op,k,*args in ops:
        if op=='get':
            out.append(cache.get(k))
            if k in cache: cache.move_to_end(k)
        else:
            cache[k]=args[0]; cache.move_to_end(k)
            if len(cache)>capacity: cache.popitem(last=False)
    return out''', [([2,[['put','a',1],['put','b',2],['get','a'],['put','c',3],['get','b'],['get','a']]],[1,None,1]),([1,[['get','x'],['put','x',0],['get','x']]],[None,0])]),
('threading','train','Start workers threads; each increments a shared counter iterations times. Protect updates with a lock; join all threads and return final count.', '''def solve(workers,iterations):
    from threading import Thread,Lock
    lock=Lock(); count=0
    def work():
        nonlocal count
        for _ in range(iterations):
            with lock: count+=1
    ts=[Thread(target=work) for _ in range(workers)]
    for t in ts: t.start()
    for t in ts: t.join()
    return count''', [([5,100],500),([0,10],0),([3,0],0)]),
('regression','train','Fix binary search for the first index of target in sorted integers: buggy code returns any equal index. Return -1 if absent, O(log n).', '''def solve(values,target):
    lo,hi=0,len(values)
    while lo<hi:
        mid=(lo+hi)//2
        if values[mid]<target: lo=mid+1
        else: hi=mid
    return lo if lo<len(values) and values[lo]==target else -1''', [([[1,2,2,2,3],2],1),([[],1],-1),([[1,3],2],-1),([[1],1],0)]),
('migration','train','Port JavaScript behavior `xs.filter(x => x > 0).map(x => x*x)` to Python for integer inputs. Preserve order and leave input unchanged.', '''def solve(xs):
    return [x*x for x in xs if x>0]''', [([[-2,3,0,2]],[9,4]),([[]],[]),([[1,1]],[1,1])]),
('transaction','validation','Apply a batch of account transfers atomically. Unknown accounts, negative amounts or insufficient funds reject the whole batch. Return a new dictionary or None.', '''def solve(balances, transfers):
    out=balances.copy()
    for a,b,n in transfers:
        if a not in out or b not in out or type(n) is not int or n<0 or out[a]<n: return None
        out[a]-=n; out[b]+=n
    return out''', [([{'a':5,'b':1},[['a','b',3]]],{'a':2,'b':4}),([{'a':5,'b':1},[['a','b',3],['a','b',3]]],None),([{'a':1},[['a','a',1]]],{'a':1})]),
('pagination','validation','Merge pages of records with integer id, keeping the first record per id and preserving arrival order. Do not mutate input.', '''def solve(pages):
    out=[]; seen=set()
    for page in pages:
        for item in page:
            if item['id'] not in seen: out.append(item.copy()); seen.add(item['id'])
    return out''', [([[[{'id':1,'v':'x'}],[{'id':1,'v':'y'},{'id':2}]]],[{'id':1,'v':'x'},{'id':2}]),([[]],[])]),
('matrix','validation','Multiply rectangular matrices with compatible shapes; inputs are nonempty, dimensions positive. Return new nested lists.', '''def solve(a,b):
    return [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]''', [([[[1,2]],[[3],[4]]],[[11]]),([[[1,0],[0,1]],[[2,3],[4,5]]],[[2,3],[4,5]])]),
('interval_schedule','holdout','Select maximum number of nonoverlapping half-open intervals [start,end) with start < end. Return the count.', '''def solve(intervals):
    end=None; count=0
    for a,b in sorted(intervals,key=lambda x:x[1]):
        if end is None or a>=end: count+=1; end=b
    return count''', [([[[0,5],[1,2],[2,3],[3,4]]],3),([[]],0),([[[-3,-1],[-1,1]]],2)]),
('dependency_resolution','holdout','Return sorted transitive dependencies of a package, excluding the package itself. Handle cycles and unknown packages.', '''def solve(graph, root):
    seen={root}; stack=[root]
    while stack:
        for nxt in graph.get(stack.pop(),[]):
            if nxt not in seen: seen.add(nxt); stack.append(nxt)
    return sorted(seen-{root})''', [([{'a':['b'],'b':['c'],'c':['a']},'a'],['b','c']),([{},'a'],[]),([{'a':['a']},'a'],[])]),
('idempotency','holdout','Sum event amounts exactly once per event id; reject duplicate ids with conflicting amounts by returning None.', '''def solve(events):
    seen={}
    for k,v in events:
        if k in seen and seen[k]!=v: return None
        seen[k]=v
    return sum(seen.values())''', [([[[1,3],[1,3],[2,-2]]],1),([[[1,3],[1,4]]],None),([[]],0)])]

def generate():
    rows=[]
    for family,split,contract,answer,cases in TASKS:
        prompt='Python 3: implement solve with the following contract. '+contract
        ns={}; exec(compile(answer,'<trusted-reference>','exec'),ns)
        for args,expected in cases:
            values=copy.deepcopy(args)
            assert ns['solve'](*values)==expected and values==args, family
        rows.append(dict(id=hashlib.sha256(prompt.encode()).hexdigest(),family=family,split=split,language='python',prompt=prompt,answer=answer,cases=cases))
    assert len({r['family'] for r in rows})==len(rows)
    return rows

if __name__=='__main__':
    rows=generate(); print(json.dumps({'rows':len(rows),'cases':sum(len(r['cases']) for r in rows),'splits':{s:sum(r['split']==s for r in rows) for s in ('train','validation','holdout')}}))
