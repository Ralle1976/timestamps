/**
 * Low-level primitives for the selective WebCrypto encryption module: WebCrypto
 * environment access, randomness, base64url codecs, and AAD encoding. Pure
 * helpers on top of the contract layer — no key management logic here.
 */

import { CONTENT_CIPHER, DOMAIN_PREFIX, SelectiveCryptoError } from './selectiveWebCryptoContract';
import type { EncryptionContext, RecipientRole } from './selectiveWebCryptoContract';

export const textEncoder = new TextEncoder();
export const textDecoder = new TextDecoder('utf-8', { fatal: true });

export function getCryptoApi(): Crypto {
  const api = globalThis.crypto;
  if (!api || !api.subtle || typeof api.getRandomValues !== 'function') {
    throw new SelectiveCryptoError(
      'WebCrypto API (crypto.subtle + getRandomValues) is unavailable in this environment'
    );
  }
  return api;
}

export function randomBytes(length: number): Uint8Array {
  const buf = new Uint8Array(length);
  getCryptoApi().getRandomValues(buf);
  return buf;
}

export function toArrayBuffer(bytes: Uint8Array): ArrayBuffer {
  const copy = new Uint8Array(bytes.byteLength);
  copy.set(bytes);
  return copy.buffer;
}

export function encodeBase64Url(bytes: Uint8Array): string {
  if (typeof Buffer !== 'undefined') {
    return Buffer.from(bytes).toString('base64url');
  }
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

export function decodeBase64Url(encoded: string, label: string): Uint8Array {
  if (typeof encoded !== 'string' || encoded.length === 0 || !/^[A-Za-z0-9_-]+$/.test(encoded)) {
    throw new SelectiveCryptoError(`Invalid base64url encoding for ${label}`);
  }
  if (typeof Buffer !== 'undefined') {
    const buf = Buffer.from(encoded, 'base64url');
    // Verify canonical unpadded round-trip to reject malformed trailing bits.
    if (buf.toString('base64url') !== encoded) {
      throw new SelectiveCryptoError(`Non-canonical base64url encoding for ${label}`);
    }
    return new Uint8Array(buf);
  }
  const padded = encoded.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((encoded.length + 3) % 4);
  let binary: string;
  try {
    binary = atob(padded);
  } catch {
    // `atob` throws a raw DOMException, e.g. for a length no payload can have
    throw new SelectiveCryptoError(`Invalid base64url encoding for ${label}`);
  }
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    out[i] = binary.charCodeAt(i);
  }
  // Forgiving `atob` ignores the padding bits of the last character, so the
  // same round-trip check as above is what keeps a key spelling canonical.
  if (encodeBase64Url(out) !== encoded) {
    throw new SelectiveCryptoError(`Non-canonical base64url encoding for ${label}`);
  }
  return out;
}

export function normalizeContext(context?: EncryptionContext): EncryptionContext | undefined {
  if (!context) {
    return undefined;
  }
  const normalized: EncryptionContext = {};
  const keys: (keyof EncryptionContext)[] = ['contentType', 'resourceId', 'resourceType', 'tenantId'];
  for (const key of keys) {
    const raw = context[key];
    if (raw === undefined) {
      continue;
    }
    if (typeof raw !== 'string' || raw.trim().length === 0) {
      throw new SelectiveCryptoError(`EncryptionContext.${key} must be a non-empty string`);
    }
    normalized[key] = raw.trim();
  }
  return Object.keys(normalized).length > 0 ? normalized : undefined;
}

export function encodeContextAad(context?: EncryptionContext): Uint8Array {
  const normalized = normalizeContext(context);
  const canonical = normalized
    ? JSON.stringify({
        contentType: normalized.contentType ?? null,
        resourceId: normalized.resourceId ?? null,
        resourceType: normalized.resourceType ?? null,
        tenantId: normalized.tenantId ?? null,
      })
    : '{}';
  return textEncoder.encode(`${DOMAIN_PREFIX}|${CONTENT_CIPHER}|${canonical}`);
}

export function encodeWrapAad(recipientId: string, role: RecipientRole, contextAad: Uint8Array): Uint8Array {
  const header = textEncoder.encode(`${DOMAIN_PREFIX}|wrap-aad|${recipientId}|${role}|`);
  const combined = new Uint8Array(header.length + contextAad.length);
  combined.set(header, 0);
  combined.set(contextAad, header.length);
  return combined;
}
