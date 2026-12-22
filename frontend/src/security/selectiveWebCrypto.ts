/**
 * Selective WebCrypto End-to-End Content Encryption (ADR-001, Pillar 3).
 * See `docs/adr/ADR-001-isolation-architecture.md`.
 *
 * Pure WebCrypto (`AES-256-GCM` + `ECDH P-256` + `HKDF-SHA256`) encryption for
 * sensitive Bauakte attachments and confidential notes.
 *
 * Mandatory Multi-Recipient Escrow Invariant:
 * Every encrypted envelope MUST carry BOTH:
 * 1. At least one `'user'` (passkey/device) recipient key envelope, AND
 * 2. At least one `'tenant_admin_recovery'` recipient key envelope
 * so tenant data remains recoverable if an employee loses their smartphone.
 */

import {
  CONTENT_CIPHER, CONTENT_IV_BYTES, ENVELOPE_VERSION, HKDF_SALT_BYTES,
  KEY_DERIVATION, MIN_GCM_TAG_BYTES, SelectiveCryptoError, WRAP_IV_BYTES,
} from './selectiveWebCryptoContract';
import type {
  DecryptOptions, EncryptedPayloadEnvelope, EncryptionContext,
  EncryptOptions, RecipientKeyEnvelope,
} from './selectiveWebCryptoContract';
import {
  decodeBase64Url, encodeBase64Url, encodeContextAad, encodeWrapAad,
  getCryptoApi, normalizeContext, randomBytes, toArrayBuffer,
  textDecoder, textEncoder,
} from './selectiveWebCryptoPrimitives';
import {
  assertEcdhP256Key, deriveKek, importPublicKeySpki,
  validateAndResolveRecipients, wrapCekForRecipient,
} from './selectiveWebCryptoKeys';

export {
  ENVELOPE_VERSION, CONTENT_CIPHER, KEY_DERIVATION, SelectiveCryptoError,
} from './selectiveWebCryptoContract';
export type {
  RecipientRole, PublicKeyInput, RecipientPublicKey, EncryptionContext,
  RecipientKeyEnvelope, EncryptedPayloadEnvelope, EncryptOptions, DecryptOptions,
} from './selectiveWebCryptoContract';
export {
  generateEcdhKeyPair, exportPublicKeySpki, importPublicKeySpki,
  exportPrivateKeyPkcs8, importPrivateKeyPkcs8,
} from './selectiveWebCryptoKeys';

