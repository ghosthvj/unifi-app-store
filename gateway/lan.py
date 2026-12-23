#!/usr/bin/env python3
"""IPv4 DNS requests to the gateway. UniFi rules take priority."""
from __future__ import annotations
import hashlib
import ipaddress as ip
import json
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess as sp
import sys
import time

D = Path('/data/ucg-fiber')
FILE = D/'lan.json'
HOOK = 'UBIOS_INPUT_USER_HOOK'
OLD_TAG = 'ucgf-dns-lan-v2'
PRIVATE = tuple(map(ip.ip_network, ['10.0.0.0/8','172.16.0.0/12','192.168.0.0/16']))
ZONES = r'UBIOS_(?:LAN|GUEST|CUSTOM[0-9]+)_LOCAL_USER'
PROTOS = ('udp','tcp')

def require(ok, message):
    if not ok:
        raise ValueError(message)

def command(*args, absent=False):
    p=sp.run(args,text=True,capture_output=True,timeout=8)
    if absent and p.returncode==1:
        return None
    if p.returncode:
        raise RuntimeError(f'{args[0]} · could not check or apply rule ({p.returncode})')
    return p.stdout

def ipt(table,*args,absent=False):
    return command('iptables','-w','3','-t',table,*args,absent=absent)

def tokens(line):
    """Match shlex.split for bare iptables fields. Delegate all quoting and escaping."""
    if line.isascii() and '"' not in line and "'" not in line and '\\' not in line:
        return line.split()
    return shlex.split(line)


def rules(table,chain,entries=None):
    results=[]
    if entries is None:
        entries=map(tokens,ipt(table,'-S',chain).splitlines())
    for r in entries:
        if r[:2]!=['-A',chain]:
            continue
        r=r[2:]
        if '--comment' in r:
            j=r.index('--comment')
            if j>=2 and r[j-2:j]==['-m','comment']:
                r=r[:j-2]+r[j+2:]
        results.append(r)
    return results

def zone(dev,entries=None):
    if entries is None:entries=rules('filter',HOOK)
    choices=[r[3] for r in entries if len(r)==4 and r[:3]==['-i',dev,'-j']]
    require(len(choices)==1 and re.fullmatch(ZONES,choices[0]),f'Unknown UniFi zone or external interface · {dev}')
    return choices[0]

def privilege(chain,proto,entries=None):
    # Only a plain permit for DNS qualifies. Never jump ahead of a block.
    if entries is None:entries=rules('filter',chain)
    for i,r in enumerate(entries,1):
        if (len(r)>2 and r[-2]=='-j' and r[-1].startswith('UCGF_ACL_')
                and '-p' in r and r[r.index('-p')+1]==proto):
            raise ValueError(f'Managed rule precedes the UniFi DNS allowance · {chain}')
        if r==['-j','ACCEPT']:
            return 0
        if r==['-p',proto,'-m',proto,'--dport','53','-j','ACCEPT']:
            return i+1
        if 'DROP' in r or 'REJECT' in r:
            blocked=(len(r)==7 and r[:3]==['-m','set','--match-set'] and
                     r[3].startswith('UBIOS_blocked_clients_') and r[4:]==['src','-j','DROP'])
            if not blocked:
                raise ValueError(f'Custom deny policy or missing DNS permission · {chain}')
    raise ValueError(f'Missing direct DNS allowance · {chain}')

def parse_row(row):
    fields={'dev','addr','src','zone'}
    require(isinstance(row,dict) and set(row) in (fields,fields|{'target'}) and
            all(isinstance(v,str) for v in row.values()),'Invalid LAN record')
    require(re.fullmatch(r'[A-Za-z0-9_.-]{1,15}',row['dev']) and re.fullmatch(ZONES,row['zone']),'Invalid interface or zone')
    a=ip.IPv4Interface(row['addr'])
    n=ip.IPv4Network(row['src'])
    if 'target' in row:
        require(any(ip.IPv4Address(row['target']) in p for p in PRIVATE),'DNS destination is not local')
    require(any(a.network.subnet_of(x) for x in PRIVATE) and a.network.prefixlen<=30 and
            a.ip not in (a.network.broadcast_address,a.network.network_address),'Invalid gateway')
    require(n.subnet_of(a.network) and n.prefixlen>=16 and
            not (n.prefixlen==32 and n.network_address in (a.ip,a.network.broadcast_address,a.network.network_address)),
            'Source outside the LAN or too broad')
    return a,n

