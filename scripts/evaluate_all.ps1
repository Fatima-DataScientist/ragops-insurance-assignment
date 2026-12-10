$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$compose = @("-f","docker-compose.yml","-f","docker-compose.cluster.yml","-f","docker-compose.monitoring.yml")
# verify token capacity first; if 1024 is truncated, disclose it rather than mislabeling the experiment
python tests/test_token_limit.py
foreach ($size in @(256,512,1024)) {
  docker compose @compose run --rm ingestion python services/ingestion/index_documents.py --chunk-size $size --overlap 10
  if ($LASTEXITCODE) { throw "Indexing failed" }
}
foreach ($overlap in @(0,20)) {
  docker compose @compose run --rm ingestion python services/ingestion/index_documents.py --chunk-size 512 --overlap $overlap
  if ($LASTEXITCODE) { throw "Indexing failed" }
}
foreach ($collection in @("insurance_256_10","insurance_512_10","insurance_1024_10","insurance_512_0","insurance_512_20")) {
  python evaluation/evaluate.py --collection $collection --top-k 5
  if ($LASTEXITCODE) { throw "Evaluation failed" }
}
foreach ($k in @(3,10)) {
  python evaluation/evaluate.py --collection insurance_512_10 --top-k $k
  if ($LASTEXITCODE) { throw "Evaluation failed" }
}
