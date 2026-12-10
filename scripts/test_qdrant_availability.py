import subprocess,time,json
from pathlib import Path
import httpx
base='http://127.0.0.1:6339'
collection='insurance_512_10'
compose=['docker','compose','-f','docker-compose.yml','-f','docker-compose.cluster.yml']
def post(path,body):
    r=httpx.post(base+path,json=body,timeout=20);r.raise_for_status();return r.json()['result']
vector=post(f'/collections/{collection}/points/scroll',{'limit':1,'with_vector':True})['points'][0]['vector']
def trial(label):
    for n in range(10):
        start=time.perf_counter();r={'phase':label,'trial':n}
        try:
            hits=post(f'/collections/{collection}/points/query',{'query':vector,'limit':5})['points']
            count=post(f'/collections/{collection}/points/count',{'exact':True})['count']
            r.update(success=bool(hits) and count==98,count=count,hits=len(hits))
        except Exception as ex:r.update(success=False,error=type(ex).__name__)
        r['seconds']=time.perf_counter()-start;results.append(r)
results=[]
trial('baseline')
try:
    subprocess.run(compose+['stop','qdrant-node-1'],check=True)
    time.sleep(15);trial('node_failure')
finally:
    subprocess.run(compose+['start','qdrant-node-1'],check=True)
    time.sleep(20);trial('recovery')
    Path('results/qdrant_availability.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
