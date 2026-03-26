from parser import Parser
from sectorator import MedSectorator
from pathlib import Path
import os
import json


parser = Parser(Path('temp'), Path('docs'))

for file in os.listdir(Path('temp')):
    if file.endswith(".doc"):
        parser.doc_to_docx(os.path.join(Path('temp'), file))

parser.convert()

sector = MedSectorator()

jsonchik = []
for file in os.listdir(Path('docs')):
    with open(os.path.join(Path('docs'), file), 'r', encoding='UTF-8') as f:
        text = f.read()

    sectors = sector.parse(text)
    jsonchik.append({'id': file,
                     'text': text})

    with open("tasks.json", "w+", encoding='UTF-8') as f:
        json.dump(jsonchik, f, indent=4, ensure_ascii=False)