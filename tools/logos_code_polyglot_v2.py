"""Original multilingual curriculum; execute only bundled trusted references."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

# Each family uses a distinct operation; the held-out family never enters SFT.
FAMILIES = {
    'positive_sum': ('train', 'sum strictly positive integers', [([],0),([-3,0,2,4],6),([-4,-2],0),([5,5],10)]),
    'negative_count': ('train', 'count strictly negative integers', [([],0),([-3,0,2,-4],2),([0,0],0),([-5,-5],2)]),
    'nonzero_count': ('validation', 'count nonzero integers', [([],0),([-3,0,2,-4],3),([0,0],0),([5,5],2)]),
    'max_prefix': ('holdout', 'return the maximum prefix sum, including the empty prefix', [([],0),([-3,5,-1,7],8),([-4,-2],0),([5,-10,4],5)])
}
# The statements are in the family order above; all examples use small signed integers.
LANG = {
    'javascript': ('main.js', 'let s=0,p=0; for(const v of process.argv.slice(2).map(Number)){ BODY } console.log(s);', ['if(v>0)s+=v;', 'if(v<0)s++;', 'if(v!==0)s++;', 'p+=v;s=Math.max(s,p);'], [], ['node','main.js']),
    'typescript': ('main.ts', 'declare const process: {argv:string[]}; let s:number=0,p:number=0; for(const v of process.argv.slice(2).map(Number)){ BODY } console.log(s);', ['if(v>0)s+=v;', 'if(v<0)s++;', 'if(v!==0)s++;', 'p+=v;s=Math.max(s,p);'], ['tsc','--strict','--target','ES2020','main.ts'], ['node','main.js']),
    'c': ('main.c', '#include <stdio.h>\n#include <stdlib.h>\nint main(int argc,char **argv){long s=0,p=0;for(int i=1;i<argc;i++){long v=strtol(argv[i],0,10); BODY }printf("%ld\\n",s);return 0;}', ['if(v>0)s+=v;', 'if(v<0)s++;', 'if(v!=0)s++;', 'p+=v;if(p>s)s=p;'], ['gcc','-std=c11','-O2','main.c','-o','app'], ['./app']),
    'cpp': ('main.cpp', '#include <iostream>\n#include <string>\nint main(int argc,char **argv){long long s=0,p=0;for(int i=1;i<argc;i++){auto v=std::stoll(argv[i]); BODY }std::cout<<s<<"\\n";}', ['if(v>0)s+=v;', 'if(v<0)s++;', 'if(v!=0)s++;', 'p+=v;if(p>s)s=p;'], ['g++','-std=c++17','-O2','main.cpp','-o','app'], ['./app']),
    'go': ('main.go', 'package main\nimport ("fmt";"os";"strconv")\nfunc main(){s,p:=0,0;_ = p;for _,a:=range os.Args[1:]{v,e:=strconv.Atoi(a);if e!=nil{panic(e)}; BODY };fmt.Println(s)}', ['if v>0{s+=v}', 'if v<0{s++}', 'if v!=0{s++}', 'p+=v;if p>s{s=p}'], ['go','build','-o','app','main.go'], ['./app']),
    'java': ('Main.java', 'public class Main {public static void main(String[] args){long s=0,p=0;for(String a:args){long v=Long.parseLong(a); BODY }System.out.println(s);}}', ['if(v>0)s+=v;', 'if(v<0)s++;', 'if(v!=0)s++;', 'p+=v;s=Math.max(s,p);'], ['javac','Main.java'], ['java','Main']),
    'kotlin': ('Main.kt', 'fun main(args:Array<String>){var s=0L;var p=0L;for(a in args){val v=a.toLong(); BODY };println(s)}', ['if(v>0)s+=v', 'if(v<0)s++', 'if(v!=0L)s++', 'p+=v;s=maxOf(s,p)'], ['kotlinc','Main.kt','-include-runtime','-d','app.jar'], ['java','-jar','app.jar']),
    'bash': ('main.sh', 's=0; p=0; for v in "$@"; do BODY; done; printf "%s\\n" "$s"', ['if ((v>0)); then s=$((s+v)); fi', 'if ((v<0)); then s=$((s+1)); fi', 'if ((v!=0)); then s=$((s+1)); fi', 'p=$((p+v)); if ((p>s)); then s=$p; fi'], [], ['bash','main.sh']),
    'rust': ('main.rs', 'fn main(){let(mut s,mut p)=(0i64,0i64);for a in std::env::args().skip(1){let v:i64=a.parse().unwrap(); BODY }println!("{}",s);}', ['if v>0{s+=v;}', 'if v<0{s+=1;}', 'if v!=0{s+=1;}', 'p+=v;s=s.max(p);'], ['rustc','main.rs','-o','app'], ['./app'])
}

def generate():
    rows=[]
    for language,(filename,template,bodies,build,run) in LANG.items():
        for i,(family,(split,description,cases)) in enumerate(FAMILIES.items()):
            prompt=f'Write a complete {language} command-line program to {description}. Read signed decimal integers from command-line arguments (possibly empty); print only the integer result. Input magnitudes <= 1000, at most 100 values.'
            rows.append(dict(id=hashlib.sha256(prompt.encode()).hexdigest(),language=language,family=family,split=split,prompt=prompt,answer=template.replace('BODY',bodies[i]),filename=filename,build=build,run=run,cases=cases))
    return rows

def verify_trusted(row):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); (p/row['filename']).write_text(row['answer']+'\n',encoding='utf-8')
        if row['build']:
            subprocess.run(row['build'],cwd=p,check=True,timeout=90,capture_output=True)
        for args,expected in row['cases']:
            proc=subprocess.run(row['run']+list(map(str,args)),cwd=p,check=True,timeout=10,capture_output=True,text=True)
            if proc.stdout.strip()!=str(expected):
                raise ValueError(f"{row['language']}/{row['family']}: {proc.stdout!r} != {expected}")

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('out',type=Path); parser.add_argument('--verify',action='store_true'); a=parser.parse_args()
    rows=generate(); assert len({r['id'] for r in rows})==len(rows)==36
    a.out.mkdir(parents=True,exist_ok=False); status={}
    if a.verify:
        for row in rows:
            lang=row['language']; commands=([row['build'][0]] if row['build'] else [])+([row['run'][0]] if not row['run'][0].startswith('./') else [])
            if any(not shutil.which(x) for x in commands): status[lang]='missing_toolchain'; continue
            verify_trusted(row); status[lang]='passed'
    for split in ('train','validation','holdout'):
        group=[r for r in rows if r['split']==split]; (a.out/(split+'.jsonl')).write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in group),encoding='utf-8')
    print(json.dumps({'counts':{s:sum(r['split']==s for r in rows) for s in ('train','validation','holdout')},'reference_status':status,'scope':'synthetic references only; not model qualification'},sort_keys=True))

if __name__=='__main__': main()