export function verifyEnvelopeStructure(raw: unknown): EncryptedPayloadEnvelope {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
    throw new SelectiveCryptoError('Encrypted payload must be an object');
  }
  const obj = raw as Record<string, unknown>;
  if (obj.version !== ENVELOPE_VERSION) {
    throw new SelectiveCryptoError(`Unsupported envelope version: ${String(obj.version)}`);
  }
  if (obj.cipher !== CONTENT_CIPHER || obj.kdf !== KEY_DERIVATION) {
    throw new SelectiveCryptoError('Unsupported cipher or key derivation suite');
  }

  const ivBytes = decodeBase64Url(String(obj.iv ?? ''), 'envelope.iv');
  if (ivBytes.length !== CONTENT_IV_BYTES) {
    throw new SelectiveCryptoError('Invalid AES-GCM IV length');
  }
  const ciphertextBytes = decodeBase64Url(String(obj.ciphertext ?? ''), 'envelope.ciphertext');
  if (ciphertextBytes.length < MIN_GCM_TAG_BYTES) {
    throw new SelectiveCryptoError('Ciphertext is shorter than the GCM authentication tag');
  }

  const normalizedContext = normalizeContext(obj.context as EncryptionContext | undefined);

  if (!Array.isArray(obj.recipients) || obj.recipients.length < 2) {
    throw new SelectiveCryptoError('Envelope must contain at least two recipient key envelopes');
  }

  let hasUser = false;
  let hasRecovery = false;
  const seenIds = new Set<string>();
  const validatedRecipients: RecipientKeyEnvelope[] = [];

  for (const item of obj.recipients) {
    if (!item || typeof item !== 'object' || Array.isArray(item)) {
      throw new SelectiveCryptoError('Invalid recipient key envelope entry');
    }
    const r = item as Record<string, unknown>;
    if (typeof r.recipientId !== 'string' || r.recipientId.trim().length === 0) {
      throw new SelectiveCryptoError('Recipient envelope missing recipientId');
    }
    const recipientId = r.recipientId.trim();
    if (seenIds.has(recipientId)) {
      throw new SelectiveCryptoError(`Duplicate recipientId in envelope: ${recipientId}`);
    }
    seenIds.add(recipientId);

    if (r.role !== 'user' && r.role !== 'tenant_admin_recovery') {
      throw new SelectiveCryptoError(`Invalid recipient role in envelope: ${String(r.role)}`);
    }
    if (r.role === 'user') hasUser = true;
    if (r.role === 'tenant_admin_recovery') hasRecovery = true;

    const ephemeralPublicKey = String(r.ephemeralPublicKey ?? '');
    decodeBase64Url(ephemeralPublicKey, 'recipient.ephemeralPublicKey');
    const saltBytes = decodeBase64Url(String(r.salt ?? ''), 'recipient.salt');
    if (saltBytes.length < HKDF_SALT_BYTES) {
      throw new SelectiveCryptoError('Invalid HKDF salt length');
    }
    const wrapIvBytes = decodeBase64Url(String(r.wrapIv ?? ''), 'recipient.wrapIv');
    if (wrapIvBytes.length !== WRAP_IV_BYTES) {
      throw new SelectiveCryptoError('Invalid wrap IV length');
    }
    const wrappedKeyBytes = decodeBase64Url(String(r.wrappedKey ?? ''), 'recipient.wrappedKey');
    if (wrappedKeyBytes.length < 32 + MIN_GCM_TAG_BYTES) {
      throw new SelectiveCryptoError('Invalid wrapped CEK length');
    }

    validatedRecipients.push({
      recipientId,
      role: r.role,
      ephemeralPublicKey,
      salt: String(r.salt),
      wrapIv: String(r.wrapIv),
      wrappedKey: String(r.wrappedKey),
    });
  }

  if (!hasUser || !hasRecovery) {
    throw new SelectiveCryptoError(
      'Envelope violates dual-escrow invariant (requires both user and tenant_admin_recovery)'
    );
  }

  return {
    version: ENVELOPE_VERSION,
    cipher: CONTENT_CIPHER,
    kdf: KEY_DERIVATION,
    iv: String(obj.iv),
    ciphertext: String(obj.ciphertext),
    ...(normalizedContext ? { context: normalizedContext } : {}),
    recipients: validatedRecipients,
  };
}

export async function encryptBytes(
  plaintext: Uint8Array | ArrayBuffer,
  options: EncryptOptions
): Promise<EncryptedPayloadEnvelope> {
  const { subtle } = getCryptoApi();
  const resolvedRecipients = await validateAndResolveRecipients(options.recipients);
  const normalizedContext = normalizeContext(options.context);
  const contextAad = encodeContextAad(normalizedContext);

  const plainBytes = plaintext instanceof Uint8Array ? plaintext : new Uint8Array(plaintext);
  const cek = await subtle.generateKey({ name: 'AES-GCM', length: 256 }, true, [
    'encrypt',
    'decrypt',
  ]);

  const iv = randomBytes(CONTENT_IV_BYTES);
  const encryptedBuffer = await subtle.encrypt(
    {
      name: 'AES-GCM',
      iv: toArrayBuffer(iv),
      additionalData: toArrayBuffer(contextAad),
    },
    cek,
    toArrayBuffer(plainBytes)
  );

  const recipientEnvelopes = await Promise.all(
    resolvedRecipients.map((recipient) => wrapCekForRecipient(cek, recipient, contextAad))
  );

  return {
    version: ENVELOPE_VERSION,
    cipher: CONTENT_CIPHER,
    kdf: KEY_DERIVATION,
    iv: encodeBase64Url(iv),
    ciphertext: encodeBase64Url(new Uint8Array(encryptedBuffer)),
    ...(normalizedContext ? { context: normalizedContext } : {}),
    recipients: recipientEnvelopes,
  };
}

