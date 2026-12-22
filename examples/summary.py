"""Example offline service using only the Python standard library."""
import json
import os
from pathlib import Path
import sys
import time


def main(args):
    check = len(args) == 2 and args[0] == '--check'
    if not check and len(args) != 1:
        raise SystemExit('Expected a settings file.')
    config = json.loads(Path(args[-1]).read_text())
    if set(config) != {'interval'} or config['interval'] not in ('60', '300'):
        raise SystemExit('Unsupported interval.')
    if check:
        return
    while True:
        print(f'One-minute load average · {os.getloadavg()[0]:.2f}', flush=True)
        time.sleep(int(config['interval']))


if __name__ == '__main__':
    main(sys.argv[1:])
