/**
 * ECDH P-256 key management for the selective WebCrypto encryption module:
 * key generation/import/export, multi-recipient validation, KEK derivation,
 * and CEK wrapping. Consumed by the public API in selectiveWebCrypto.ts.
 */

import {
  DOMAIN_PREFIX,
  HKDF_SALT_BYTES,
  SelectiveCryptoError,
  WRAP_IV_BYTES,
} from './selectiveWebCryptoContract';
import type {
  PublicKeyInput,
  RecipientKeyEnvelope,
  RecipientPublicKey,
  RecipientRole,
} from './selectiveWebCryptoContract';
import {
  decodeBase64Url,
  encodeBase64Url,
  encodeWrapAad,
  getCryptoApi,
  randomBytes,
  toArrayBuffer,
  textEncoder,
} from './selectiveWebCryptoPrimitives';

export function assertEcdhP256Key(key: CryptoKey, expectedType: 'public' | 'private'): void {
  if (key.type !== expectedType) {
    throw new SelectiveCryptoError(`Expected ${expectedType} key, got ${key.type}`);
  }
  const alg = key.algorithm as EcKeyAlgorithm;
  if (alg.name !== 'ECDH' || alg.namedCurve !== 'P-256') {
    throw new SelectiveCryptoError(
      `Unsupported key algorithm: expected ECDH P-256, got ${alg.name} (${alg.namedCurve ?? 'unknown'})`
    );
  }
}

export async function generateEcdhKeyPair(extractable = false): Promise<CryptoKeyPair> {
  const { subtle } = getCryptoApi();
  return subtle.generateKey(
    { name: 'ECDH', namedCurve: 'P-256' },
    extractable,
    ['deriveBits']
  );
}

export async function exportPublicKeySpki(publicKey: CryptoKey): Promise<string> {
  assertEcdhP256Key(publicKey, 'public');
  const { subtle } = getCryptoApi();
  const spki = await subtle.exportKey('spki', publicKey);
  return encodeBase64Url(new Uint8Array(spki));
}

export async function importPublicKeySpki(spkiBase64Url: string): Promise<CryptoKey> {
  const { subtle } = getCryptoApi();
  const spkiBytes = decodeBase64Url(spkiBase64Url, 'publicKey');
  try {
    const key = await subtle.importKey(
      'spki',
      toArrayBuffer(spkiBytes),
      { name: 'ECDH', namedCurve: 'P-256' },
      true,
      []
    );
    assertEcdhP256Key(key, 'public');
    return key;
  } catch (err) {
    if (err instanceof SelectiveCryptoError) {
      throw err;
    }
    throw new SelectiveCryptoError('Failed to import SPKI ECDH P-256 public key');
  }
}

export async function exportPrivateKeyPkcs8(privateKey: CryptoKey): Promise<string> {
  assertEcdhP256Key(privateKey, 'private');
  if (!privateKey.extractable) {
    throw new SelectiveCryptoError('Cannot export non-extractable private key');
  }
  const { subtle } = getCryptoApi();
  const pkcs8 = await subtle.exportKey('pkcs8', privateKey);
  return encodeBase64Url(new Uint8Array(pkcs8));
}

export async function importPrivateKeyPkcs8(
  pkcs8Base64Url: string,
  extractable = false
): Promise<CryptoKey> {
  const { subtle } = getCryptoApi();
  const pkcs8Bytes = decodeBase64Url(pkcs8Base64Url, 'privateKey');
  try {
    const key = await subtle.importKey(
      'pkcs8',
      toArrayBuffer(pkcs8Bytes),
      { name: 'ECDH', namedCurve: 'P-256' },
      extractable,
      ['deriveBits']
    );
    assertEcdhP256Key(key, 'private');
    return key;
  } catch (err) {
    if (err instanceof SelectiveCryptoError) {
      throw err;
    }
    throw new SelectiveCryptoError('Failed to import PKCS8 ECDH P-256 private key');
  }
}

async function resolvePublicKey(input: PublicKeyInput): Promise<{ key: CryptoKey; spki: string }> {
  const { subtle } = getCryptoApi();
  if (typeof input === 'string') {
    const key = await importPublicKeySpki(input);
    return { key, spki: input };
  }
  if (typeof CryptoKey !== 'undefined' && input instanceof CryptoKey) {
    assertEcdhP256Key(input, 'public');
    const spki = await exportPublicKeySpki(input);
    return { key: input, spki };
  }
  if (input && typeof input === 'object' && !Array.isArray(input)) {
    try {
      const key = await subtle.importKey(
        'jwk',
        input as JsonWebKey,
        { name: 'ECDH', namedCurve: 'P-256' },
        true,
        []
      );
      assertEcdhP256Key(key, 'public');
      const spki = await exportPublicKeySpki(key);
      return { key, spki };
    } catch {
      throw new SelectiveCryptoError('Failed to import JWK ECDH P-256 public key');
    }
  }
  throw new SelectiveCryptoError('Invalid public key input');
}