def available():
    return [l.split() for l in command(str(D/'current/manage'),'lan-records').splitlines() if l.strip()]

def validate(rows):
    require(isinstance(rows,list) and 1<=len(rows)<=16,'Select one to sixteen networks')
    devs=set()
    networks=[]
    parsed=[]
    for r in rows:
        a,n=parse_row(r)
        parsed.append((a,n))
        require(r['dev'] not in devs and not any(a.network.overlaps(n) for n in networks),
                'Overlapping networks or multiple aliases on the same interface')
        networks.append(a.network)
        devs.add(r['dev'])
    if any('target' in r for r in rows):
        primary=str(ip.IPv4Interface(rows[0]['addr']).ip)
        require(all(r.get('target')==primary for r in rows),
                'Shared destination must match the first selected LAN')
    return parsed

def plan(args):
    addresses=(D/'address').read_text().split()
    require(len(addresses)==1,'No unique management address')
    shared=bool(args and args[0]=='--shared-listener')
    if shared:args=args[1:]
    if (D/'extra-lans').exists():
        addresses.extend((D/'extra-lans').read_text().split())
    allowed=[]
    if (D/'allowed-dns').exists():
        allowed=[ip.IPv4Network(v) for v in (D/'allowed-dns').read_text().split()]
    present=available()
    rows=[]
    for arg in args:
        addr,sep,src=arg.partition('=')
        require(sep and addr in addresses,'LAN IP was not included during installation')
        candidates=[d for d,v in present if v==addr]
        require(len(candidates)==1,'Missing or ambiguous interface')
        dev=candidates[0]
        r=dict(dev=dev,addr=addr,src=src,zone=zone(dev))
        if shared:r['target']=str(ip.IPv4Interface(addresses[0]).ip)
        _,n=parse_row(r)
        require(not allowed or any(n.subnet_of(x) for x in allowed),'Source not allowed by AdGuard')
        r['src']=str(n)
        rows.append(r)
    validate(rows)
    return rows

def actions(row,proto,port,parsed=None):
    a,n=parsed if parsed is not None else parse_row(row)
    require(1024<=port<=65535,'Invalid port')
    gw=str(a.ip)
    target=row.get('target',gw)
    def base(destination):
        return ['-i',row['dev'],'-s',str(n),'-d',destination+'/32','-p',proto,'--dport']
    allow=('filter',row['zone'],base(target)+[str(port),'-m','conntrack','--ctdir','ORIGINAL',
           '--ctorigdst',gw,'--ctorigdstport','53']+['-j','ACCEPT'])
    redirect=('nat','PREROUTING',base(gw)+['53']+['-j','DNAT','--to-destination',f'{target}:{port}'])
    return allow,redirect

def chain_id(rule):
    """Use a scoped chain instead of attaching a foreign comment to a UniFi rule."""
    table, parent, opts = rule
    kind = 'TS' if parent == 'OUTPUT' else 'LAN' if table == 'nat' else 'ACL'
    # The label is stable across reboot, update and recovery. The full rules,
    # including match conditions, are still checked before use or deletion.
    raw = json.dumps([table, parent, opts], separators=(',', ':')).encode('ascii')
    return 'UCGF_' + kind + '_' + hashlib.sha256(raw).hexdigest()[:16]


def link(rule):
    table, parent, opts = rule
    return table, parent, opts[:opts.index('-j')] + ['-j', chain_id(rule)]


def exact(rule):
    table, chain, opts = rule
    return ipt(table, '-C', chain, *opts, absent=True) is not None


