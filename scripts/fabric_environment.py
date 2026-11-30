"""Native TLS Fabric network, based on the official nano-bash sample. No data resets."""
from pathlib import Path
import os, json, subprocess, time, socket, hashlib, tarfile, io, shutil, urllib.request
from environment import startup_timeout

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools/fabric'
BASE = ROOT / 'runtime/fabric'
CHANNEL = 'identity'
BIN = TOOLS / 'bin'

def prepare_tools():
    from linux_tools import prepare_fabric
    prepare_fabric()

def open_port(port):
    with socket.socket() as s:
        s.settimeout(.2)
        return s.connect_ex(('127.0.0.1', port)) == 0

def run(args, env=None, timeout=90):
    result = subprocess.run([str(x) for x in args], cwd=BASE, env=env, capture_output=True, text=True, timeout=startup_timeout(timeout))
    if result.returncode:
        raise RuntimeError('Fabric command failed: '+str(args[0])+' '+result.stderr[-2200:])
    return result.stdout

def common():
    return dict(os.environ, FABRIC_CFG_PATH=str(BASE/'config'), FABRIC_LOGGING_SPEC='warning',
                PATH=str(BIN)+os.pathsep+os.environ['PATH'])

def peer_env(org=1, admin=False):
    orgdir=BASE/f'crypto/peerOrganizations/org{org}.example.com'
    peer=orgdir/f'peers/peer0.org{org}.example.com'
    port=27151+(org-1)*10
    e=common()
    e.update(CORE_PEER_LOCALMSPID=f'Org{org}MSP', CORE_PEER_ID=f'peer0.org{org}.example.com',
      CORE_PEER_ADDRESS=f'127.0.0.1:{port}', CORE_PEER_LISTENADDRESS=f'127.0.0.1:{port}',
      CORE_PEER_CHAINCODEADDRESS=f'127.0.0.1:{port+1}', CORE_PEER_CHAINCODELISTENADDRESS=f'127.0.0.1:{port+1}',
      CORE_PEER_TLS_ENABLED='true', CORE_PEER_TLS_CERT_FILE=str(peer/'tls/server.crt'),
      CORE_PEER_TLS_KEY_FILE=str(peer/'tls/server.key'), CORE_PEER_TLS_ROOTCERT_FILE=str(peer/'tls/ca.crt'),
      CORE_PEER_MSPCONFIGPATH=str(orgdir/f'users/Admin@org{org}.example.com/msp' if admin else peer/'msp'),
      CORE_PEER_GOSSIP_EXTERNALENDPOINT=f'127.0.0.1:{port}', CORE_PEER_GOSSIP_BOOTSTRAP='',
      CORE_PEER_GOSSIP_USELEADERELECTION='false', CORE_PEER_GOSSIP_ORGLEADER='true',
      CORE_PEER_FILESYSTEMPATH=str(BASE/f'data/peer{org}'),
      CORE_LEDGER_SNAPSHOTS_ROOTDIR=str(BASE/f'data/peer{org}/snapshots'),
      CORE_OPERATIONS_LISTENADDRESS=f'127.0.0.1:{27450+org}',
      CORE_VM_ENDPOINT='', GOMAXPROCS='2')
    return e

def orderer_env(i):
    d=BASE/f'crypto/ordererOrganizations/example.com/orderers/orderer{i}.example.com'
    e=common()
    e.update(ORDERER_GENERAL_LISTENADDRESS='127.0.0.1',ORDERER_GENERAL_LISTENPORT=str(27050+i),
      ORDERER_GENERAL_LOCALMSPID='OrdererMSP',ORDERER_GENERAL_LOCALMSPDIR=str(d/'msp'),
      ORDERER_GENERAL_TLS_ENABLED='true',ORDERER_GENERAL_TLS_PRIVATEKEY=str(d/'tls/server.key'),
      ORDERER_GENERAL_TLS_CERTIFICATE=str(d/'tls/server.crt'),ORDERER_GENERAL_TLS_ROOTCAS=str(d/'tls/ca.crt'),
      ORDERER_GENERAL_BOOTSTRAPMETHOD='none',ORDERER_CHANNELPARTICIPATION_ENABLED='true',
      ORDERER_FILELEDGER_LOCATION=str(BASE/f'data/orderer{i}'),
      ORDERER_CONSENSUS_WALDIR=str(BASE/f'data/orderer{i}/wal'),ORDERER_CONSENSUS_SNAPDIR=str(BASE/f'data/orderer{i}/snap'),
      ORDERER_OPERATIONS_LISTENADDRESS=f'127.0.0.1:{27350+i}', ORDERER_ADMIN_LISTENADDRESS=f'127.0.0.1:{27250+i}',
      ORDERER_ADMIN_TLS_ENABLED='true',ORDERER_ADMIN_TLS_CERTIFICATE=str(d/'tls/server.crt'),
      ORDERER_ADMIN_TLS_PRIVATEKEY=str(d/'tls/server.key'),ORDERER_ADMIN_TLS_CLIENTROOTCAS=str(d/'tls/ca.crt'),
      GOMAXPROCS='2')
    return e

