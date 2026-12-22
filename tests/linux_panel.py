"""Linux amd64/arm64, root, disposable network namespace. See TESTING.md."""
import contextlib
import http.server
import os
import platform
import shutil
from pathlib import Path
import socket
import subprocess as sp
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import panel_access as panel
from compat import lan


def run(*args, **kw):
    return sp.run(args, check=True, **kw)


def ip(*args):
    run('ip', *args)


def peer(stack, i, clients):
    dev = 'br'+str(i)
    child = stack.enter_context(sp.Popen(['unshare', '-n', 'sleep', '80']))
    stack.callback(child.terminate)
    ns = str(child.pid)
    for _ in range(100):
        if not Path('/proc', ns, 'ns/net').samefile('/proc/self/ns/net'):
            break
        time.sleep(.01)
    else:
        raise RuntimeError('Could not isolate client')
    def client(*args):
        run('nsenter', '-t', ns, '-n', 'ip', *args)
    ip('link', 'add', dev, 'type', 'veth', 'peer', 'name', 'guest')
    ip('link', 'set', 'guest', 'netns', ns)
    ip('addr', 'add', f'10.73.{i}.1/24', 'dev', dev)
    ip('link', 'set', dev, 'up')
    client('link', 'set', 'guest', 'up')
    for addr in clients:
        client('addr', 'add', f'10.73.{i}.{addr}/24', 'dev', 'guest')
    client('route', 'add', 'default', 'via', f'10.73.{i}.1')
    return ns


class Upstream(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(401)
        self.end_headers()

    def log_message(self, *args):
        pass


def main():
    if socket.if_nameindex() != [(1, 'lo')]:
        sys.exit('An isolated loopback-only network is required')
    ip('link', 'set', 'lo', 'up')
    with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as stack:
        panel.D = base = Path(d)
        (base/'current').mkdir()
        arch = {'x86_64': 'amd64', 'aarch64': 'arm64'}[platform.machine()]
        # After dropping capabilities, the child may be unable to traverse the
        # runner's home. Stage only the three required files inside the fixture.
        shutil.copy(ROOT/'helper'/('ucg-'+arch),base/'current/ucg-helper')
        for name in ('compat.py','panel_access.py'):
            shutil.copyfile(ROOT/name,base/name)
        ns = {i:peer(stack, i, clients) for i,clients in [(0,[2,3,4]), (10,[2,3]), (20,[2])]}
        server = stack.enter_context(http.server.ThreadingHTTPServer(('127.0.0.1',13000),Upstream))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.shutdown)
        run('openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1',
            '-nodes','-subj','/CN=10.73.0.1','-addext','subjectAltName=IP:10.73.0.1',
            '-days','1','-keyout',d+'/key','-out',d+'/cert',stderr=sp.DEVNULL)
        endpoint = ('10.73.0.1',13443)
        master = stack.enter_context(socket.socket())
        master.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'br0\0')
        master.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        master.bind(endpoint)
        master.listen(64)
        def test(policy, expected):
            panel.save(lan('10.73.0.1/24'),policy)
            child = '''
import fcntl,os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import panel_access
panel_access.D=Path(sys.argv[1])
sources = [int(fd) for fd in sys.argv[2:]]
copies = [fcntl.fcntl(fd,fcntl.F_DUPFD_CLOEXEC,32) for fd in sources]
for fd in sources:os.close(fd)
for i,fd in enumerate(copies,3):os.dup2(fd,i)
os.environ.update(LISTEN_PID=str(os.getpid()),LISTEN_FDS=str(len(copies)))
panel_access.serve('10.73.0.1:13443','br0',sys.argv[1]+'/cert',sys.argv[1]+'/key')
'''
            # Simulate systemd handing off listeners in a different order.
            groups = panel.interfaces(lan('10.73.0.1/24'),policy,'br0')
            with contextlib.ExitStack() as listeners:
                extra = [listeners.enter_context(s) for s in panel.additional_listeners(groups,endpoint)]
                fds = [master.fileno(), *(s.fileno() for s in reversed(extra))]
                p = listeners.enter_context(sp.Popen(
                    ['setpriv','--bounding-set=-all','--no-new-privs',sys.executable,'-IB','-c',
                     child,d,*map(str,fds)],pass_fds=fds,cwd=base))
                try:
                    for _ in range(100):
                        if p.poll() is not None:
                            raise RuntimeError('Dashboard process failed')
                        if Path('/proc',str(p.pid),'exe').samefile(base/'current/ucg-helper'):
                            break
                        time.sleep(.03)
                    time.sleep(.18)
                    for i,j in [(0,2),(0,3),(0,4),(10,2),(10,3),(20,2)]:
                        r = sp.run(['nsenter','-t',ns[i],'-n','curl','-q','--noproxy','*',
                                    '--interface',f'10.73.{i}.{j}','--max-time','2','--cacert',d+'/cert',
                                    '-so','/dev/null','-w','%{http_code}','https://10.73.0.1:13443/control/status'],
                                   capture_output=True,text=True)
                        if (i,j) in expected:
                            assert (r.returncode,r.stdout)==(0,'401'), (i,j,r)
                        else:
                            assert r.returncode and r.stdout=='000', (i,j,r)
                    assert p.poll() is None
                    print('OK',policy,flush=True)
                finally:
                    if p.poll() is None:
                        p.terminate()
        test('10.73.0.2/32',{(0,2)})
        test('br0@10.73.0.1/24@10.73.0.2/32,br0@10.73.0.1/24@10.73.0.3/32,br10@10.73.10.1/24@10.73.10.0/24',
             {(0,2),(0,3),(10,2),(10,3)})
        test('br10@10.73.10.1/24@10.73.10.2/32',{(10,2)})
        test('10.73.0.0/24',{(0,2),(0,3),(0,4)})
        test('local,'+','.join(f'br{i}@10.73.{i}.1/24@10.73.{i}.0/24' for i in (0,10,20)),
             {(0,2),(0,3),(0,4),(10,2),(10,3),(20,2)})
        print('30 HTTPS checks passed')


if __name__ == '__main__':
    main()