def inventory(table, chains=None):
    """Collect just the definitions and references in our own namespace."""
    state = {}
    for line in ipt(table, '-S').splitlines():
        # Collect only the requested parent chains for this pass. Retain all
        # exact kernel checks before trusting or modifying a managed rule.
        row = None
        if chains is not None and line.startswith('-A '):
            parts = line.split(None, 2)
            require(len(parts) == 3, 'Incomplete rule listing')
            parent = parts[1]
            if parent in chains:
                row = tokens(line)
                chains[parent].append(row)
        if 'UCGF_' not in line:
            continue
        if row is None:
            row = tokens(line)
        if len(row) < 2:
            continue
        if row[0] == '-N' and row[1].startswith('UCGF_'):
            state.setdefault(row[1], [0, 0, 0])[0] += 1
        if row[0] != '-A':
            continue
        if row[1].startswith('UCGF_'):
            state.setdefault(row[1], [0, 0, 0])[1] += 1
        for jump in ('-j', '-g'):
            if jump in row:
                index = row.index(jump) + 1
                if index < len(row) and row[index].startswith('UCGF_'):
                    state.setdefault(row[index], [0, 0, 0])[2] += 1
    return state


def inspect_rule(rule, state=None):
    """Check both sides of a jump, including empty chains left by an interruption."""
    table, _, opts = rule
    name = chain_id(rule)
    if state is None:
        state = inventory(table)
    if name not in state:
        return False, False, False
    defined, children, links = state[name]
    require(defined == 1 and children <= 1 and links <= 1 and
            (not children or exact((table, name, opts))) and
            (not links or exact(link(rule))),
            'Modified DNS chain or external reference · ' + name)
    return True, bool(children), bool(links)


def exists(rule, state=None):
    return all(inspect_rule(rule, state))


def reserve(rule, state):
    table, _, _ = rule
    require(chain_id(rule) not in state,
            'A chain already exists for this source · ' + chain_id(rule))
    # Also validate DNAT and owner/conntrack match support before writing state.
    require(not exact(rule), 'A direct rule already exists for this source')


def detach(rule, state=None):
    # Detach our exact hook first, even if a different rule was added to the
    # child. Never flush a chain, remove by line number or alter foreign rules.
    table = rule[0]
    if state is not None and chain_id(rule) not in state:
        return
    entry = link(rule)
    for _ in range(4):
        if not exact(entry):
            break
        ipt(table, '-D', entry[1], *entry[2])


def retire(rule, state=None):
    table, _, opts = rule
    name = chain_id(rule)
    defined, ready, connected = inspect_rule(rule, state)
    if not defined:
        return
    require(not connected, 'Could not remove the DNS jump · ' + name)
    if ready:
        ipt(table, '-D', name, *opts)
    ipt(table, '-X', name)


def remove(rule, state=None):
    if state is None:
        state = inventory(rule[0])
    if chain_id(rule) in state:
        detach(rule, state)
        retire(rule)


def ensure(rule, position=None, state=None):
    table, parent, opts = rule
    name = chain_id(rule)
    defined, ready, connected = inspect_rule(rule, state)
    if not defined:
        ipt(table, '-N', name)
    if not ready:
        # Keep every restriction in both the parent and the child. Even a
        # detached chain may only act on the precise, authorized traffic.
        ipt(table, '-A', name, *opts)
    if not connected:
        _, _, entry = link(rule)
        if position:
            ipt(table, '-I', parent, str(position), *entry)
        else:
            ipt(table, '-A', parent, *entry)

def clean(rows,port):
    """Stop forwarding all VLANs first. Inspect each table once per phase."""
    errors=(OSError,ValueError,RuntimeError,sp.TimeoutExpired)
    failures=[]
    pairs=[actions(row,proto,port) for row in rows for proto in PROTOS]
    for phase in (detach,retire):
        for table,index in (('nat',1),('filter',0)):
            try:
                state=inventory(table)
            except errors as e:
                # A failed inventory must not prevent an exact-match removal.
                failures.append(str(e))
                state=None
            for pair in pairs:
                try:phase(pair[index],state)
                except errors as e:failures.append(str(e))
    require(not failures,'Could not remove all managed DNS rules')

