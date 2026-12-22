"""Bundle the Worker and launcher without dependencies or credentials."""
import json
from pathlib import Path

def build():
    here = Path(__file__).parent
    worker = (here/'worker.mjs').read_text(encoding='utf-8')
    shell = (here/'launch.sh').read_text(encoding='utf-8')
    marker = '/*LAUNCH*/null'
    assert worker.count(marker) == 1
    for name in ['AUTH','VERSION','DIGEST','URL']:
        assert shell.count('@'+name+'@') == 1
    return worker.replace(marker,json.dumps(shell,ensure_ascii=False))

if __name__ == '__main__':
    print(build(),end='')
