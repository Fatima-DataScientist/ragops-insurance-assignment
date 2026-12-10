"""Controlled failure experiments, restoring changed replicas/configuration in finally."""
import os,time,json,subprocess
from pathlib import Path
import httpx
C=['docker','compose','-f','docker-compose.yml','-f','docker-compose.cluster.yml','-f','docker-compose.monitoring.yml']
def run(*args,env=None):subprocess.run(C+list(args),check=True,env=env)
def probe(label,expect):
    start=time.perf_counter()
    try:
        r=httpx.post('http://127.0.0.1:8000/query',json={'question':'What is the maximum insured age under domestic travel?'},timeout=120)
        status=r.status_code
    except httpx.HTTPError:status=0
    rows.append({'scenario':label,'status':status,'expected':expect,'passed':status in expect,'seconds':time.perf_counter()-start})
rows=[]
try:
    run('up','-d','--wait','--scale','embedding=2','embedding')
    time.sleep(15)
    probe('two embedding replicas',[200])
    ids=subprocess.check_output(C+['ps','-q','embedding'],text=True).split()
    if len(ids)<2:raise RuntimeError('Need two embedding replicas')
    try:
        subprocess.run(['docker','stop',ids[0]],check=True);time.sleep(20)
        probe('one embedding replica stopped',[200])
    finally:subprocess.run(['docker','start',ids[0]],check=True)
    run('up','-d','--wait','--scale','embedding=1','embedding')
    env=dict(os.environ,SIMULATE_PROVIDER_FAILURE='1')
    try:
        run('up','-d','--no-deps','--force-recreate','generation',env=env);time.sleep(20)
        probe('simulated upstream provider failure',[503,504])
    finally:
        run('up','-d','--no-deps','--force-recreate','generation',env=dict(os.environ,SIMULATE_PROVIDER_FAILURE='0'));time.sleep(20)
        probe('provider recovered',[200])
finally:
    Path('results/fault_tests.json').write_text(json.dumps(rows,indent=2))