export async function decryptBytes(
  rawEnvelope: EncryptedPayloadEnvelope,
  recipientPrivateKey: CryptoKey,
  options: DecryptOptions = {}
): Promise<Uint8Array> {
  assertEcdhP256Key(recipientPrivateKey, 'private');
  const envelope = verifyEnvelopeStructure(rawEnvelope);

  if (options.expectedContext) {
    const expected = normalizeContext(options.expectedContext);
    // An expectation without any bound field would skip the check entirely
    if (!expected) {
      throw new SelectiveCryptoError('expectedContext must contain at least one non-empty field');
    }
    for (const [key, value] of Object.entries(expected)) {
      const actual = envelope.context?.[key as keyof EncryptionContext];
      if (actual !== value) {
        throw new SelectiveCryptoError(
          `Context mismatch on ${key}: expected ${value}, got ${actual ?? 'undefined'}`
        );
      }
    }
  }

  let candidates = envelope.recipients;
  if (options.recipientId !== undefined) {
    candidates = candidates.filter((r) => r.recipientId === options.recipientId);
  }
  if (options.expectedRole !== undefined) {
    candidates = candidates.filter((r) => r.role === options.expectedRole);
  }
  if (candidates.length === 0) {
    throw new SelectiveCryptoError('No matching recipient key envelope found');
  }

  const { subtle } = getCryptoApi();
  const contextAad = encodeContextAad(envelope.context);
  const contentIv = decodeBase64Url(envelope.iv, 'envelope.iv');
  const ciphertext = decodeBase64Url(envelope.ciphertext, 'envelope.ciphertext');

  for (const candidate of candidates) {
    try {
      const epk = await importPublicKeySpki(candidate.ephemeralPublicKey);
      const salt = decodeBase64Url(candidate.salt, 'recipient.salt');
      const wrapIv = decodeBase64Url(candidate.wrapIv, 'recipient.wrapIv');
      const wrappedKey = decodeBase64Url(candidate.wrappedKey, 'recipient.wrappedKey');

      const kek = await deriveKek(
        recipientPrivateKey,
        epk,
        salt,
        candidate.recipientId,
        candidate.role,
        'unwrapKey'
      );
      const wrapAad = encodeWrapAad(candidate.recipientId, candidate.role, contextAad);
      const cek = await subtle.unwrapKey(
        'raw',
        toArrayBuffer(wrappedKey),
        kek,
        {
          name: 'AES-GCM',
          iv: toArrayBuffer(wrapIv),
          additionalData: toArrayBuffer(wrapAad),
        },
        { name: 'AES-GCM', length: 256 },
        false,
        ['decrypt']
      );

      const plainBuffer = await subtle.decrypt(
        {
          name: 'AES-GCM',
          iv: toArrayBuffer(contentIv),
          additionalData: toArrayBuffer(contextAad),
        },
        cek,
        toArrayBuffer(ciphertext)
      );
      return new Uint8Array(plainBuffer);
    } catch {
      // Try next candidate envelope if multiple are permitted; fail-closed after loop.
    }
  }

  throw new SelectiveCryptoError(
    'Decryption failed: invalid recipient key, tampered envelope, or AAD mismatch'
  );
}

export async function encryptText(
  plaintext: string,
  options: EncryptOptions
): Promise<EncryptedPayloadEnvelope> {
  if (typeof plaintext !== 'string') {
    throw new SelectiveCryptoError('plaintext must be a string');
  }
  return encryptBytes(textEncoder.encode(plaintext), options);
}

export async function decryptText(
  rawEnvelope: EncryptedPayloadEnvelope,
  recipientPrivateKey: CryptoKey,
  options: DecryptOptions = {}
): Promise<string> {
  const plainBytes = await decryptBytes(rawEnvelope, recipientPrivateKey, options);
  try {
    return textDecoder.decode(plainBytes);
  } catch {
    throw new SelectiveCryptoError('Decrypted payload is not valid UTF-8 text');
  }
}