def check_policy(rows,port,apply=False,verify=False):
    parsed=validate(rows)
    if 'target' in rows[0]:
        require((D/'address').read_text().strip()==rows[0]['addr'],'The LAN serving DNS has changed')
    devs=available()
    parents={'PREROUTING':[]}
    zones={row['zone']:[] for row in rows}
    zones[HOOK]=[]
    data={'nat':inventory('nat',parents),'filter':inventory('filter',zones)}
    order=parents['PREROUTING']
    require(not any(OLD_TAG in token for rule in order for token in rule),'Rules from a previous manager remain. Check DNS before continuing.')
    own=[i for i,r in enumerate(order) if len(r)>=4 and r[-2]=='-j' and r[-1].startswith('UCGF_LAN_')]
    # Build exactly the same actions for validation and application, per pass only.
    pairs={(r['dev'],p):actions(r,p,port,addr) for r,addr in zip(rows,parsed) for p in PROTOS}
    allowed={chain_id(redirect) for _,redirect in pairs.values()}
    require(all(order[i][-1] in allowed for i in own),'DNS rules from another selection remain. Check the sources before continuing.')
    permissions={name:rules('filter',name,lines) for name,lines in zones.items()}
    # Ignore comment text that merely mentions a native jump.
    native=[i for i,r in enumerate(order) if r[:2]==['-A','PREROUTING'] and
            r[-2:]==['-j','UBIOS_PREROUTING_JUMP'] and
            (len(r)==4 or (len(r)==8 and r[2:5]==['-m','comment','--comment']))]
    require(len(native)==1,'Cannot verify the order of native UniFi rules')
    require(not own or min(own)>native[0],'Native UniFi rules must take priority')
    for row in rows:
        dev=row['dev']
        require([d for d,v in devs if v==row['addr']]==[dev] and zone(dev,permissions[HOOK])==row['zone'],
                f'The LAN or its zone has changed · {dev}')
        for proto in PROTOS:
            chain=row['zone']
            pos=privilege(chain,proto,permissions.get(chain))
            allow,nat_rule=pairs[dev,proto]
            if apply:
                # An insertion or removal shifts the following rule numbers.
                # Re-read this zone for subsequent protocols and LANs.
                linked=bool(data['filter'].get(chain_id(allow),(0,0,0))[2])
                if pos: ensure(allow,pos,data['filter'])
                else: remove(allow,data['filter'])
                if linked!=bool(pos):permissions.pop(chain,None)
                ensure(nat_rule,state=data['nat'])
            elif verify:
                present = exists(allow,data['filter']) if pos else chain_id(allow) not in data['filter']
                require(exists(nat_rule,data['nat']) and present,'Incomplete rules')
            else:
                reserve(nat_rule,data['nat'])
                reserve(allow,data['filter'])

PROBE_NAME='dns-healthcheck.test'
OLD_PROBE='ucg-block.test'


