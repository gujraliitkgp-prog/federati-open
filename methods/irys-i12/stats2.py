# Exact counts from the parsed <script id="bb-state"> JSON of each Irys demo blackboard export
import re,sys,glob,json,collections
fs=sorted(glob.glob(sys.argv[1]+'/*.html')); N=0; cb=collections.Counter(); keys=collections.Counter(); ne=collections.Counter(); parsed=0
def nonempty(v): return v not in (None,'',[],{},0) 
for f in fs:
    t=open(f,errors='ignore').read()
    m=re.search(r'<script id="bb-state" type="application/json">(.*?)</script>',t,re.S)
    if not m: continue
    d=json.loads(m.group(1)); parsed+=1
    for e in d.get('entries',[]):
        N+=1; cb[e.get('created_by')]+=1
        for k,v in e.items():
            keys[k]+=1
            if nonempty(v): ne[k]+=1
sub=collections.Counter()
src_any=0
for f in fs:
    t=open(f,errors='ignore').read(); m=re.search(r'<script id="bb-state" type="application/json">(.*?)</script>',t,re.S)
    if not m: continue
    for e in json.loads(m.group(1)).get('entries',[]):
        if any(nonempty(e.get(k)) for k in ('source','document','evidence','section')): src_any+=1
        if isinstance(e.get('source'),dict):
            for k,v in e['source'].items():
                if nonempty(v): sub[k]+=1
print(json.dumps({"files":len(fs),"parsed":parsed,"entries":N,"agent":cb.get('agent',0),"analyst":cb.get('analyst',0),"distinct_created_by":len(cb),
 "keys_present":dict(keys),"keys_nonempty":dict(ne),"entries_with_any_source_field":src_any,"source_subkeys_nonempty":dict(sub),
 "model_keys":[k for k in keys if 'model' in k.lower()],"hash_keys":[k for k in keys if any(x in k.lower() for x in ('hash','signature'))]},indent=1))