def policies(msp, peer=False):
    p={k:{'Type':'Signature','Rule':f"OR('{msp}.{role}')"} for k,role in [('Readers','member'),('Writers','member'),('Admins','admin')]}
    if peer:p['Endorsement']={'Type':'Signature','Rule':f"OR('{msp}.peer')"}
    return p

def prepare():
    BASE.mkdir(parents=True,exist_ok=True,mode=0o700);BASE.chmod(0o700)
    (BASE/'logs').mkdir(exist_ok=True)
    (BASE/'config').mkdir(exist_ok=True)
    for n in ['core.yaml','orderer.yaml']:
        text=(TOOLS/'config'/n).read_text().replace('/opt/hyperledger/ccaas_builder',str(TOOLS/'builders/ccaas'))
        (BASE/'config'/n).write_text(text)
    if not (BASE/'crypto').exists():
        if (BASE/'data').exists(): raise RuntimeError('Fabric MSP missing beside existing ledger; restore backup')
        crypto={'OrdererOrgs':[{'Name':'Orderer','Domain':'example.com','EnableNodeOUs':True,
          'Specs':[{'Hostname':f'orderer{i}','SANS':['127.0.0.1','localhost']} for i in range(5)]}],
          'PeerOrgs':[{'Name':f'Org{i}','Domain':f'org{i}.example.com','EnableNodeOUs':True,
          'Template':{'Count':1,'SANS':['127.0.0.1','localhost']},'Users':{'Count':1}} for i in [1,2]]}
        (BASE/'crypto-config.yaml').write_text(json.dumps(crypto))
        run([BIN/'cryptogen','generate','--config',BASE/'crypto-config.yaml','--output',BASE/'crypto'])
    implicit={k:{'Type':'ImplicitMeta','Rule':rule} for k,rule in [('Readers','ANY Readers'),('Writers','ANY Writers'),('Admins','MAJORITY Admins')]}
    orgs=[]
    for i in [1,2]:
        orgs.append({'Name':f'Org{i}MSP','ID':f'Org{i}MSP','MSPDir':str(BASE/f'crypto/peerOrganizations/org{i}.example.com/msp'),
         'Policies':policies(f'Org{i}MSP',True),'AnchorPeers':[{'Host':'127.0.0.1','Port':27151+(i-1)*10}]})
    orderorg={'Name':'OrdererOrg','ID':'OrdererMSP','MSPDir':str(BASE/'crypto/ordererOrganizations/example.com/msp'),
        'Policies':policies('OrdererMSP'),'OrdererEndpoints':[f'127.0.0.1:{27050+i}' for i in range(5)]}
    consenters=[]
    for i in range(5):
        cert=str(BASE/f'crypto/ordererOrganizations/example.com/orderers/orderer{i}.example.com/tls/server.crt')
        consenters.append({'Host':'127.0.0.1','Port':27050+i,'ClientTLSCert':cert,'ServerTLSCert':cert})
    config={'Profiles':{'TrustLedger':{'Policies':implicit,'Capabilities':{'V2_0':True},
        'Orderer':{'OrdererType':'etcdraft','BatchTimeout':'100ms',
          'BatchSize':{'MaxMessageCount':20,'AbsoluteMaxBytes':'10 MB','PreferredMaxBytes':'512 KB'},
          'Organizations':[orderorg],'Capabilities':{'V2_0':True},
          'Policies':dict(implicit,BlockValidation={'Type':'ImplicitMeta','Rule':'ANY Writers'}),
          'EtcdRaft':{'Consenters':consenters,'Options':{'TickInterval':'500ms','ElectionTick':10,'HeartbeatTick':1,'MaxInflightBlocks':5,'SnapshotIntervalSize':'16 MB'}}},
        'Application':{'Organizations':orgs,'Capabilities':{'V2_5':True},'Policies':dict(implicit,
          LifecycleEndorsement={'Type':'Signature','Rule':"AND('Org1MSP.peer','Org2MSP.peer')"},
          Endorsement={'Type':'Signature','Rule':"AND('Org1MSP.peer','Org2MSP.peer')"})}}}}
    (BASE/'configtx.yaml').write_text(json.dumps(config))
    block=BASE/'identity.block'
    if not block.exists():
        if (BASE/'data').exists(): raise RuntimeError('Fabric genesis missing; refusing to replace network')
        run([BIN/'configtxgen','-profile','TrustLedger','-channelID',CHANNEL,'-outputBlock',block],dict(common(),FABRIC_CFG_PATH=str(BASE)))
    (BASE/'gateway.json').write_text(json.dumps({'root':str(BASE),'channel':CHANNEL,'chaincode':'trustledgeridentity',
        'genesisSha256':hashlib.sha256(block.read_bytes()).hexdigest(),'orderers':5,'version':'3.1.5'}))

