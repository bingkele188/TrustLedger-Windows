/** Real authenticated HTTP + Fabric/FISCO acceptance; creates one isolated identity. */
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { createHash, randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { Resolver } from 'did-resolver';
import { verifyJWT, extractPublicKeyBytes } from 'did-jwt';
import { secp256k1 } from '@noble/curves/secp256k1.js';
import jsonld from 'jsonld';
import { getResolver, verifyControlProof } from './index.mjs';

const root = new URL('../../', import.meta.url);
const base = process.env.TRUSTLEDGER_URL || 'http://127.0.0.1:4192';
assert(['127.0.0.1', 'localhost'].includes(new URL(base).hostname), 'Acceptance runs only against a local instance');
const credentials = JSON.parse(await readFile(new URL('runtime/acceptance-credentials.json', root)));
const report = { checkedAt: new Date().toISOString(), baseUrl: base, dependencies: { 'did-resolver': '6.0.0', 'did-jwt': '9.0.3', jsonld: '9.0.0' }, checks: [] };
async function pass(name, details) {
  report.checks.push({ case: name, result: 'PASS', ...(details ? { details } : {}) });
  await writeFile(new URL('docs/evidence/did-interop-live.json', root), JSON.stringify(report, null, 2));
  console.log('PASS', name);
}
class Session {
  cookies = new Map(); token;
  fetch = async (url, options = {}) => {
    const headers = new Headers(options.headers);
    headers.set('Cookie', [...this.cookies].map(([k,v]) => `${k}=${v}`).join('; '));
    if (options.method && options.method !== 'GET' && this.token) headers.set('X-CSRF-TOKEN', this.token);
    const response = await fetch(new URL(url, base), { ...options, headers, redirect: 'error' });
    for (const c of response.headers.getSetCookie()) {
      const [pair] = c.split(';'); const at = pair.indexOf('=');
      this.cookies.set(pair.slice(0, at), pair.slice(at + 1));
    }
    return response;
  };
  async request(path, method = 'GET', body, expected = 200) {
    const response = await this.fetch(path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
    const text = await response.text(); const data = text ? JSON.parse(text) : null;
    assert.equal(response.status, expected, `${method} ${path}: ${JSON.stringify(data).slice(0,300)}`);
    return data;
  }
  async login(role) {
    this.token = (await this.request('/api/csrf')).token;
    await this.request('/api/login', 'POST', credentials[role]);
    this.token = (await this.request('/api/csrf')).token;
  }
}
const admin = new Session(), reviewer = new Session();
await admin.login('admin'); await reviewer.login('reviewer');
const resolver = new Resolver(getResolver({ baseUrl: base, fetch: admin.fetch }), { cache: false });
const executions = [], expectedOutcomes = {};
function vector(fn, did, options, output, outcome = 'successfulOutcome') {
  (expectedOutcomes[outcome] ||= []).push(executions.length);
  executions.push({ function: fn, input: { did, resolutionOptions: options }, output });
}
async function ready(id, state = 'ACTIVE') {
  const deadline = Date.now() + 150000;
  while (Date.now() < deadline) {
    const row = await admin.request('/api/identities/' + id);
    if (row.state === state && !row.pending_operation) return row;
    await new Promise(r => setTimeout(r,700));
  }
  throw new Error('Identity did not confirm on both ledgers in time');
}
const resolveApi = (did, suffix = '') => admin.request('/api/identities/resolve?did=' + encodeURIComponent(did) + suffix);
const representation = did => admin.request('/api/identities/resolve-representation?did=' + encodeURIComponent(did));
try {
  const stamp = Date.now();
  const sw = await admin.request('/api/software', 'POST', { name: 'DID 互操作验收 ' + stamp, slug: 'did-interop-' + stamp, ecosystem: 'Node.js', description: 'Third-party DID resolver and ES256K verification' });
  let row = await ready(sw.id); const did = row.did;
  const first = await resolver.resolve(did), sourceHash = row.document_hash;
  assert.equal(first.didDocument.id, did); assert.equal(first.didDocumentMetadata.versionId, '1');
  assert.equal(first.didDocumentMetadata.chainVerification, 'MATCH');
  assert.equal(first.didDocument.verificationMethod[0].type, 'JsonWebKey2020');
  assert.equal(first.didDocument.verificationMethod[0].publicKeyJwk.crv, 'secp256k1');
  assert(!('@context' in first.didDocument)); assert(!('contentType' in first.didResolutionMetadata));
  vector('resolve', did, {}, first);
  await pass('DIF did-resolver resolves a live dual-chain identity with JWK and string versionId', { did, sourceHash });

  const rawResponse = await admin.fetch('/1.0/identifiers/' + encodeURIComponent(did), { headers: { Accept: 'application/did+json' } });
  assert.equal(rawResponse.status,200); assert(rawResponse.headers.get('content-type').startsWith('application/did+json'));
  assert(rawResponse.headers.get('cache-control').includes('no-store')); assert.deepEqual(await rawResponse.json(), first.didDocument);
  assert.equal((await admin.fetch('/1.0/identifiers/' + encodeURIComponent(did), { headers: { Accept: 'text/html' } })).status,406);
  assert.equal((await fetch(base + '/1.0/identifiers/' + encodeURIComponent(did))).status,401);
  const rep = await representation(did); assert.deepEqual(JSON.parse(rep.didDocumentStream),first.didDocument);
  vector('resolveRepresentation',did,{accept:'application/did+json'},rep);
  const unsupported = await admin.request('/api/identities/resolve-representation?did='+encodeURIComponent(did)+'&accept=application%2Fdid%2Bld%2Bjson');
  assert.equal(unsupported.didResolutionMetadata.error,'representationNotSupported'); assert.equal(unsupported.didDocumentStream,'');
  await pass('HTTP binding negotiates JSON representation, protects access, and rejects unsupported representations');

  const contextManifest = JSON.parse(await readFile(new URL('./contexts/manifest.json',import.meta.url)));
  const loader = async url => {
    const item = contextManifest.find(x => x.url === url); assert(item, 'Unpinned JSON-LD context: '+url);
    const bytes = await readFile(new URL('./contexts/'+item.file,import.meta.url));
    assert.equal(createHash('sha256').update(bytes).digest('hex'),item.sha256);
    return { contextUrl:null,documentUrl:url,document:JSON.parse(bytes) };
  };
  const expanded = await jsonld.expand(row.document,{documentLoader:loader,safe:true});
  assert.equal(expanded[0]['@id'],did); assert(expanded[0]['https://schema.org/name']);
  assert(expanded[0]['https://schema.org/description']); assert(expanded[0]['https://w3id.org/security#authenticationMethod']);
  await pass('Independent JSON-LD 1.1 safe expansion preserves identity, key relationships and extension fields', { contexts:contextManifest });

  const audience='urn:trustledger:interop-verifier', nonce=randomUUID().replaceAll('-','');
  const proof = await admin.request('/api/identities/'+sw.id+'/proof','POST',{audience,nonce});
  const options = { resolver,verifyJWT,audience,nonce };
  const checked = await verifyControlProof(proof.jwt,options); assert.equal(checked.issuer,did);
  await assert.rejects(verifyJWT(proof.jwt,{resolver,audience,proofPurpose:'authentication',skewTime:0,policies:{now:proof.expiresAt+1}}));
  await pass('did-jwt verifies a real application ES256K signature using the resolved public JWK');
  const parts = proof.jwt.split('.');
  const badPayload = JSON.parse(Buffer.from(parts[1],'base64url')); badPayload.sub='did:example:tampered';
  await assert.rejects(verifyControlProof([parts[0],Buffer.from(JSON.stringify(badPayload)).toString('base64url'),parts[2]].join('.'),options));
  const sig = Buffer.from(parts[2],'base64url'); sig[0]^=1;
  await assert.rejects(verifyControlProof([parts[0],parts[1],sig.toString('base64url')].join('.'),options));
  await assert.rejects(verifyControlProof(proof.jwt,{...options,audience:'urn:wrong:audience'}));
  await assert.rejects(verifyControlProof(proof.jwt,{...options,nonce:randomUUID().replaceAll('-','')}));
  const none = Buffer.from(JSON.stringify({alg:'none',typ:'JWT'})).toString('base64url')+'.'+parts[1]+'.';
  await assert.rejects(verifyControlProof(none,options));
  await reviewer.request('/api/identities/'+sw.id+'/proof','POST',{audience,nonce},403);
  await admin.request('/api/identities/'+sw.id+'/proof','POST',{audience,nonce:'weak'},400);
  await pass('Tampered payload/signature, wrong audience/challenge, alg none and unauthorized signing are rejected');

  const legacyBefore = JSON.parse(await readFile(new URL('docs/evidence/did-legacy-before.json',root)));
  const legacyDid = legacyBefore.didDocument.id;
  const legacy = await resolver.resolve(legacyDid);
  assert(legacy.didDocumentMetadata.legacyKeyRepresentationNormalized);
  const legacySource=JSON.parse(await readFile(new URL('docs/evidence/did-legacy-source-before.json',root)));
  assert.equal(legacy.didDocumentMetadata.sourceDocumentHash, legacySource.documentHash);
  const legacyRow=await admin.request('/api/identities/'+legacyDid.split(':').at(-1));
  assert.equal(legacyRow.document_hash,legacySource.documentHash);
  assert.equal(legacyRow.document.verificationMethod[0].publicKeyHex,legacySource.publicKeyHex);
  const legacyKey = extractPublicKeyBytes(legacy.didDocument.verificationMethod[0]);
  secp256k1.Point.fromBytes(legacyKey.keyBytes);
  const legacyRep = await representation(legacyDid);
  vector('resolve',legacyDid,{},legacy); vector('resolveRepresentation',legacyDid,{accept:'application/did+json'},legacyRep);
  await pass('Legacy raw key resolves as an equivalent standard JWK without changing its anchored source hash', { did:legacyDid,sourceHash:legacy.didDocumentMetadata.sourceDocumentHash });

  await admin.request('/api/identities/'+sw.id+'/document','POST',{revision:row.revision,description:'Updated with interoperable representation'}); row=await ready(sw.id);
  assert.equal((await resolver.resolve(did)).didDocumentMetadata.versionId,'2');
  const cached = new Resolver(getResolver({baseUrl:base,fetch:admin.fetch}),{cache:true}); await cached.resolve(did);
  await admin.request('/api/identities/'+sw.id+'/rotate','POST',{revision:row.revision,description:'Rotate for interoperability acceptance'}); row=await ready(sw.id);
  const rotated=await resolver.resolve(did); assert.equal(rotated.didDocumentMetadata.versionId,'3');
  assert.notDeepEqual(rotated.didDocument.verificationMethod[0].publicKeyJwk,first.didDocument.verificationMethod[0].publicKeyJwk);
  await assert.rejects(verifyControlProof(proof.jwt,options));
  await assert.rejects(verifyControlProof(proof.jwt,{...options,resolver:cached}));
  const rotatedProof=await admin.request('/api/identities/'+sw.id+'/proof','POST',{audience,nonce});
  await verifyControlProof(rotatedProof.jwt,options);
  await pass('Updates and rotation resolve live; old keys are rejected even when the caller has cached a previous document');

  const historical=await resolver.resolve(did+'?versionId=1'); assert.deepEqual(historical.didDocument,first.didDocument);
  assert.equal(historical.didDocumentMetadata.sourceDocumentHash,sourceHash);
  const historicalVerifier={resolve:()=>resolver.resolve(did,{versionId:'1',cache:false})};
  await verifyJWT(proof.jwt,{resolver:historicalVerifier,audience,proofPurpose:'authentication'});
  const historicalApi=await resolveApi(did,'&versionId=1');
  assert.deepEqual(historicalApi,historical);
  // Core resolve takes a bare DID plus options. The DIF driver's DID URL handling
  // above is tested separately and must not be mislabeled as a Core resolve input.
  vector('resolve',did,{versionId:'1'},historicalApi);
  await pass('Historical version resolves against both ledgers and independently verifies the historical signature');

  const method={didMethod:'did:trustledger',implementation:'TrustLedger 2.2 local method',implementer:'TrustLedger course project',supportedContentTypes:['application/did+json'],dids:[did,legacyDid],didParameters:{versionId:did+'?versionId=1'}};
  for(const [key,value,repr] of [[did,first,rep],[legacyDid,legacy,legacyRep]])method[key]={didDocumentDataModel:{properties:value.didDocument},'application/did+json':{didDocumentDataModel:{representationSpecificEntries:{}},representation:repr.didDocumentStream,didDocumentMetadata:value.didDocumentMetadata,didResolutionMetadata:repr.didResolutionMetadata}};

  await admin.request('/api/identities/'+sw.id+'/deactivate','POST',{revision:row.revision,description:''}); row=await ready(sw.id,'DEACTIVATED');
  const inactive=await resolver.resolve(did); assert.equal(inactive.didDocumentMetadata.deactivated,true);
  assert.equal((await admin.fetch('/1.0/identifiers/'+encodeURIComponent(did),{headers:{Accept:'application/did+json'}})).status,410);
  await assert.rejects(verifyControlProof(rotatedProof.jwt,options));
  await admin.request('/api/identities/'+sw.id+'/proof','POST',{audience,nonce},409);
  vector('resolve',did,{},inactive,'deactivatedOutcome');
  assert.equal((await resolver.resolve(did+'?versionId=1')).didDocumentMetadata.deactivated,true);
  await pass('Deactivation blocks new proofs and current proof acceptance while retaining historical resolution');
  for(const [query,error,outcome] of [['invalid','invalidDid','invalidDidErrorOutcome'],['did:example:test','methodNotSupported','methodNotSupportedErrorOutcome'],['did:trustledger:'+'0'.repeat(64)+':identity:'+randomUUID(),'notFound','notFoundErrorOutcome']]){
    const actual=await resolveApi(query); assert.equal(actual.didResolutionMetadata.error,error); assert.equal(actual.didDocument,null); assert.deepEqual(actual.didDocumentMetadata,{}); vector('resolve',query,{},actual,outcome);
  }
  assert.equal((await resolver.resolve(did+'?versionId=0')).didResolutionMetadata.error,'invalidOptions');
  assert.equal((await resolver.resolve(did+'?versionId=999')).didResolutionMetadata.error,'notFound');
  await pass('Live resolution errors and invalid/missing historical versions return consistent error envelopes');
  await writeFile(new URL('docs/evidence/did-w3c-fixtures.json',root),JSON.stringify({capturedAt:new Date().toISOString(),source:'Actual authenticated HTTP responses, not fabricated fixtures',didMethods:[method],resolvers:[{didMethod:method.didMethod,implementation:method.implementation,implementer:method.implementer,executions,expectedOutcomes}]},null,2));
  report.completedAt=new Date().toISOString();report.success=true;
  await writeFile(new URL('docs/evidence/did-interop-live.json',root),JSON.stringify(report,null,2));
} catch(error){
  report.success=false;report.failure=String(error);await writeFile(new URL('docs/evidence/did-interop-live.json',root),JSON.stringify(report,null,2));throw error;
} finally {
  await admin.request('/api/logout','POST',undefined,204);await reviewer.request('/api/logout','POST',undefined,204);
}
