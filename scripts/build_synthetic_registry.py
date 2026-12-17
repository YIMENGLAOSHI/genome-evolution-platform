from pathlib import Path
import json, shutil, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from genome_evolution.ingestion.normalize import normalize_gene_record
from genome_evolution.registry import RegistryStore, EventLedger
from genome_evolution.models.events import assess_event
out=ROOT/"results/synthetic_demo"
if out.exists(): shutil.rmtree(out)
store=RegistryStore(out)
for line in (ROOT/"examples/genes.synthetic.jsonl").read_text(encoding="utf-8").splitlines():
    if line.strip(): store.append("gene_instances",normalize_gene_record(json.loads(line)))
for line in (ROOT/"examples/events.synthetic.jsonl").read_text(encoding="utf-8").splitlines():
    if line.strip():
        event=json.loads(line); assessment=EventLedger(store).append(event)
        print(json.dumps(assessment,ensure_ascii=False))
print(f"synthetic demo complete: {len(store.read('gene_instances'))} gene fixtures, {len(store.read('events'))} candidate event fixture")
