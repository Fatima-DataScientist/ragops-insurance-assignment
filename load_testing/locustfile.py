import os,random,json
from pathlib import Path
from locust import HttpUser, task, between
questions=json.loads((Path(__file__).resolve().parents[1]/'evaluation/questions.json').read_text())
class RagUser(HttpUser):
    wait_time=between(0.5,1.5)
    @task
    def query(self):
        q=random.choice(questions)
        with self.client.post('/query',json={'question':q['question'],'top_k':5},name='/query',timeout=120,catch_response=True) as r:
            if r.status_code!=200:r.failure(f'HTTP {r.status_code}')
            else:
                try:
                    d=r.json()
                    if 'answer' not in d or d['model'].startswith('SIMULATED')!=(os.getenv('BENCHMARK_MODE','mock')=='mock'):
                        r.failure('Unexpected response or benchmark mode')
                except ValueError:r.failure('Invalid JSON')
