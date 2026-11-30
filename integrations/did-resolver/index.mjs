/** Method driver for the upstream DIF did-resolver package. Authentication is supplied by caller. */
export function getResolver({ baseUrl = 'http://127.0.0.1:4192', fetch: fetcher = globalThis.fetch, headers = {} } = {}) {
  const base = new URL(baseUrl);
  if (base.protocol !== 'https:' && !(base.protocol === 'http:' && ['127.0.0.1', '[::1]', 'localhost'].includes(base.hostname)))
    throw new Error('Resolver requires HTTPS or a loopback HTTP endpoint');
  const error = (code) => ({ didResolutionMetadata: { error: code }, didDocument: null, didDocumentMetadata: {} });
  return { trustledger: async (did, parsed, _resolver, options = {}) => {
    if (options.accept && options.accept !== 'application/did+json') return error('representationNotSupported');
    if (parsed.path || parsed.fragment) return error('invalidDid');
    const query = new URLSearchParams(parsed.query || '');
    if ([...query.keys()].some(key => key !== 'versionId') || query.getAll('versionId').length > 1) return error('invalidOptions');
    const version = options.versionId ?? query.get('versionId');
    if (options.versionId && query.has('versionId') && options.versionId !== query.get('versionId')) return error('invalidOptions');
    const endpoint = new URL(`/1.0/identifiers/${encodeURIComponent(parsed.did)}`, base);
    if (version != null) endpoint.searchParams.set('versionId', version);
    try {
      const response = await fetcher(endpoint, { headers: { ...headers, Accept: 'application/json' }, redirect: 'error', signal: AbortSignal.timeout(12000) });
      if (response.status === 401 || response.status === 403) return error('notFound');
      const result = await response.json();
      const object = (value) => value && typeof value === 'object' && !Array.isArray(value);
      if (!result || !object(result.didResolutionMetadata) || !('didDocument' in result) || !object(result.didDocumentMetadata)) return error('internalError');
      if (result.didDocument == null && !result.didResolutionMetadata.error) return error('internalError');
      if (result.didDocument != null && (!object(result.didDocument) || result.didResolutionMetadata.error)) return error('internalError');
      if (result.didDocumentMetadata.versionId !== undefined && typeof result.didDocumentMetadata.versionId !== 'string') return error('internalError');
      if (result.didDocumentMetadata.deactivated !== undefined && typeof result.didDocumentMetadata.deactivated !== 'boolean') return error('internalError');
      if (!response.ok && !result.didResolutionMetadata.error) return error('internalError');
      if (result.didDocument && result.didDocument.id !== parsed.did) return error('internalError');
      return result;
    } catch { return error('internalError'); }
  } };
}

/** Purpose-bound proof policy, wrapping the third-party verifier supplied by the consumer. */
export async function verifyControlProof(jwt, { resolver, verifyJWT, audience, nonce }) {
  if (typeof audience !== 'string' || typeof nonce !== 'string' || nonce.length < 16)
    throw new Error('Expected audience and a fresh challenge are required');
  const fresh = { resolve: (did, options) => resolver.resolve(did, { ...options, cache: false }) };
  const checked = await verifyJWT(jwt, { resolver: fresh, audience, proofPurpose: 'authentication', skewTime: 0 });
  if (checked.payload.sub !== checked.issuer || checked.payload.purpose !== 'urn:trustledger:did-control-proof' || checked.payload.nonce !== nonce)
    throw new Error('Proof purpose or challenge mismatch');
  const current = await fresh.resolve(checked.issuer);
  if (current.didResolutionMetadata.error || current.didDocumentMetadata.deactivated === true)
    throw new Error('Identity is unavailable or deactivated');
  return checked;
}
