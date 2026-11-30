"""PowerShell 7 launcher branch tests with a fake WSL executable, not Windows-host acceptance."""
from pathlib import Path
import json, os, subprocess, sys, tempfile, unittest

ROOT=Path(__file__).resolve().parents[1]
PWSH=os.environ.get('TRUSTLEDGER_PWSH','pwsh')


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.log=self.folder/'arguments.jsonl'
        stub=self.folder/'wsl.exe'
        stub.write_text('#!'+sys.executable+'\n'+r'''
import json,os,sys
a=sys.argv[1:];case=os.environ.get('TRUSTLEDGER_MOCK_WSL_CASE','ok')
entry={'args':a}
if 'bash' in a:entry['stdin']=sys.stdin.buffer.read().decode('utf-8')
with open(os.environ['TRUSTLEDGER_MOCK_WSL_LOG'],'a') as out:out.write(json.dumps(entry,ensure_ascii=False)+'\n')
if '--list' in a:
 if '--quiet' in a:
  print('Debian' if case=='missing' else 'Ubuntu-24.04')
 else:
  text='  NAME                   STATE           VERSION\n* Ubuntu-24.04           正在运行        '+('1' if case=='wsl1' else '2')+'\n'
  if case=='nul':text=''.join(c+'\0' for c in text)
  print(text)
elif 'wslpath' in a:print('/mnt/c/同学的项目 folder/TrustLedger-Windows')
elif case=='failed':sys.exit(7)
else:print('mock WSL command completed')
''')
        stub.chmod(0o755)
    def tearDown(self):self.temp.cleanup()
    def run_action(self,action,case='ok'):
        env=dict(os.environ,PATH=str(self.folder)+os.pathsep+os.environ['PATH'],
            TRUSTLEDGER_MOCK_WSL_CASE=case,TRUSTLEDGER_MOCK_WSL_LOG=str(self.log),TRUSTLEDGER_NO_BROWSER='1')
        p=subprocess.run([PWSH,'-NoLogo','-NoProfile','-File',str(ROOT/'windows/manage.ps1'),'-Action',action],
            env=env,capture_output=True,text=True,timeout=45)
        entries=[json.loads(s) for s in self.log.read_text().splitlines()] if self.log.exists() else []
        return p,entries
    def test_install_keeps_unicode_and_spaces_as_one_argument(self):
        p,entries=self.run_action('Install');self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        args=entries[-1]['args'];self.assertIn('/mnt/c/同学的项目 folder/TrustLedger-Windows/scripts/install-wsl.py',args)
        self.assertEqual(args[-1],'/mnt/c/同学的项目 folder/TrustLedger-Windows')
    def test_start_stop_status_and_diagnose_arguments(self):
        for action in ['Start','Stop','Status','Diagnose']:
            with self.subTest(action=action):
                p,entries=self.run_action(action);self.assertEqual(p.returncode,0,p.stdout+p.stderr)
                self.assertEqual(entries[-1]['args'][-1],action.lower())
                self.assertIn('exec python3 "$controller" "$1"',entries[-1]['stdin'])
    def test_missing_distro_is_actionable_failure(self):
        p,_=self.run_action('Start','missing');self.assertNotEqual(p.returncode,0)
        self.assertIn('wsl --install -d Ubuntu-24.04',p.stdout)
    def test_wsl1_is_rejected(self):
        p,_=self.run_action('Start','wsl1');self.assertNotEqual(p.returncode,0)
        self.assertIn('wsl --set-version Ubuntu-24.04 2',p.stdout)
    def test_nul_padded_windows_listing_is_parsed(self):
        p,_=self.run_action('Status','nul');self.assertEqual(p.returncode,0,p.stdout+p.stderr)
    def test_linux_failure_is_not_reported_as_success(self):
        p,_=self.run_action('Start','failed');self.assertNotEqual(p.returncode,0)
    def test_installer_failure_is_propagated(self):
        p,_=self.run_action('Install','failed');self.assertNotEqual(p.returncode,0)
    def test_windows_pipeline_crlf_does_not_change_the_action(self):
        p,entries=self.run_action('Status');self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        body=entries[-1]['stdin']
        self.assertTrue(body.endswith('\n'))
        # Emulate the Windows native pipeline terminator while retaining the script's own LF.
        body=body[:-1]+'\r\n'
        installation=self.folder/'linux-test-install'
        scripts=installation/'scripts';scripts.mkdir(parents=True)
        (scripts/'service.py').write_text('import sys\nprint("ACTION="+repr(sys.argv[1]))\n')
        body=body.replace('$HOME/trustledger-windows',str(installation))
        executed=subprocess.run(['bash','-s','--','status'],input=body.encode(),capture_output=True,timeout=10)
        self.assertEqual(executed.returncode,0,executed.stderr.decode())
        self.assertEqual(executed.stdout.decode().strip(),"ACTION='status'")


if __name__=='__main__':unittest.main()
