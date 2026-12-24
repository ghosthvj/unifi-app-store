"""App picker. Only known profiles reach the installer."""
from __future__ import annotations

from contextlib import contextmanager
import codecs
import os
import select
import shutil
import sys
import textwrap
import unicodedata

from compat import APPLICATIONS, BUNDLES, profiles


class Selection:
    """Keep the selection by stable app ID, independently of visible rows."""
    def __init__(self, apps, bundles, *, registry=None):
        self.single = False
        self.tools = {}
        self.states = {}
        self.registry = registry
        profiles(apps, bundles)
        self.apps = {app.key:app for app in apps}
        self.numbers = {key:str(i) for i,key in enumerate(self.apps,1)}
        self.aliases = {alias:key for key,app in self.apps.items()
                        for alias in (key, app.name.casefold(), self.numbers[key])}
        self.groups = {frozenset(ids):name for name,ids in bundles.items()}
        self.chosen = set()
        self.query = ''
        self.focus = 0

    def matches(self):
        if not self.query:
            return [*self.apps, *self.tools]
        if self.query=='*':
            return [k for k in self.apps if k in self.chosen]
        return [k for k,a in self.apps.items()
                if self.query in ' '.join((k,a.name,a.category)).casefold()]

    def names(self):
        return [a.name for k,a in self.apps.items() if k in self.chosen]

    def confirm(self):
        if not self.chosen:
            raise ValueError('Select at least one app before continuing.')
        if self.registry is not None:
            return self.registry.encode(self.chosen)
        if len(self.chosen)==1:
            return next(iter(self.chosen))
        profile = self.groups.get(frozenset(self.chosen))
        if not profile:
            raise ValueError('These apps cannot be installed together yet.')
        return profile

    def toggle(self, text):
        parts = [s.strip().casefold() for s in text.split(',')]
        ids = [self.aliases.get(t) for t in parts]
        if not ids or None in ids or len(set(ids)) != len(ids):
            raise ValueError('Choose numbers or names from the list without duplicates.')
        hits = self.matches()
        if not all(k in hits for k in ids):
            raise ValueError('That option is hidden. Type / to show all.')
        # Validate the entire input before changing a single checkbox.
        self.chosen.symmetric_difference_update(ids)
        self.focus = hits.index(ids[-1])

    def page(self, size):
        hits = self.matches()
        start = (self.focus//size)*size
        return hits[start:start+size],start//size+1,max(1,(len(hits)+size-1)//size)

    def update(self, command, size):
        hits = self.matches()
        if command in ('UP','DOWN'):
            if hits:
                self.focus = (self.focus + (1 if command=='DOWN' else -1)) % len(hits)
        elif command=='SPACE':
            if hits:self.chosen.symmetric_difference_update([hits[self.focus]])
        elif command in ('n','p'):
            _,page,pages = self.page(size)
            self.focus = ((page-1+(1 if command=='n' else -1)) % pages)*size if hits else 0
        elif command.startswith('/'):
            query = command[1:].strip().casefold()
            if len(query)>70 or not query.isprintable():
                raise ValueError('Use a shorter search term.')
            self.query,self.focus = query,0
        elif command=='*':
            self.query,self.focus = ('' if self.query=='*' else '*'),0
        else:
            self.toggle(command)
        if self.query=='*':
            # Unchecking the final visible item may remove an entire page.
            self.focus = min(self.focus,max(0,len(self.matches())-1))


def visual_terminal():
    return (os.name == 'posix' and sys.stdin.isatty() and sys.stdout.isatty()
            and os.environ.get('TERM','').startswith(
                ('xterm','screen','tmux','linux','rxvt','vt100','ansi','alacritty','foot')))


reserved_rows = 0


def viewport():
    cols, lines = shutil.get_terminal_size((80,24))
    return os.terminal_size((cols,max(1,lines-reserved_rows)))


@contextmanager
def keyboard():
    """Keep ISIG, restore the original TTY even on Ctrl+C, EOF or exceptions."""
    if not visual_terminal():
        yield None
        return
    try:
        import termios
    except ImportError:
        yield None
        return
    try:
        fd = sys.stdin.fileno()
        original = termios.tcgetattr(fd)
        current = termios.tcgetattr(fd)
        current[3] &= ~(termios.ECHO|termios.ICANON)
        current[6][termios.VMIN] = 1
        current[6][termios.VTIME] = 0
    except (termios.error, OSError, ValueError, AttributeError):
        yield None
        return
    try:
        try:
            termios.tcsetattr(fd,termios.TCSANOW,current)
        except (termios.error, OSError):
            yield None
            return
        yield fd
    finally:
        try:termios.tcsetattr(fd,termios.TCSANOW,original)
        except (termios.error,OSError):pass


def read_command(fd, cap):
    """Support plain numbers as well as arrows, even on a minimal SSH terminal."""
    value = ''
    decoder = codecs.getincrementaldecoder('utf-8')('ignore')
    while True:
        key = os.read(fd,1)
        if key in (b'',b'\x04'):raise EOFError
        if key==b'\x03':raise KeyboardInterrupt
        if key==b'\t' and not value:return 'TAB'
        if key in (b'\r',b'\n'):return value.strip().casefold()
        if key==b'\x1b':
            seq = b''
            while len(seq)<9 and select.select([fd],[],[],.15)[0]:
                piece = os.read(fd,1)
                if not piece:raise EOFError
                seq += piece
                if len(seq)>=2 and 64<=seq[-1]<=126:break
            if not value and seq in (b'[A',b'OA',b'[B',b'OB',b'[C',b'OC',b'[D',b'OD'):
                return 'UP' if seq[-1:] in (b'A',b'D') else 'DOWN'
            continue
        if key==b' ' and not value:return 'SPACE'
        if key in (b'\x08',b'\x7f',b'\x15'):
            remove = len(value) if key==b'\x15' else min(1,len(value))
            value = value[:len(value)-remove]
            print('\b \b'*remove,end='',flush=True)
            continue
        char = decoder.decode(key)
        if char and char.isprintable() and ord(char)<256 and len(value)<cap:
            value += char
            print(char,end='',flush=True)


def fit(text, limit):
    """Clip plain text before adding colour codes, accounting for wide letters."""
    used = 0
    end = 0
    for i, char in enumerate(text):
        if not unicodedata.combining(char):
            used += 2 if unicodedata.east_asian_width(char) in 'WF' else 1
        if used > limit:
            return text[:end] + '…'
        if used < limit:
            end = i+1
    return text


def compact(picker, ink, keys, width, size, message):
    """Keep the current item, the selection and the controls on screen."""
    shown, page, pages = picker.page(size)
    count = 'Choose one' if picker.single else f'{len(picker.chosen)}/{len(picker.apps)}'
    title = 'Selected' if picker.query=='*' else 'Apps'
    rows = [ink(fit(f'{title} · {count} · {page}/{pages}',width),'title')]
    if picker.query and picker.query!='*':
        rows.append(ink(fit('Search · '+picker.query,width),'accent'))
    digits = len(str(len(picker.apps)))
    for index,key in enumerate(shown):
        app = picker.apps[key]
        checked = key in picker.chosen
        focus = keys and index==picker.focus % size
        lead = ('› ' if focus else '  ') + picker.numbers[key].rjust(digits)
        mark = '' if picker.single else '[x]' if checked else '[ ]'
        available = max(4,width-len(lead)-7)
        name = app.name
        info = name+' · '+app.category+' v'+app.version
        if fit(info,available)==info:
            name=info
        rows.append(ink(lead,'band' if focus else 'accent')+' '+
                    ink(mark,'green' if checked else 'muted')+'  '+
                    ink(fit(name,available),'title' if checked or focus else 'plain'))
    if not shown:
        rows.append(ink('No results · / show all','gold'))
    names = ', '.join(picker.names()) or 'none'
    if not picker.single:rows.append(ink(fit('Selected · '+names,width),'green' if picker.chosen else 'muted'))
    if pages>1 or picker.query or len(picker.apps)>size:
        rows.append(ink('n/p pages' if picker.single else 'n/p pages · * selected','muted'))
        rows.append(ink('/text search · / show all','muted'))
    if keys:
        rows.append(ink('↑ ↓ move · Enter choose' if picker.single else '↑ ↓ move · Space toggle','muted'))
    rows.append(ink('No. · Enter next · q quit','muted'))
    if message:
        rows.append(ink(fit(message,width),'gold'))
    return rows, size


def storefront(picker, ink, keys, columns, height, message):
    """The same numbered catalog before and after the first installation."""
    width = max(24, min(84, columns-2))
    hits = picker.matches()
    tools = len(picker.tools) if not picker.query else 0
    # Leave space for the heading, section break, navigation and input line.
    room = max(1, height-9-(1 if message else 0))
    details = width >= 58 and len(hits) + 2*(len(hits)-tools) <= room
    size = max(1, room)
    shown, page, pages = picker.page(size)
    title = 'Apps' + (f'   {page}/{pages}' if pages>1 else '')
    if picker.query:
        title = fit('Apps  /  '+picker.query, max(6, width-21))
    hint = 'Choose one app' if not picker.tools else 'Install or manage'
    rows = ['', '  '+ink(title,'accent')+ink(hint.rjust(width-len(title)-2),'muted'), '']
    digits = len(str(len(picker.numbers)))
    section = False
    for i, key in enumerate(shown):
        active = keys and i == picker.focus % size
        tool = key in picker.tools
        if tool and not section:
            rows.append(ink('  Store','accent'))
            section = True
        name = picker.tools[key] if tool else picker.apps[key].name
        state = '' if tool else picker.states.get(key,'Available')
        lead = ('  › ' if active else '    ')+picker.numbers[key].rjust(digits)+'  '
        limit = width-len(lead)-2
        label = fit(name, max(3,limit-len(state)-1))
        left = lead + label
        right = state.rjust(width-len(left)-2)+'  '
        if active:
            rows.append(ink(left,'focus')+ink(right,'picked' if state=='Installed' else 'focus'))
        else:
            color = {'Installed':'green','Unavailable':'muted','Saved data':'gold'}.get(state,'muted')
            rows.append(ink(lead,'muted')+ink(label,'plain' if tool else 'title')+ink(right.rstrip(),color))
        if details and not tool:
            card = picker.apps[key]
            rows.append(ink(' '*len(lead)+fit(card.description,limit),'muted'))
            rows.append('')
    if not shown:
        rows.append(ink('  No results. / show all','gold'))
    if message:
        rows.append(ink(fit('  '+message,width),'gold'))
    if pages>1 or picker.query:
        rows.append(ink(fit('  n/p pages   /text search   / show all',width),'muted'))
    rows.append('')
    hints = '↑ ↓ Move   Enter Select   q Quit' if keys else 'Number or name   q Quit'
    rows.append(ink(fit('  '+hints,width),'muted'))
    return rows, size


def draw(picker, ink, keys, columns, height, message):
    """Return one bounded view, with stable indices when paging and filtering."""
    if picker.single:
        return storefront(picker,ink,keys,columns,height,message)
    width = max(28,min(84,columns-2))
    spacious = width>=62 and height>=21
    size = max(2,min(7,(height-11)//(3 if spacious else 2)))
    shown, page, pages = picker.page(size)
    count = f'{len(picker.chosen)} of {len(picker.apps)}'
    title = 'What would you like to install?'
    rows = ['']
    def note(s,tone='muted',pad=2):
        for line in textwrap.wrap(s,width-pad,break_on_hyphens=False):
            rows.append(' '*pad+ink(line,tone))
    counter = 'Choose one app' if picker.single else count+' selected' if len(picker.apps)>1 else count
    gap = width-2-len(title)-len(counter)
    if gap >= 2:
        rows.append('  '+ink(title,'title')+' '*gap+ink(counter,'green' if picker.chosen else 'muted'))
    else:
        note(title,'title')
        note(counter)
    if picker.query or pages>1:
        caption = f'Page {page}/{pages}'
        if picker.query=='*':
            caption += ' · Selected only'
        elif picker.query:
            n = len(picker.matches())
            caption += f' · Search for “{picker.query}” · {n} '+('result' if n==1 else 'results')
        note(caption)
    rows.append('')
    digits = len(str(len(picker.apps)))
    for i,k in enumerate(shown):
        app = picker.apps[k]
        focused = keys and i==picker.focus % size
        active = k in picker.chosen
        number = '  '+picker.numbers[k].rjust(digits)+'  '
        mark = '' if picker.single else '[x]' if active else '[ ]'
        lead = '  '+ink('▌' if focused else ' ','accent')
        pad = 3+len(number)+len(mark)+2
        lines = textwrap.wrap(app.name,max(8,width-pad))
        suffix = app.category+' · v'+app.version
        gap = width-pad-len(lines[0])-len(suffix)-2
        inline = gap>=2 and len(lines)==1
        if focused:
            # A continuous background identifies the cursor, never a selection.
            left = ink(number,'focus')+ink(mark,'picked' if active else 'focus')
            rest = '  '+lines[0]+(' '*gap+suffix+'  ' if inline else '')
            rows.append(lead+left+ink(rest,'focus'))
        else:
            left = ink(number,'accent')+ink(mark,'green' if active else 'muted')
            right = ' '*gap+ink(suffix,'muted') if inline else ''
            rows.append(lead+left+'  '+ink(lines[0],'title' if active else 'plain')+right)
        for continuation in lines[1:]:rows.append(' '*pad+continuation)
        if not inline:note(suffix,'muted',pad)
        if spacious:
            note(app.description,'muted',pad)
            rows.append('')
    if not shown:note('No matches. Type / to return to the catalog.','gold')
    if not spacious:rows.append('')
    names = picker.names()
    if not picker.single:note('Selected · '+(', '.join(names) if names else 'none'),'green' if names else 'muted')
    if pages>1 or picker.query:
        note(('n next · p previous · ' if pages>1 else '')+
             ('/text search · / show all' if picker.single else '/text search · * selected · / show all'))
    hints = [('↑ ↓','move'),('Space','toggle')] if keys else []
    if picker.single: hints = [('↑ ↓','move')] if keys else []
    hints += [('Enter','choose' if picker.single else 'continue'),('q','quit')]
    line = []
    length = 2
    for key,action in hints:
        needed = len(key)+1+len(action)
        if length+needed > width:
            rows.append('  '+'   '.join(line))
            line,length = [],2
        line.append(ink(key,'accent')+ink(' '+action,'muted'))
        length += needed+3
    rows.append('  '+'   '.join(line))
    if shown and not keys:
        example = ','.join(picker.numbers[k] for k in shown[:2])
        note('Enter one app number or name.' if picker.single else 'Number or name + Enter to toggle. Example · '+example)
    if message:note(message,'gold')
    if len(rows)+1 >= height or any(
            unicodedata.east_asian_width(ch) in 'WF' for row in rows for ch in row):
        return compact(picker,ink,keys,width,size,message)
    return rows, size


def menu_picker(labels, default, sections, ink):
    """Use one-based indices, or return None for line-oriented terminals."""
    with keyboard() as fd:
        if fd is None:
            return None
        focus = default
        last = None
        error = False
        digits = len(str(len(labels)))
        while True:
            dims = viewport()
            width = max(1, min(84, dims.columns - 2))
            if width < 24 or dims.lines < 5:
                return None
            grouped = len(labels) + len(sections) + 5 <= dims.lines
            spacing = grouped and len(labels) + 2*len(sections) + 5 <= dims.lines
            size = len(labels) if grouped else min(len(labels), dims.lines - 3)
            start = max(1, min(focus - size // 2, len(labels) - size + 1))
            rows = []
            for i in range(start, start + size):
                if grouped and i in sections:
                    if spacing and sections[i]:rows.append('')
                    rows.append(ink(fit('    '+sections[i],width),'muted') if sections[i] else '')
                active = i == focus
                prefix = ('  › ' if active else '    ') + str(i).rjust(digits) + '  '
                label = labels[i-1]
                # Wrap long descriptions without pushing the cursor off screen.
                parts = textwrap.wrap(label, width - len(prefix)) or ['']
                room = dims.lines - 3 - len(rows) - (start + size - i - 1)
                if grouped:
                    room -= sum(1+int(spacing and bool(name)) for k,name in sections.items() if k>i)
                if len(parts) > room:
                    parts = parts[:room]
                    parts[-1] = fit(parts[-1], width - len(prefix) - 1) + '…'
                first = prefix + parts[0]
                rows.append(ink(first.ljust(width) if active else first, 'focus' if active else 'plain'))
                rows.extend(ink(' '*len(prefix) + part, 'title' if active else 'plain')
                            for part in parts[1:])
            hint = '  ↑ ↓ Move   Enter Select   1–%d Jump' % len(labels)
            if error:
                hint = '  Enter a number from 1 to %d.' % len(labels)
            if len(rows)+5 < dims.lines:rows.append('')
            rows.append(ink(fit(hint, width), 'gold' if error else 'muted'))
            if last and last[0] == dims:
                print(f'\r\033[{last[1]}A\033[J', end='')
            print('\n'.join(rows))
            print(ink(f'  Choose [{focus}] > ', 'accent'), end='', flush=True)
            last = (dims, len(rows))
            command = read_command(fd, 8)
            error = False
            if command in ('UP', 'DOWN'):
                focus = (focus - 1 + (1 if command == 'DOWN' else -1)) % len(labels) + 1
            elif not command or command in map(str, range(1, len(labels)+1)):
                print()
                return int(command) if command else focus
            elif command in ('q', 'quit'):
                raise KeyboardInterrupt
            else:
                error = True


def catalog(ink, apps=APPLICATIONS, bundles=BUNDLES, *, preview=False, registry=None, single=False,
            states=None, tools=None, initial=None):
    picker = Selection(apps,bundles,registry=registry)
    picker.single = single
    if single:
        picker.states = states or {}
        picker.tools = tools or {}
        for key in picker.tools:
            if not key.startswith(':'):
                raise ValueError('Store commands must be separate from app IDs.')
            number = str(len(picker.numbers)+1)
            picker.numbers[key] = number
            picker.aliases[number] = key
        if initial in picker.matches():
            picker.focus = picker.matches().index(initial)
    message = ''
    last = None
    with keyboard() as fd:
        while True:
            dimensions = viewport()
            rows,size = draw(picker,ink,fd is not None,*dimensions,message)
            message = ''
            # Redraw only the checklist region. No alternate screen, no hidden cursor.
            if last and last[0]==dimensions and last[1]+1<dimensions.lines:
                print('\r\033['+str(last[1])+'A\033[J',end='')
            print('\n'.join(rows))
            prompt = ink('  App > ' if single else '  Selected > ','accent')
            if fd is None:
                command = input(prompt).strip().casefold()
            else:
                print(prompt,end='',flush=True)
                command = read_command(fd,max(8,min(70,dimensions.columns-18)))
                last = (dimensions,len(rows))
            if command in ('q','quit'):
                if fd is not None:print()
                if not tools:print('  Canceled before installation.')
                return None
            try:
                if single:
                    if command in ('UP','DOWN','p','n') or command.startswith('/'):
                        picker.update(command,size)
                        continue
                    if not command and fd is not None and picker.matches():
                        chosen = picker.matches()[picker.focus]
                    else:
                        chosen = picker.aliases.get(command)
                    if chosen is None or chosen not in picker.matches():
                        raise ValueError('Choose one app by number or name.')
                    if chosen in picker.tools:
                        if fd is not None:print()
                        return chosen
                    if picker.states.get(chosen)=='Unavailable':
                        raise ValueError('Unavailable with the current installation.')
                    if registry is not None and not states:registry.encode((chosen,))
                    if fd is not None:print()
                    return (picker.apps[chosen].name,) if preview else chosen
                if not command:
                    # A preview returns only labels. The installer always needs
                    # a known, validated profile and can never deploy these.
                    result = tuple(picker.names()) if preview and picker.chosen else picker.confirm()
                    if fd is not None:print()
                    return result
                picker.update(command,size)
            except ValueError as exc:
                message = str(exc)


def network_picker(labels, ink, *, initial=None, noun='network', limit=16):
    """Return selected zero-based indices, 'advanced' or None (cancel)."""
    if not labels:
        raise ValueError('No eligible networks found')
    all_ids = set(range(len(labels)))
    chosen = all_ids.copy() if initial is None else set(initial)
    focus = 0
    proceed = len(labels)+1
    message = ''
    previous = None
    with keyboard() as fd:
        while True:
            width, height = viewport()
            width = max(22, min(84, width - 2))
            roomy = width >= 53 and height >= 17
            # Text-only consoles have no arrow keys to reach a second page.
            size = len(labels) if fd is None else max(1, height - (13 if roomy else 10))
            start = max(0, min(focus,len(labels)) - 1) // size * size
            rows = [''] if roomy else []
            title = 'All networks' if initial is None else ('All configured networks' if noun=='network' else 'All listed '+noun+'s')
            for i in [0, *range(start + 1, min(start + size, len(labels)) + 1)]:
                active = chosen == all_ids if i == 0 else i - 1 in chosen
                mark = '[x]' if active else '[-]' if i == 0 and chosen else '[ ]'
                label = f'{title} ({len(chosen)}/{len(labels)})' if i == 0 else f'{i:2}  {labels[i-1]}'
                focused = fd is not None and i == focus
                line = fit(('  › ' if focused else '    ') + mark + '  ' + label, width)
                rows.append(ink(line.ljust(width) if focused else line,
                                'focus' if focused else 'green' if active else 'muted'))
            if roomy:rows.append('')
            if fd is not None:
                rows.append('  '+ink(' › Continue  ' if focus==proceed else '   Continue  ',
                                     'band' if focus==proceed else 'accent'))
                if roomy:rows.append('')
            hint = '↑ ↓ Move   Space Toggle   Tab Go to Continue   Enter Select' if fd is not None else 'Enter Keep   Or type numbers, e.g. 1,3'
            rows += [ink(fit('  '+hint,width),'muted'),
                     ink(fit('  a Advanced   q Cancel' if initial is None else '  q Cancel',width),'muted')]
            if message:
                rows.append(ink(fit('  '+message,width),'gold'))
            if previous and previous[:2] == (width, height) and previous[2] + 1 < height:
                print(f'\r\033[{previous[2]}A\033[J',end='')
            print('\n'.join(rows))
            prompt = ink('  '+noun.title()+'s > ','accent')
            if fd is None:
                command = input(prompt).strip().lower()
            else:
                print(prompt,end='',flush=True)
                command = read_command(fd,max(8,min(70,width-16)))
                previous = (width,height,len(rows))
            message = ''
            if command == 'TAB':
                focus = 0 if focus==proceed else proceed
                continue
            if command in ('UP','DOWN'):
                focus = (focus + (1 if command=='DOWN' else -1)) % (proceed+1)
                continue
            if fd is not None and focus!=proceed and command in ('SPACE',''):
                if focus:
                    chosen.symmetric_difference_update([focus-1])
                else:
                    chosen = set() if chosen == all_ids else all_ids.copy()
                continue
            # Keep the cursor on the prompt when validation fails. The next
            # redraw then replaces the entire previous list, including errors.
            if command in ('q','quit') or (command == 'a' and initial is None):
                if fd is not None:print()
                return 'advanced' if command == 'a' else None
            if fd is not None and focus==proceed and command=='SPACE':
                message='Press Enter to continue.'
                continue
            if command == 'all':
                chosen = all_ids.copy()
            elif command:
                parts = [s.strip() for s in command.split(',')]
                if len(set(parts)) != len(parts) or not set(parts) <= {str(i+1) for i in all_ids}:
                    message = f'Choose {noun} numbers without duplicates.'
                    continue
                chosen = {int(s)-1 for s in parts}
            if fd is not None and command:
                focus=proceed
                continue
            if 1 <= len(chosen) <= limit:
                if fd is not None:print()
                return sorted(chosen)
            message = f'Select at least one {noun}.' if not chosen else f'Select up to {limit} {noun}s.'
