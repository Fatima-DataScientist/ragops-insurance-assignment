"""Run benchmark combinations and always leave the local stack in a known state."""
import argparse,os,subprocess,time,sys,json,threading,traceback
from dotenv import load_dotenv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; os.chdir(ROOT)
load_dotenv(ROOT/'.env')
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['mock','real'],default='mock');p.add_argument('--duration',default='60s');p.add_argument('--replicas',nargs='+',type=int,default=[1,2,4]);p.add_argument('--users',nargs='+',type=int,default=[1,10,25,50,100]);a=p.parse_args()
env=dict(os.environ,GENERATION_MODE=a.mode,BENCHMARK_MODE=a.mode)
compose=['docker','compose','-f','docker-compose.yml','-f','docker-compose.cluster.yml','-f','docker-compose.monitoring.yml']
dest=ROOT/'results'/('load_'+a.mode+'_'+time.strftime('%Y%m%d_%H%M%S'));dest.mkdir(parents=True)
def scale(n, wait=True, check=True, command_env=None):
    command=compose+['up','-d']
    if wait: command+=['--wait','--wait-timeout','300']
    command += ['--scale',f'gateway={n}','--scale',f'embedding={n}','--scale',f'retrieval={n}','--scale',f'generation={n}']
    result=subprocess.run(command,env=command_env or env,check=False)
    if check and result.returncode:
        raise RuntimeError(f'Unable to scale to {n} replicas (docker compose exit {result.returncode})')
    if result.returncode:
        return False
    time.sleep(15)
    return True

def record_failure(error):
    (dest/'benchmark_failure.json').write_text(json.dumps({
        'mode':a.mode, 'duration':a.duration, 'replicas':a.replicas, 'users':a.users,
        'error_type':type(error).__name__, 'error':str(error), 'traceback':traceback.format_exc(),
        'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    },indent=2),encoding='utf-8')

failure=None
try:
    for n in a.replicas:
        scale(n)
        for u in a.users:
            prefix=dest/f'r{n}_u{u}'
            stop=threading.Event()
            def sample():
                with open(str(prefix)+'_resources.jsonl','w') as f:
                    while not stop.is_set():
                        r=subprocess.run(['docker','stats','--no-stream','--format','{{json .}}'],capture_output=True,text=True)
                        for line in r.stdout.splitlines():
                            try:f.write(json.dumps({'timestamp':time.time(),**json.loads(line)})+'\n')
                            except ValueError:pass
                        f.flush();stop.wait(5)
            t=threading.Thread(target=sample,daemon=True);t.start()
            try:
                with open(str(prefix)+'_locust.log','w') as f:
                    subprocess.run([sys.executable,'-m','locust','-f','load_testing/locustfile.py','--headless','-u',str(u),'-r',str(min(u,10)),'-t',a.duration,'--host','http://127.0.0.1:8000','--csv',str(prefix),'--exit-code-on-error','0'],env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
            finally:stop.set();t.join()
except Exception as error:
    failure=error
    record_failure(error)
finally:
    # Do not let a capacity failure hide the original benchmark evidence or leave replicas scaled up.
    restored_env=dict(os.environ,GENERATION_MODE='real' if os.getenv('GROQ_API_KEY') else 'mock')
    restored=scale(1,wait=True,check=False,command_env=restored_env)
    (dest/'benchmark_cleanup.json').write_text(json.dumps({'baseline_restore_succeeded':restored},indent=2),encoding='utf-8')
print(dest)
if failure:
    raise SystemExit(f'Benchmark stopped: {failure}. Evidence and cleanup status were written to {dest}.')