def orderer_admin(i):
    d=BASE/f'crypto/ordererOrganizations/example.com/orderers/orderer{i}.example.com/tls'
    return ['-o',f'127.0.0.1:{27250+i}','--ca-file',d/'ca.crt','--client-cert',d/'server.crt','--client-key',d/'server.key']

def package_chaincode():
    connection=json.dumps({'address':'127.0.0.1:27999','dial_timeout':'10s','tls_required':False}).encode()
    def archive(items):
        b=io.BytesIO()
        with tarfile.open(fileobj=b,mode='w:gz') as t:
            for name,data in items:
                m=tarfile.TarInfo(name);m.size=len(data);m.mode=0o644;m.mtime=0;t.addfile(m,io.BytesIO(data))
        return b.getvalue()
    # Keep the first package unchanged: its digest is part of the committed definition.
    p=BASE/'identity-chaincode.tgz'
    if not p.exists(): p.write_bytes(archive([('metadata.json',json.dumps({'path':'','type':'ccaas','label':'identity_1'}).encode()),('code.tar.gz',archive([('connection.json',connection)]))]))
    return p

class Network:
    def __init__(self):self.children=[]
    def spawn(self,name,args,env):
        with (BASE/'logs'/f'{name}.log').open('ab') as out:
            p=subprocess.Popen([str(x) for x in args],cwd=BASE,env=env,stdout=out,stderr=out,start_new_session=True)
        self.children.append(p)
        (BASE/(name+'.pid')).write_text(str(p.pid))
    def start(self):
        prepare_tools()
        prepare()
        ports=[*range(27050,27055),27151,27161,27999]
        if any(open_port(p) for p in ports):raise RuntimeError('Fabric private ports occupied; do not start a second network')
        for i in range(5):self.spawn(f'orderer{i}',[BIN/'orderer'],orderer_env(i))
        for i in [1,2]:self.spawn(f'peer{i}',[BIN/'peer','node','start'],peer_env(i))
        deadline=time.monotonic()+startup_timeout(90)
        while not all(open_port(p) for p in ports[:-1]):
            if any(p.poll() is not None for p in self.children) or time.monotonic()>deadline:raise RuntimeError('Fabric node startup failed; see runtime/fabric/logs')
            time.sleep(.3)
        for i in range(5):
            status=run([BIN/'osnadmin','channel','list',*orderer_admin(i)],common())
            if '"'+CHANNEL+'"' not in status:run([BIN/'osnadmin','channel','join','--channelID',CHANNEL,'--config-block',BASE/'identity.block',*orderer_admin(i)],common())
        for i in [1,2]:
            env=peer_env(i,True)
            if CHANNEL not in run([BIN/'peer','channel','list'],env):run([BIN/'peer','channel','join','-b',BASE/'identity.block'],env)
        package=package_chaincode()
        package_id=run([BIN/'peer','lifecycle','chaincode','calculatepackageid',package],peer_env(1,True)).strip()
        self.spawn('identity-chaincode',[ROOT/'fabric/bin/identity'],dict(common(),CHAINCODE_ID=package_id,CHAINCODE_ADDRESS='127.0.0.1:27999',GOMAXPROCS='2'))
        cafile=BASE/'crypto/ordererOrganizations/example.com/orderers/orderer0.example.com/tls/ca.crt'
        order=['-o','127.0.0.1:27050','--tls','--cafile',cafile]
        for i in [1,2]:
            env=peer_env(i,True)
            installed=json.loads(run([BIN/'peer','lifecycle','chaincode','queryinstalled','--output','json'],env))
            if package_id not in [x['package_id'] for x in installed.get('installed_chaincodes',[])]:run([BIN/'peer','lifecycle','chaincode','install',package],env,180)
        if not (BASE/'deployed.json').exists():
            time.sleep(2)
            for i in [1,2]:run([BIN/'peer','lifecycle','chaincode','approveformyorg',*order,'--channelID',CHANNEL,'--name','trustledgeridentity','--version','1','--package-id',package_id,'--sequence','1'],peer_env(i,True))
            endorsers=[]
            for i in [1,2]:endorsers += ['--peerAddresses',f'127.0.0.1:{27151+(i-1)*10}','--tlsRootCertFiles',BASE/f'crypto/peerOrganizations/org{i}.example.com/peers/peer0.org{i}.example.com/tls/ca.crt']
            run([BIN/'peer','lifecycle','chaincode','commit',*order,'--channelID',CHANNEL,'--name','trustledgeridentity','--version','1','--sequence','1',*endorsers],peer_env(1,True))
            (BASE/'deployed.json').write_text(json.dumps({'packageId':package_id,'channel':CHANNEL,'chaincode':'trustledgeridentity','sequence':1}))
        print('Fabric ready: 5 Raft orderers, 2 organizations, 2 endorsing peers',flush=True)
    def close(self):
        for p in self.children:
            if p.poll() is None:p.terminate()
        deadline=time.monotonic()+25
        for p in reversed(self.children):
            try:p.wait(timeout=max(.1,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:p.kill();p.wait()