def quiet_probe(raw):
    """Edit only the two ignore lists in AdGuard's own serialized configuration."""
    sections=('querylog','statistics')
    if raw.lstrip().startswith('{'):
        data=json.loads(raw)
        if 'user_rules' in data:
            data['user_rules']=['||'+PROBE_NAME+'^' if r=='||'+OLD_PROBE+'^' else r for r in data['user_rules']]
        for key in sections:
            section=data.setdefault(key,{})
            require(isinstance(section,dict),'Invalid AdGuard settings')
            names=section.setdefault('ignored',[])
            require(isinstance(names,list) and all(isinstance(s,str) for s in names),'Invalid ignore list')
            names[:]=[s for s in names if s!=OLD_PROBE]
            if PROBE_NAME not in names:names.append(PROBE_NAME)
            section['ignored_enabled']=True
        return json.dumps(data,ensure_ascii=False,allow_nan=False)
    lines=raw.splitlines(keepends=True)
    in_rules=False
    for i,line in enumerate(lines):
        if line.strip() and not line.startswith((' ','#')):
            in_rules=line.strip()=='user_rules:'
        if in_rules and line.startswith('  - ') and line[4:].strip().strip("'\"")=='||'+OLD_PROBE+'^':
            lines[i]=line.replace(OLD_PROBE,PROBE_NAME)
    for key in sections:
        starts=[i for i,line in enumerate(lines) if line.rstrip()==key+':']
        require(len(starts)==1,'Expected standard AdGuard settings for '+key)
        start=starts[0]+1
        end=next((i for i in range(start,len(lines)) if not lines[i].startswith((' ','#','\n'))),len(lines))
        body=lines[start:end]
        for field in ('ignored_enabled','ignored'):
            indices=[i for i,line in enumerate(body) if line.startswith('  '+field+':')]
            require(len(indices)<=1,'Duplicate AdGuard ignore setting')
            i=indices[0] if indices else len(body)
            value=body[i].partition(':')[2].strip() if indices else ''
            if field=='ignored_enabled':
                require(value in ('true','false',''),'Unexpected AdGuard ignore switch')
                body[i:i+len(indices)]=['  ignored_enabled: true\n']
            else:
                require(value in ('','[]','null'),'Expected a standard AdGuard ignore list')
                body[i:i+len(indices)]=['  ignored:\n']
                j=i+1
                while j<len(body) and body[j].startswith('    - '):j+=1
                keep=[line for line in body[i+1:j] if line[6:].strip().strip("'\"")!=OLD_PROBE]
                body[i+1:j]=keep
                j=i+1+len(keep)
                if not any(line[6:].strip() in (PROBE_NAME,"'"+PROBE_NAME+"'",json.dumps(PROBE_NAME))
                           for line in body[i+1:j]):
                    body.insert(i+1,'    - '+PROBE_NAME+'\n')
        lines[start:end]=body
    return ''.join(lines)


def migrate_probe(path):
    """Called with AdGuard stopped and a rollback snapshot already in place."""
    require(path.is_file() and not path.is_symlink(),'Invalid AdGuard configuration')
    raw=path.read_text()
    updated=quiet_probe(raw)
    if updated==raw:return
    temp=path.with_name('.probe-'+os.urandom(8).hex())
    try:
        with temp.open('x') as out:
            os.fchmod(out.fileno(),0o600)
            out.write(updated)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def probe(host,port,tcp):
    # Marker DNS A used exclusively to check the local filter.
    xid=os.urandom(2)
    query=xid+b'\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x0fdns-healthcheck\x04test\x00\x00\x01\x00\x01'
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as s:
        s.settimeout(1.3)
        s.connect((host,port))
        if tcp:
            s.sendall(len(query).to_bytes(2,'big')+query)
            size=int.from_bytes(s.recv(2,socket.MSG_WAITALL),'big')
            require(54<=size<=1024,'Invalid DNS response length')
            out=s.recv(size,socket.MSG_WAITALL)
        else:
            s.sendall(query)
            out=s.recv(1024)
        require(len(out)>=54 and out[:2]==xid and out[2]&0x80 and not out[3]&15 and out[4:8]==b'\0\1\0\1'
                and out[12:38]==query[12:] and out[38:44]==b'\xc0\x0c\0\1\0\1'
                and out[48:54]==b'\0\4\0\0\0\0','Could not confirm DNS blocking')

def healthy(rows,port):
    command('systemctl','is-active','--quiet','ucgf-adguard.service')
    listeners=set()
    for line in command('ss','-H','-lntu').splitlines():
        cols=line.split()
        if len(cols)>=5:
            listeners.add((cols[0],cols[4]))
    for r in rows:
        host=r.get('target') or str(parse_row(r)[0].ip)
        require(all((p,f'{host}:{port}') in listeners for p in PROTOS),'AdGuard is not listening on the selected LAN')
    # In single-client mode the gateway's LAN address is not an allowed client.
    # Check filtering via loopback, then confirm port 53 from the actual client.
    for tcp in (False,True):probe('127.0.0.1',port,tcp)