export interface ResolvedRecipient {
  recipientId: string;
  role: RecipientRole;
  publicKey: CryptoKey;
  spki: string;
}

export async function validateAndResolveRecipients(
  recipients: RecipientPublicKey[]
): Promise<ResolvedRecipient[]> {
  if (!Array.isArray(recipients) || recipients.length < 2) {
    throw new SelectiveCryptoError(
      'Encryption requires at least two recipients (user key + tenant_admin_recovery key)'
    );
  }

  const seenIds = new Set<string>();
  const userSpkis = new Set<string>();
  const recoverySpkis = new Set<string>();
  const resolved: ResolvedRecipient[] = [];

  for (const entry of recipients) {
    if (!entry || typeof entry.recipientId !== 'string' || entry.recipientId.trim().length === 0) {
      throw new SelectiveCryptoError('Every recipient must have a non-empty recipientId');
    }
    const recipientId = entry.recipientId.trim();
    if (seenIds.has(recipientId)) {
      throw new SelectiveCryptoError(`Duplicate recipientId: ${recipientId}`);
    }
    if (entry.role !== 'user' && entry.role !== 'tenant_admin_recovery') {
      throw new SelectiveCryptoError(`Invalid recipient role for ${recipientId}`);
    }
    seenIds.add(recipientId);

    const { key, spki } = await resolvePublicKey(entry.publicKey);
    if (entry.role === 'user') {
      userSpkis.add(spki);
    } else {
      recoverySpkis.add(spki);
    }
    resolved.push({ recipientId, role: entry.role, publicKey: key, spki });
  }

  if (userSpkis.size === 0) {
    throw new SelectiveCryptoError('At least one "user" recipient key is required');
  }
  if (recoverySpkis.size === 0) {
    throw new SelectiveCryptoError(
      'At least one "tenant_admin_recovery" recipient key is required to prevent data loss'
    );
  }
  for (const spki of userSpkis) {
    if (recoverySpkis.has(spki)) {
      throw new SelectiveCryptoError(
        'Tenant admin recovery key must be distinct from the user device key'
      );
    }
  }

  return resolved;
}

export async function deriveKek(
  ecdhPrivateKey: CryptoKey,
  ecdhPublicKey: CryptoKey,
  salt: Uint8Array,
  recipientId: string,
  role: RecipientRole,
  usage: 'wrapKey' | 'unwrapKey'
): Promise<CryptoKey> {
  const { subtle } = getCryptoApi();
  const sharedBits = await subtle.deriveBits(
    { name: 'ECDH', public: ecdhPublicKey },
    ecdhPrivateKey,
    256
  );
  const hkdfKey = await subtle.importKey('raw', sharedBits, 'HKDF', false, ['deriveKey']);
  const info = textEncoder.encode(`${DOMAIN_PREFIX}|kek|${recipientId}|${role}`);
  return subtle.deriveKey(
    {
      name: 'HKDF',
      hash: 'SHA-256',
      salt: toArrayBuffer(salt),
      info: toArrayBuffer(info),
    },
    hkdfKey,
    { name: 'AES-GCM', length: 256 },
    false,
    [usage]
  );
}

export async function wrapCekForRecipient(
  cek: CryptoKey,
  recipient: ResolvedRecipient,
  contextAad: Uint8Array
): Promise<RecipientKeyEnvelope> {
  const { subtle } = getCryptoApi();
  const ephemeral = await generateEcdhKeyPair(false);
  const salt = randomBytes(HKDF_SALT_BYTES);
  const wrapIv = randomBytes(WRAP_IV_BYTES);
  const kek = await deriveKek(
    ephemeral.privateKey,
    recipient.publicKey,
    salt,
    recipient.recipientId,
    recipient.role,
    'wrapKey'
  );
  const wrapAad = encodeWrapAad(recipient.recipientId, recipient.role, contextAad);
  const wrappedBuffer = await subtle.wrapKey('raw', cek, kek, {
    name: 'AES-GCM',
    iv: toArrayBuffer(wrapIv),
    additionalData: toArrayBuffer(wrapAad),
  });
  const ephemeralPublicKey = await exportPublicKeySpki(ephemeral.publicKey);
  return {
    recipientId: recipient.recipientId,
    role: recipient.role,
    ephemeralPublicKey,
    salt: encodeBase64Url(salt),
    wrapIv: encodeBase64Url(wrapIv),
    wrappedKey: encodeBase64Url(new Uint8Array(wrappedBuffer)),
  };
}
