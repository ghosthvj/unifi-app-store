"""Catalog, keyboard, color and plain terminal tests."""
from contextlib import nullcontext, redirect_stdout
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from compat import APPLICATIONS, BUILTINS, BUNDLES, App, profiles, checked_profiles
import wizard as w
import selector
import router
import ucg


class Terminal(io.StringIO):
    def isatty(self):
        return True


EXTRA = tuple(App('app'+str(i),'App '+str(i),'Network','1.2.3','Short description.')
              for i in range(1,19))
MANY = BUILTINS[:2] + EXTRA  # fixed 20-item pagination fixture


class Catalog(unittest.TestCase):
    def use(self, keys, apps=APPLICATIONS, bundles=BUNDLES, size=(92,24)):
        output = io.StringIO()
        with redirect_stdout(output), patch('builtins.input',side_effect=keys) as answer, \
             patch.object(w.shutil,'get_terminal_size',return_value=os.terminal_size(size)):
            selected=selector.catalog(w.ink,apps,bundles)
        return selected,output.getvalue(),[call.args[0].strip() for call in answer.call_args_list]

    def test_explicit_choices_only(self):
        val,screen,prompts = self.use(['','1,2',''],MANY)
        self.assertIn('Select at least one app', screen)
        self.assertEqual(len(prompts),3)
        self.assertEqual(val,'both')
        self.assertEqual(BUNDLES['both'],('adguard','tailscale'))
        self.assertEqual(list(checked_profiles()),['both',*(card.key for card in APPLICATIONS)])
        first = screen.split('What would you like to install?')[1]
        self.assertIn('0 of 20', first)
        self.assertNotIn('[x]', first)
        self.assertNotIn('AdGuard Home and Tailscale', first)

    def test_aliases_and_multiple_selection(self):
        for key,choice in [(' 1 ','adguard'),('2','tailscale'),('ADGUARD','adguard'),
                           ('Tailscale','tailscale'),('adguard home','adguard'),('2, 1','both'),
                           ('AdGuard Home, TAILSCALE','both')]:
            with self.subTest(key=key):
                self.assertEqual(self.use([key,''])[0],choice)
        self.assertEqual(self.use(['1','2','1',''])[0],'tailscale')

    def test_rejects_bad_and_unsupported_combinations(self):
        for keys in (str(len(APPLICATIONS)+1)+',2','3,','1,adguard','9,9','1,1','1; exit','0','-1','a b','1 + 2','both'):
            with self.subTest(keys=keys):
                val,screen,prompts=self.use(['2',keys,''])
                self.assertEqual((val,len(prompts)),('tailscale',3))
                self.assertIn('without duplicates',screen)
        val,screen,_=self.use(['1,3','','3',''],MANY)
        self.assertIn('cannot be installed together yet',screen)
        self.assertEqual(val,'adguard')

    def test_cancel_before_any_network_call(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), \
             patch.object(router,'D',Path(tmp)/'new'),patch.object(ucg,'execute') as run, \
             patch('builtins.input',side_effect=['1,2','q']):
            router.wizard()
            run.assert_not_called()
        self.assertIsNone(self.use(['quit'])[0])

    def test_preview_uses_the_same_picker_without_ssh_or_installation(self):
        for args,keys,expected in (
                (['--demo'],['2',''],f'Selected 1 of {len(APPLICATIONS)}'),
                (['--demo','20'],['p','20'],f'Selected 1 of {max(20,len(APPLICATIONS))}'),
                (['--demo','20'],['/vpn','1','/','q'],'Canceled'),
                (['--help'],[],'Usage · setup.sh')):
            with self.subTest(args=args),redirect_stdout(io.StringIO()) as out, \
                    patch('builtins.input',side_effect=keys),patch.object(w,'session') as ssh, \
                    patch.object(w,'suggest') as gateway,patch.object(w,'wizard') as deploy, \
                    patch.object(w,'catalog') as install_picker,patch.object(ucg,'fetch') as fetch:
                w.main(args)
                self.assertIn(expected,out.getvalue())
                if keys:self.assertIn('No changes were made',out.getvalue())
                for effect in (ssh,gateway,deploy,install_picker,fetch):effect.assert_not_called()
        for args in (['--demo','200'],['--dem'],['--demo','--host','10.20.1.1']):
            with self.subTest(args=args),self.assertRaisesRegex(ValueError,'Unknown option'):
                w.main(args)

    def test_pager_retains_absolute_numbers(self):
        val,screen,prompts=self.use(['p','20',''],MANY)
        self.assertEqual(val,'app18')
        self.assertIn('Page 5/5',screen)
        self.assertIn('20  [x]  App 18',screen)
        self.assertEqual(prompts,['Selected >']*3)
        self.assertEqual(self.use(['1','p','n','2',''],MANY)[0],'both')

    def test_category_filter_and_reset(self):
        val,screen,_=self.use(['/vpn','1','2',''],MANY)
        self.assertEqual(val,'tailscale')
        self.assertIn('hidden',screen)
        self.assertNotIn('AdGuard',screen.rsplit('What would you like to install?',1)[-1])
        val,_,_=self.use(['/aPp 18','20','/',''],MANY)
        self.assertEqual(val,'app18')

    def test_selection_visible_when_searching(self):
        val,screen,_=self.use(['1','/vpn','2',''])
        self.assertEqual(val,'both')
        self.assertIn('Selected · AdGuard Home, Tailscale',screen.rsplit('What would you like to install?',1)[-1])

    def test_selected_filter_keeps_absolute_ids_and_updates_focus(self):
        state=selector.Selection(MANY,BUNDLES)
        for cmd in ('1,2,20','*','p'):
            state.update(cmd,2)
        self.assertEqual(state.page(2),(['app18'],2,2))
        state.update('SPACE',2)
        self.assertEqual(state.page(2),(['adguard','tailscale'],1,1))
        self.assertEqual(state.confirm(),'both')
        self.assertEqual(state.focus,1)
        with self.assertRaisesRegex(ValueError,'hidden'):
            state.update('20',2)
        state.update('1,2',2)
        self.assertEqual(state.focus,0)
        self.assertEqual(state.matches(),[])
        state.update('SPACE',2)
        self.assertFalse(state.chosen)
        state.update('*',2)
        self.assertEqual(len(state.matches()),20)
        self.assertEqual(self.use(['2,20','*','20','/',''],MANY)[0],'tailscale')

    def test_short_console_never_hides_the_controls_on_a_full_page(self):
        from unicodedata import east_asian_width
        apps=MANY+(replace(EXTRA[0],key='long',name='Network server with a long name '+'東京'*24),)
        state=selector.Selection(apps,BUNDLES)
        state.toggle(','.join(state.numbers.values()))
        for width,height in ((30,12),(32,14),(38,18),(42,17),(60,20),(64,22),(92,24)):
            for query in ('/','/a','/network','*','/nada'):
                state.update(query,2)
                seen=[]
                while True:
                    rows,n=selector.draw(state,lambda s,_:s,True,width,height,'Invalid option. Choose again.')
                    self.assertLess(len(rows)+1,height,(width,height,query))
                    self.assertTrue(all(sum(1+(east_asian_width(k) in 'WF') for k in row)<=width-2 for row in rows))
                    self.assertIn('Enter',' '.join(rows))
                    self.assertIn('Space',' '.join(rows))
                    page,at,total=state.page(n)
                    seen.extend(page)
                    self.assertEqual(n,selector.draw(state,lambda s,_:s,True,width,height,'')[1])
                    if at==total:break
                    state.update('n',n)
                self.assertEqual(seen,state.matches())
        self.assertEqual(selector.fit('東京のネット',5),'東京…')

    def test_no_result_does_not_confirm_hidden_default(self):
        val,screen,prompts=self.use(['/nada','','/','2',''])
        self.assertEqual(val,'tailscale')
        self.assertEqual(len(prompts),5)
        self.assertIn('No matches',screen)

    def test_small_screen(self):
        _,screen,_=self.use(['2',''],size=(40,17))
        self.assertLessEqual(max(map(len,screen.splitlines())),38)
        self.assertNotIn('\x1b',screen)

    def test_single_and_multiple_groups(self):
        val,screen,_=self.use(['1',''],APPLICATIONS[:1],{})
        self.assertIn('1 of 1',screen)
        self.assertEqual(val,'adguard')
        groups={'trio':('adguard','tailscale','app1')}
        self.assertEqual(self.use(['3,1,2',''],MANY,groups)[0],'trio')

    def test_arrows_and_space_across_pages(self):
        state=selector.Selection(MANY,BUNDLES)
        state.update('UP',4)
        self.assertEqual(state.page(4)[1],5)
        state.update('SPACE',4)
        self.assertEqual(state.confirm(),'app18')
        state.update('SPACE',4)
        state.update('DOWN',4)
        state.update('SPACE',4)
        state.update('DOWN',4)
        state.update('SPACE',4)
        self.assertEqual(state.confirm(),'both')

    def test_keyboard_cancelled_is_restored(self):
        import termios
        master,slave=os.openpty()
        try:
            with os.fdopen(os.dup(slave),'r') as input_stream,patch.object(selector.sys,'stdin',input_stream), \
                 patch.dict(os.environ,{'TERM':'xterm-256color'},clear=True), redirect_stdout(Terminal()):
                original=termios.tcgetattr(slave)
                with self.assertRaises(KeyboardInterrupt),selector.keyboard() as fd:
                    self.assertIsNotNone(fd)
                    self.assertFalse(termios.tcgetattr(fd)[3]&termios.ECHO)
                    for key,expected in [(b'\x1b[A','UP'),(b'\x1b[B','DOWN'),(b' ','SPACE'),
                                         (b'1,2\n','1,2'),(b'3\x7f1\n','1'),(b'\x15q\n','q')]:
                        os.write(master,key)
                        self.assertEqual(selector.read_command(fd,40),expected)
                    os.write(master,b'\x04')
                    with self.assertRaises(EOFError):selector.read_command(fd,40)
                    raise KeyboardInterrupt
                # macOS clears the transient PENDIN flag on the first input
                # after returning to canonical mode. Verify the next prompt too.
                os.write(master,b'next\n')
                self.assertEqual(os.read(slave,16),b'next\n')
                self.assertEqual(termios.tcgetattr(slave),original)
        finally:
            os.close(slave)
            os.close(master)

    def test_header_and_scroll_region_restored_on_interrupt(self):
        env = dict(TERM='xterm-256color', LINES='24', COLUMNS='80')
        with patch.dict(os.environ,env,clear=True),patch.object(selector,'visual_terminal',return_value=True),redirect_stdout(Terminal()) as out:
            with self.assertRaises(KeyboardInterrupt),w.screen():
                w.brand('PREVIEW',preview=True)
                self.assertEqual(selector.viewport().lines,20)
                w.next_page()
                raise KeyboardInterrupt
            self.assertEqual(selector.viewport().lines,24)
            self.assertIn('UniFi App Store',out.getvalue())
            self.assertIn('\033[5;24r',out.getvalue())
            self.assertTrue(out.getvalue().endswith('\0337\033[r\0338'))

    def test_status_pages_keep_last_result(self):
        with patch.object(selector,'reserved_rows',4),patch.object(selector,'viewport',return_value=(80,12)), \
                patch.object(w,'actions',return_value=True) as more,redirect_stdout(io.StringIO()) as out, \
                patch.object(ucg,'execute',side_effect=lambda *a,status_view:status_view('\n'.join('Row '+str(i) for i in range(24)))):
            w.wizard_status([])
            self.assertEqual(more.call_count,3)
            self.assertIn('Row 23',out.getvalue())

    def test_numbered_menus_with_arrows(self):
        import termios
        labels = ['Option '+str(n) for n in range(1,15)]
        for keys, expected in [(b'\n',2), (b'\x1b[A\x1bOA\n',14),
                               (b'\x1b[B\x1bOB\n',4), (b'99\n12\n',12),
                               (b'\x1b[B1\x7f7\n',7)]:
            master,slave=os.openpty()
            try:
                env = dict(TERM='xterm-256color', LINES='7', COLUMNS='42', NO_COLOR='1')
                with os.fdopen(os.dup(slave),'r') as reader, patch.object(selector.sys,'stdin',reader), \
                     patch.dict(os.environ,env,clear=True), redirect_stdout(Terminal()) as out:
                    original=termios.tcgetattr(slave)
                    os.write(master,keys+b'NEXT\n')
                    self.assertEqual(w.choice('Menu',labels,2,sections={1:'GROUP'}),expected)
                    self.assertIn('›  2  Option 2',out.getvalue())
                    self.assertEqual(reader.readline(),'NEXT\n')
                    self.assertEqual(original,termios.tcgetattr(slave))
            finally:
                os.close(master)
                os.close(slave)

    def test_network_picker_terminal_keys(self):
        import termios
        for keys, expected in [(b'\t\n',[0,1,2]),(b'\x1b[B \t\n',[1,2]),
                               (b' \t\n\x1b[A \x1b[B\n',[2]),(b'  \t\n',[0,1,2]),
                               (b'\x1b[B\n\t\n',[1,2]),(b'q\n',None)]:
            master,slave=os.openpty()
            try:
                with os.fdopen(os.dup(slave),'r') as reader,patch.object(selector.sys,'stdin',reader), \
                     patch.dict(os.environ,{'TERM':'xterm'},clear=True),redirect_stdout(Terminal()) as out:
                    original=termios.tcgetattr(slave)
                    os.write(master,keys+b'INSTALL\n')
                    self.assertEqual(selector.network_picker(['Main','IoT','Guest'],w.ink),expected)
                    self.assertIn('All networks (3/3)',out.getvalue())
                    self.assertEqual(reader.readline(),'INSTALL\n')
                    self.assertEqual(original,termios.tcgetattr(slave))
            finally:
                os.close(slave)
                os.close(master)

    def test_text_console_lists_every_network_even_when_the_screen_is_short(self):
        labels=['Network-'+str(i) for i in range(1,13)]
        with patch.object(selector,'keyboard',return_value=nullcontext(None)), \
                patch.object(selector,'viewport',return_value=(60,12)), \
                patch('builtins.input',return_value='1,12'),redirect_stdout(io.StringIO()) as out:
            self.assertEqual(selector.network_picker(labels,w.ink),[0,11])
        self.assertIn('12  Network-12',out.getvalue())
        self.assertNotIn('\033[J',out.getvalue())

    def test_invalid_network_selection_replaces_the_existing_list(self):
        for keys,warning in [(b' \n','Select at least one network.'),(b'1,1\n','without duplicates.')]:
            with patch.object(selector,'keyboard',return_value=nullcontext(1)), \
                 patch.object(selector,'read_command',side_effect=(['SPACE','TAB',''] if keys.startswith(b' ') else ['1,1'])+['all','']), \
                 patch.object(selector,'viewport',return_value=os.terminal_size((120,26))),redirect_stdout(io.StringIO()) as out:
                self.assertEqual(selector.network_picker(['Main','IoT','Guest'],w.ink),[0,1,2])
            result=out.getvalue()
            self.assertIn(warning,result)
            self.assertEqual(result.count('All networks ('),result.count('\033[J')+1)
            self.assertNotIn('Networks > \n',result.rstrip())

    def test_arrow_keys_end_to_end_and_next_input(self):
        import termios
        master,slave=os.openpty()
        try:
            with os.fdopen(os.dup(slave),'r') as reader,patch.object(selector.sys,'stdin',reader), \
                 patch.dict(os.environ,{'TERM':'screen-256color'},clear=True), redirect_stdout(Terminal()) as out, \
                 patch.object(selector.shutil,'get_terminal_size',return_value=os.terminal_size((92,24))):
                original=termios.tcgetattr(slave)
                os.write(master,b'\x1b[B\nnext-input\n')
                self.assertEqual(w.catalog(),'tailscale')
                self.assertIn('Choose one app',out.getvalue())
                self.assertNotIn('Space toggle',out.getvalue())
                self.assertEqual(reader.readline(),'next-input\n')
                self.assertEqual(original,termios.tcgetattr(slave))
        finally:
            os.close(slave)
            os.close(master)

    def test_search_does_not_change_selection_or_echo_commands(self):
        val,s,_=self.use(['1','/nada\x1b[2J','/',''])
        self.assertEqual(val,'adguard')
        self.assertNotIn('\x1b',s)

    def test_repeated_info_keeps_changes_warnings_and_failures(self):
        messages=io.StringIO()
        with redirect_stdout(messages),ucg.interactive():
            for _ in range(3):ucg.report('panel','HTTPS dashboard · 13443')
            ucg.report('panel','HTTPS dashboard · 13444')
            ucg.report('panel','HTTPS dashboard · 13444',force=True)
        self.assertEqual(messages.getvalue().splitlines(),['HTTPS dashboard · 13443','HTTPS dashboard · 13444','HTTPS dashboard · 13444'])
        self.assertIsNone(ucg._shown.get())

    def test_disabled_visual_navigation_for_unrecognized_terminal(self):
        for term in ('dumb','','unknown'):
            with redirect_stdout(Terminal()),patch.dict(os.environ,{'TERM':term},clear=True), \
                 patch('builtins.input',side_effect=['1','']),patch.object(selector.os,'read') as read:
                self.assertEqual(w.catalog(),'adguard')
                read.assert_not_called()

    def test_catalog_page_fits_and_only_uses_known_styles(self):
        state=selector.Selection(MANY,BUNDLES)
        for width in (38,60,78,80,92,120):
            for height in (18,24,32):
                rows,size=selector.draw(state,w.ink,True,width,height,'')
                with self.subTest(width=width,height=height):
                    self.assertLessEqual(max(map(len,rows)),min(84,width-2))
                    self.assertGreaterEqual(size,2)
                    self.assertNotIn('\x1b',''.join(rows))

    def test_ambiguous_or_malformed_entries(self):
        for overrides in (dict(name='Q'),dict(name='*'),dict(key='p'),dict(name='2'),dict(name='/t'),
                          dict(key='both'),dict(name='ADGUARD'),dict(name='Tailscale'),
                          dict(name='a,b'),dict(name='AdGuard Home and Tailscale'),
                          dict(description='\x1b[2J'),dict(category='Network\ninternal'),dict(version='')):
            with self.subTest(overrides=overrides),self.assertRaises(ValueError):
                profiles(APPLICATIONS+(replace(EXTRA[0],**overrides),))
        for groups in ({'both':('tailscale','missing')},{'adguard':('adguard','tailscale')},
                       {'both':('adguard','adguard')},{'a':('adguard','tailscale'),'b':('tailscale','adguard')}):
            with self.assertRaises(ValueError):
                profiles(APPLICATIONS,groups)

    def test_catalog_metadata_cannot_enable_an_installer(self):
        with self.assertRaisesRegex(ValueError,'Missing installer'):
            checked_profiles(MANY)
        with self.assertRaisesRegex(ValueError,'Missing installer'):
            checked_profiles(APPLICATIONS,{'both':('tailscale','adguard')})
        with self.assertRaises(ValueError):
            ucg.selected_sources('arm64','app1')
        with patch.object(ucg,'sources_for',return_value={'x':('src','digest',{'unknown':'exe'})}):
            with self.assertRaises(ValueError):
                ucg.selected_sources('arm64','both')

    def test_colors_do_not_change_labels_or_choices(self):
        def draw(tty,term,no_color=False):
            env={'TERM':term}
            if no_color:env['NO_COLOR']=''
            out=Terminal() if tty else io.StringIO()
            with patch.dict(os.environ,env,clear=True),redirect_stdout(out),patch.object(selector.sys,'stdin',io.StringIO()), \
                 patch('builtins.input',side_effect=['2','']), \
                 patch.object(w.shutil,'get_terminal_size',return_value=os.terminal_size((92,24))):
                w.brand('ON THE GATEWAY')
                self.assertEqual(w.catalog(),'tailscale')
                w.stage(1,'Service check')
            return out.getvalue()
        plain=draw(False,'xterm-256color')
        self.assertNotIn('\x1b',plain)
        self.assertEqual(draw(True,'dumb'),plain)
        self.assertEqual(draw(True,'xterm-256color',True),plain)
        for term in ('xterm','xterm-256color'):
            result=draw(True,term)
            self.assertIn('\x1b[',result)
            self.assertEqual(re.sub(r'\x1b\[[0-9;]*m','',result),plain)
            self.assertIn('1 of 3 · Service',plain)

    def test_theme_follows_terminal_and_redirects_stay_plain(self):
        def render(env,redirect=False):
            output=io.StringIO() if redirect else Terminal()
            with patch.dict(os.environ,env,clear=True),redirect_stdout(output):
                return w.ink('Ready','accent')
        dark={'TERM':'xterm-256color','COLORFGBG':'15;0'}
        light=dict(dark,COLORFGBG='0;15')
        basic={'TERM':'xterm'}
        for env in (dark,light,basic):
            self.assertTrue(render(env).endswith('Ready\x1b[0m'))
            self.assertEqual(render(env,True),'Ready')
        self.assertNotEqual(render(dark),render(light))
        self.assertNotIn('38;5;',render(basic))
        force={'TERM':'dumb','FORCE_COLOR':'1'}
        self.assertEqual(render(force),render(basic))
        self.assertEqual(render(dict(force,NO_COLOR='')),'Ready')
        self.assertEqual(render(force,True),'Ready')

    def test_cursor_and_selection_are_independent(self):
        state=selector.Selection(APPLICATIONS,BUNDLES)
        state.update('SPACE',4)
        state.update('DOWN',4)
        for cols,lines in ((92,24),(80,20),(40,16),(30,12)):
            with self.subTest(cols=cols),redirect_stdout(Terminal()),patch.dict(os.environ,{'TERM':'xterm-256color'},clear=True):
                view,_=selector.draw(state,w.ink,True,cols,lines,'')
                self.assertIn('48;5;',''.join(view))
                plain=[re.sub(r'\x1b\[[0-9;]*m','',x) for x in view]
                self.assertTrue(all(len(x)<=cols-2 for x in plain))
                self.assertTrue(any('[x]  AdGuard Home' in x for x in plain))
                self.assertTrue(any('[ ]  Tailscale' in x and x.strip()[0] in ('▌','›') for x in plain))
                self.assertEqual(state.confirm(),'adguard')

    def test_menu_preview_never_dispatches_even_on_destructive_option(self):
        with patch.object(w,'maintenance') as dispatch,patch.object(ucg,'execute') as execute, \
                patch.object(w,'session') as ssh,patch.object(ucg,'main') as cli:
            updates,status,advanced,quit_app = [str(len(APPLICATIONS)+n) for n in range(1,5)]
            for path,label in [([status],'Status and diagnostics'),(['1','2'],'Change dashboard access'),
                               ([updates,'1'],'Update apps and choose frequency'),([advanced,'3'],'Uninstall and keep data'),
                               ([advanced,'4'],'Delete all installed apps and their data'),([advanced,'5',quit_app],'Exit')]:
                with redirect_stdout(io.StringIO()) as view,patch('builtins.input',side_effect=path):
                    w.main(['--demo-menu'])
                    self.assertIn('No changes were made',view.getvalue())
                    self.assertIn('Option · '+label,view.getvalue())
                    self.assertNotIn('Delete',view.getvalue().split('  App >')[0].split('  Number or name')[0])
            for action in (dispatch,execute,ssh,cli):action.assert_not_called()

    def test_warnings_do_not_look_like_success(self):
        rows=['ucgf-dns.service active / enabled','ucgf-dns.service inactive / disabled',
              'ucgf-dns.service failed / enabled','· Tailscale · NeedsLogin','No data']
        with patch.dict(os.environ,{'TERM':'screen-256color'},clear=True),redirect_stdout(Terminal()) as out:
            w.display_status('\n'.join(rows))
            self.assertEqual(out.getvalue().splitlines(),[w.ink(r,s) for r,s in
                zip(rows,['green','gold','error','gold','plain'])])

    def test_narrow_prompt_preserves_the_confirmation_and_credentials(self):
        with redirect_stdout(Terminal()) as view,patch.dict(os.environ,{'TERM':'xterm'},clear=True), \
                patch.object(w.shutil,'get_terminal_size',return_value=os.terminal_size((46,20))), \
                patch('builtins.input',return_value='no') as reply:
            self.assertFalse(w.actions('Update'))
            self.assertIn('2  Cancel',view.getvalue())
            self.assertIn('Choose [2]',reply.call_args.args[0])
            w.detail('Dashboard','https://192.168.142.248:13443/','accent')
            w.stage(2,'Install and verify services')
            text=re.sub(r'\x1b\[[0-9;]*m','',view.getvalue())
            self.assertIn('https://192.168.142.248:13443/',text)
            self.assertLessEqual(max(map(len,text.splitlines())),44)

    def test_shared_local_listener_has_a_readable_status(self):
        rows=[dict(dev='br0',addr='10.24.0.1/23',src='10.24.0.0/23',zone='UBIOS_LAN_LOCAL_USER',target='10.24.0.1'),
              dict(dev='br15',addr='172.20.15.1/24',src='172.20.15.0/24',zone='UBIOS_GUEST_LOCAL_USER',target='10.24.0.1')]
        s=io.StringIO()
        with redirect_stdout(s):w.display_status(json.dumps(rows))
        self.assertIn('172.20.15.0/24 → 172.20.15.1 · AdGuard on 10.24.0.1',s.getvalue())
        self.assertNotIn('[{',s.getvalue())
        rows[0]['target']='10.24.0.8'
        s=io.StringIO()
        with redirect_stdout(s):w.display_status(json.dumps(rows))
        self.assertEqual(s.getvalue().strip(),json.dumps(rows))