def rate_summary(text):
    """Read only two integers from canonical AdGuard output. Do not echo YAML."""
    names = ('ratelimit','ratelimit_subnet_len_ipv4')
    if text.lstrip().startswith('{'):
        try:
            section = json.loads(text).get('dns')
        except (ValueError,TypeError,AttributeError,RecursionError):
            return ''
        if not isinstance(section,dict):
            return ''
        values = [section.get(n) for n in names]
    else:
        # AdGuard writes a top-level dns mapping with space-indented keys.
        # Unknown layouts, aliases and duplicate keys are left to the web UI.
        lines = text.splitlines()
        if lines.count('dns:') != 1:
            return ''
        seen = {}
        width = 0
        for line in lines[lines.index('dns:')+1:]:
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            if not line.startswith(' '):
                break
            depth = len(line)-len(line.lstrip(' '))
            width = width or depth
            if depth < width:
                return ''
            if depth > width:
                continue
            key, _, value = line.strip().partition(':')
            if key in names:
                if key in seen or not re.fullmatch('[0-9]{1,10}',value.strip()):
                    return ''
                seen[key] = int(value.strip())
        values = [seen.get(n) for n in names]
    quota,prefix = values
    if type(quota) is not int or type(prefix) is not int or not (0 <= quota < 2**32 and 0 <= prefix <= 32):
        return ''
    if quota == 0:
        return 'Warning · The AdGuard UDP query limit is disabled.'
    if prefix == 32:
        return f'AdGuard · {quota} UDP queries per second per IPv4 address.'
    return (f'Warning · AdGuard shares {quota} UDP queries per second across each /{prefix} IPv4 subnet.\n'
            '  One client can use the entire quota. Check the prefix under Settings → DNS.')


def show_rate():
    config = D/'agh/AdGuardHome.yaml'
    if config.is_symlink() or not config.is_file() or config.stat().st_size > 8*1024*1024:
        return
    line = rate_summary(config.read_text(encoding='utf-8'))
    if line:
        print(line)

# UniFi generates one IPv4 DHCP pool per file. Only read its range and
# option 6. Do not query clients, transmit reservations or contact a controller.
DHCP_DIRS=(Path('/run/dnsmasq.dhcp.conf.d'),Path('/run/dnsmasq.conf.d'))
DHCP_LIMIT=1024*1024


def dhcp_pool(text):
    """Match a DNS option to a single tagged range, never to a filename or router option."""
    ranges=[]
    offers=[]
    for line in text.splitlines():
        key,sep,data=line.partition('#')[0].partition('=')
        if not sep or key.strip() not in ('dhcp-range','dhcp-option','dhcp-option-force'):continue
        fields=[s.strip() for s in data.split(',',16)]
        if key.strip()=='dhcp-range':
            if len(fields)>=4 and fields[0].startswith('set:') and ':' not in fields[1]:
                ranges.append(fields)
            continue
        for i,value in enumerate(fields):
            if value.lower() in ('option:dns-server','6','option:6'):
                offers.append((fields[:i],fields[i+1:]))
                break
            if not value.startswith('tag:'):break
    if len(ranges)!=1:return None
    tag,start,end,mask=ranges[0][:4]
    tag=tag[4:]
    if not tag:return None
    # UniFi tags usually include a readable name, device and encoded subnet.
    # A name is a display hint only. Check both ends of the pool.
    name=''
    label=re.fullmatch(r'net_([\w .-]{1,64})_([\w.-]+)_([0-9-]+)',tag)
    if mask.startswith('255.'):
        network=ip.IPv4Network((start,mask),strict=False)
    elif label and re.fullmatch(r'\d+[smhdw]?|infinite',mask):
        # A lease time can immediately follow the pool if the mask is implicit.
        encoded,_,prefix=label[3].rpartition('-')
        network=ip.IPv4Network(encoded.replace('-','.')+'/'+prefix)
    else:return None
    first=ip.IPv4Address(start)
    last=first if end=='static' else ip.IPv4Address(end)
    if not network.network_address<=first<=last<=network.broadcast_address:return None
    if label:
        if label[3]!=str(network).replace('.','-').replace('/','-'):return None
        name=label[1].strip()
    if len(offers)!=1 or offers[0][0]!=['tag:'+tag]:return str(network),name,None
    servers=offers[0][1]
    if len(servers)>8:return str(network),name,None
    try:addresses=[ip.IPv4Address(v) for v in servers]
    except ValueError:return str(network),name,None
    if any(v.is_unspecified or v.is_multicast or int(v)==0xffffffff for v in addresses):
        return str(network),name,None
    return str(network),name,list(dict.fromkeys(map(str,addresses)))


