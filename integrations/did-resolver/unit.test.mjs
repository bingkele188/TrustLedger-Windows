import test from 'node:test';
import assert from 'node:assert/strict';
import { Resolver } from 'did-resolver';
import { getResolver, verifyControlProof } from './index.mjs';
const did=`did:trustledger:${'a'.repeat(64)}:identity:12345678-1234-4321-abcd-123456789abc`;
const success=()=>({didResolutionMetadata:{},didDocument:{id:did},didDocumentMetadata:{versionId:'1',deactivated:false}});
const response=(body,status=200)=>({status,ok:status===200,json:async()=>body});
test('DIF Resolver routes a real method identifier through the driver',async()=>{
 let seen;
 const resolver=new Resolver(getResolver({fetch:async(url,options)=>{seen={url,options};return response(success());}}),{cache:false});
 const result=await resolver.resolve(did);
 assert.equal(result.didDocument.id,did);assert.equal(seen.url.pathname,`/1.0/identifiers/${encodeURIComponent(did)}`);
 assert.equal(seen.options.redirect,'error');assert.ok(seen.options.signal);
});
test('versionId is forwarded without allowing arbitrary server URLs',async()=>{
 let seen;
 const resolver=new Resolver(getResolver({fetch:async(url)=>{seen=url;return response(success());}}));
 await resolver.resolve(`${did}?versionId=3`);assert.equal(seen.searchParams.get('versionId'),'3');
 assert.equal(seen.origin,'http://127.0.0.1:4192');
});
for(const suffix of ['/path','#key-1','?service=https://example.com','?versionId=1&versionId=2'])
 test(`unsupported DID URL options are rejected: ${suffix}`,async()=>{
  const resolver=new Resolver(getResolver({fetch:async()=>{throw Error('must not fetch');}}));
  assert.ok((await resolver.resolve(did+suffix)).didResolutionMetadata.error);
 });
test('conflicting historical selectors are rejected',async()=>{
 const resolver=new Resolver(getResolver({fetch:async()=>{throw Error('must not fetch');}}));
 assert.equal((await resolver.resolve(`${did}?versionId=1`,{versionId:'2'})).didResolutionMetadata.error,'invalidOptions');
});
test('unsupported representation is explicit',async()=>{
 const resolver=new Resolver(getResolver());
 assert.equal((await resolver.resolve(did,{accept:'application/did+cbor'})).didResolutionMetadata.error,'representationNotSupported');
});
test('authentication failures do not disclose existence',async()=>{
 for(const status of [401,403]) {
  const resolver=new Resolver(getResolver({fetch:async()=>response({},status)}));
  const result=await resolver.resolve(did);assert.equal(result.didResolutionMetadata.error,'notFound');assert.equal(result.didDocument,null);
 }
});
test('network failure cannot return a successful cached document',async()=>{
 const resolver=new Resolver(getResolver({fetch:async()=>{throw Error('offline');}}),{cache:false});
 assert.equal((await resolver.resolve(did)).didResolutionMetadata.error,'internalError');
});
test('malformed metadata and wrong subject fail closed',async()=>{
 const values=[{}, {...success(),didDocument:{id:'did:example:wrong'}}, {...success(),didResolutionMetadata:null},
  {...success(),didDocumentMetadata:{versionId:1}}, {...success(),didDocumentMetadata:{deactivated:'false'}},
  {...success(),didDocument:null}];
 for(const value of values) {
  const resolver=new Resolver(getResolver({fetch:async()=>response(value)}));
  assert.equal((await resolver.resolve(did)).didResolutionMetadata.error,'internalError');
 }
});
test('non-loopback HTTP endpoint is refused',()=>assert.throws(()=>getResolver({baseUrl:'http://example.com'})));
test('control-proof policy cannot authenticate a different subject',async()=>{
 const nonce='random_challenge_123456';
 await assert.rejects(verifyControlProof('signed-token',{audience:'urn:example:verifier',nonce,
  resolver:{resolve:async()=>success()},
  verifyJWT:async()=>({issuer:did,payload:{sub:'did:example:someone-else',nonce,purpose:'urn:trustledger:did-control-proof'}})}));
});
test('control-proof policy bypasses caches and enforces token expiry without extra grace',async()=>{
 const nonce='random_challenge_123456';let seen;
 const result=await verifyControlProof('signed-token',{audience:'urn:example:verifier',nonce,
  resolver:{resolve:async(_did,options)=>{assert.equal(options.cache,false);return success();}},
  verifyJWT:async(_jwt,options)=>{seen=options;await options.resolver.resolve(did,{cache:true});return {issuer:did,payload:{sub:did,nonce,purpose:'urn:trustledger:did-control-proof'}};}});
 assert.equal(result.issuer,did);assert.equal(seen.skewTime,0);assert.equal(seen.proofPurpose,'authentication');
});