class InstalledCatalog(unittest.TestCase):
    def test_arrow_keys_and_back_keep_the_same_app_in_focus(self):
        master,slave=os.openpty()
        try:
            with os.fdopen(os.dup(slave),'r') as reader,patch.object(selector.sys,'stdin',reader), \
                 patch.dict(os.environ,{'TERM':'xterm-256color','NO_COLOR':'1'},clear=True), \
                 patch.object(selector.shutil,'get_terminal_size',return_value=os.terminal_size((80,24))), \
                 redirect_stdout(Terminal()) as out,patch.object(ucg,'execute') as execute:
                os.write(master,b'\x1b[B\n\x1b[A\n\n\n')
                w.main(['--demo-menu'])
                text=out.getvalue()
                self.assertIn('Option · View status and advertised routes',text)
                self.assertNotIn('Change dashboard access',text)
                self.assertEqual(text.count('Install or manage'),3)
                execute.assert_not_called()
        finally:
            os.close(slave)
            os.close(master)

    def test_twenty_apps_and_store_tools_fit_and_keep_stable_numbers(self):
        state=selector.Selection(MANY,BUNDLES)
        state.single=True
        state.states={k:'Installed' for k in state.apps}
        state.tools={':updates':'Updates',':exit':'Exit'}
        state.numbers.update({':updates':'21',':exit':'22'})
        for cols,lines in [(42,11),(80,20),(120,26)]:
            for index in range(22):
                state.focus=index
                rows,_=selector.draw(state,w.ink,True,cols,lines,'')
                self.assertLess(len(rows)+1,lines)
                self.assertTrue(all(len(row)<=cols-2 for row in rows))
                current=next(row for row in rows if '›' in row)
                self.assertEqual(current.split()[1],str(index+1))
                self.assertEqual('Installed' in current,index<20)


    def test_arrow_buttons_confirm_cancel_and_protect_deletion(self):
        for label,keys,confirmed in [('Install',b'\n',True),('Install',b'\x1b[C\n',False),
                                     ('Update',b'\t\n',False),('Update',b'\x1b[B\x1b[A\n',True),
                                     ('Delete',b'\n',False),('Delete',b'\x1b[D\n',True)]:
            master,slave=os.openpty()
            try:
                with os.fdopen(os.dup(slave),'r') as reader,patch.object(selector.sys,'stdin',reader), \
                     patch.dict(os.environ,{'TERM':'xterm','NO_COLOR':'1'},clear=True),redirect_stdout(Terminal()) as out:
                    os.write(master,keys+b'NEXT\n')
                    self.assertEqual(w.actions(label,safe_default=label=='Delete'),confirmed)
                    self.assertIn(label,out.getvalue())
                    self.assertIn('Cancel',out.getvalue())
                    self.assertNotIn('Type ',out.getvalue())
                    self.assertEqual(reader.readline(),'NEXT\n')
            finally:
                os.close(slave)
                os.close(master)


if __name__=='__main__':
    unittest.main()