def dhcp_records(networks):
    """Read only bounded regular files. Omitted networks have unconfirmed DHCP settings."""
    import stat
    wanted={str(ip.IPv4Network(s)) for s in networks}
    if not 1<=len(wanted)<=16:return {}
    found={}
    try:
        folder=next((d for d in DHCP_DIRS if d.exists()),None)
        if not folder or folder.is_symlink() or not folder.is_dir():return {}
        budget=4*DHCP_LIMIT
        for index,path in enumerate(folder.glob('dhcp.dhcpServers-net*.conf')):
            if index>=256:return {}
            # Do not follow links or block on special files under /run.
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,'rb') as f:
                info=os.fstat(f.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size>min(budget,DHCP_LIMIT):return {}
                data=f.read(min(budget,DHCP_LIMIT)+1)
                if len(data)!=info.st_size:return {}
                budget-=len(data)
            try:
                record=dhcp_pool(data.decode('utf-8'))
            except ValueError:
                continue
            if not record:continue
            net,name,servers=record
            if net not in wanted:continue
            # Multiple pools for one subnet may advertise different options.
            found[net]=['',None] if net in found else [name,servers]
    except OSError:
        return {}
    return found


def config_binding():
    """Only reuse a snapshot for the same binary and saved listener settings."""
    h=hashlib.sha256()
    pins=(D/'current/SHA256SUMS').read_text().splitlines()
    pin=[line for line in pins if line.endswith('  AdGuardHome')]
    require(len(pin)==1,'Unknown AdGuard binary')
    h.update(pin[0].encode())
    for name in ('ports.conf','address','extra-lans','allowed-dns','panel.conf'):
        path=D/name
        require(not path.is_symlink(),'Unexpected configuration link')
        h.update(name.encode()+b'\0')
        h.update(path.read_bytes() if path.exists() else b'absent')
    return h.hexdigest()


def config_valid(path):
    result=sp.run([str(D/'current/AdGuardHome'),'--check-config','-c',str(path),'-w',str(D/'agh')],
                  stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=15)
    return result.returncode==0


def write_private(path,data):
    staging=path.with_name('.save-'+os.urandom(8).hex())
    try:
        with staging.open('xb') as f:
            os.fchmod(f.fileno(),0o600)
            if isinstance(data,bytes):
                f.write(data)
            else:
                f.writelines(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(staging,path)
    finally:
        staging.unlink(missing_ok=True)


def snapshot_parts(path,binding,expected=None):
    """Emit the existing JSON format without keeping three copies of the YAML."""
    digest=hashlib.sha256()
    size=0
    yield b'{"config": "'
    # Keep CRLF and split at character boundaries, including multi-byte names.
    with path.open('r',encoding='utf-8',newline='') as src:
        for text in iter(lambda:src.read(65536),''):
            block=text.encode('utf-8')
            size+=len(block)
            require(size<=16*1024**2,'Check AdGuard settings manually')
            digest.update(block)
            yield json.dumps(text,ensure_ascii=False)[1:-1].encode('utf-8')
    pin=digest.hexdigest()
    require(size and (expected is None or pin==expected),'Settings changed or invalid')
    metadata=json.dumps(dict(binding=binding,digest=pin)).encode()
    yield b'", '+metadata[1:]


def snapshot_matches(snapshot,parts):
    with snapshot.open('rb') as current:
        return all(current.read(len(block))==block for block in parts) and not current.read(1)


def config_snapshot(save):
    """Restore only provable truncation with the complete original account block."""
    path=D/'agh/AdGuardHome.yaml'
    snapshot=D/'validated-adguard.json'
    require(not path.parent.is_symlink() and path.is_file() and not path.is_symlink()
            and 0<path.stat().st_size<=16*1024**2,'Check AdGuard settings manually')
    require(not snapshot.is_symlink(),'Unexpected recovery file')
    binding=config_binding()
    if save:
        # The normal, unchanged path does not write or start a second binary.
        if snapshot.is_file() and snapshot_matches(snapshot,snapshot_parts(path,binding)):return
        digest=hashlib.sha256()
        with path.open('rb') as src:
            for chunk in iter(lambda:src.read(65536),b''):digest.update(chunk)
        require(config_valid(path),'Settings changed or invalid')
        # A concurrent edit aborts the atomic write before os.replace.
        write_private(snapshot,snapshot_parts(path,binding,digest.hexdigest()))
        return
    raw=path.read_bytes()
    if config_valid(path):return
    require(snapshot.is_file(),'No validated AdGuard backup')
    obj=json.loads(snapshot.read_bytes())
    require(isinstance(obj,dict) and obj.get('binding')==binding and isinstance(obj.get('config'),str),
            'Gateway settings differ from backup')
    old=obj['config'].encode()
    require(hashlib.sha256(old).hexdigest()==obj.get('digest') and len(raw)<len(old)
            and old.startswith(raw) and b'\nusers:\n' in raw and b'\nauth_attempts:' in raw,
            'No safe automatic restore. Review the saved configuration.')
    candidate=D/('.validated-'+os.urandom(8).hex()+'.yaml')
    try:
        write_private(candidate,old)
        require(config_valid(candidate) and candidate.read_bytes()==old and path.read_bytes()==raw,
                'Cannot validate saved configuration')
        write_private(D/'agh/AdGuardHome.incomplete',raw)
        os.replace(candidate,path)
        print('Recovered truncated AdGuard settings from the validated copy')
    finally:
        candidate.unlink(missing_ok=True)


def main(action,*args):
    if action=='dhcp-dns':
        print(json.dumps(dhcp_records(args)))
        return
    os.umask(0o077)
    if action in ('save-config','restore-config'):
        config_snapshot(action=='save-config')
        return
    if action=='quiet-probe':
        migrate_probe(D/'agh/AdGuardHome.yaml')
        return
    if action=='quota':
        show_rate()
        return
    port=int((D/'ports.conf').read_text().split()[0])
    if action in ('preview','prepare','replace'):
        require(FILE.exists()==(action=='replace') and not FILE.is_symlink() and not (D/'scope').exists(),'Remove the current scope first')
        rows=plan(args)
        healthy(rows,port)
        check_policy(rows,port)
        for row in rows:
            gw=str(parse_row(row)[0].ip)
            print(row['dev'],row['src'],'→',gw+':53','→',row.get('target',gw)+':'+str(port),row['zone'])
        if action in ('prepare','replace'):
            temp=FILE.with_name('.lan.json.'+os.urandom(8).hex())
            try:
                with temp.open('x') as out:
                    json.dump(rows,out)
                    out.flush()
                    os.fsync(out.fileno())
                if action=='replace':os.replace(temp,FILE)
                else:os.link(temp,FILE)
            finally:
                temp.unlink(missing_ok=True)
        return
    require(not FILE.is_symlink(),'Invalid DNS configuration')
    rows=json.loads(FILE.read_text())
    validate(rows)
    if action=='verify':
        check_policy(rows,port,verify=True)
    elif action=='clear':
        clean(rows,port)
    elif action=='watch':
        last=''
        while FILE.exists():
            try:
                healthy(rows,port)
                check_policy(rows,port,apply=True)
                if last:print('Local DNS restored',flush=True)
                last=''
            except (OSError,ValueError,RuntimeError,sp.TimeoutExpired) as e:
                clean(rows,port)
                if str(e)!=last:print('Native DNS active ·',e,flush=True)
                last=str(e)
            time.sleep(3 if last else 15)
    else:
        raise ValueError('Unknown DNS action')

if __name__=='__main__':
    try: main(*sys.argv[1:])
    except (OSError,ValueError,RuntimeError,sp.TimeoutExpired) as err:
        sys.exit(f'DNS · {err}')
