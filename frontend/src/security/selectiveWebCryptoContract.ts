/**
 * Contract layer of the selective WebCrypto encryption module: suite constants,
 * envelope types, and the shared error class. Dependency-free by design so the
 * primitive and key layers can build on it without import cycles.
 */

export const ENVELOPE_VERSION = 1 as const;
export const CONTENT_CIPHER = 'AES-256-GCM' as const;
export const KEY_DERIVATION = 'ECDH-P256-HKDF-SHA256' as const;

export const DOMAIN_PREFIX = 'timestamps-e2ee-v1';
export const CONTENT_IV_BYTES = 12;
export const WRAP_IV_BYTES = 12;
export const HKDF_SALT_BYTES = 16;
export const MIN_GCM_TAG_BYTES = 16;

export type RecipientRole = 'user' | 'tenant_admin_recovery';

export type PublicKeyInput = CryptoKey | JsonWebKey | string;

export interface RecipientPublicKey {
  recipientId: string;
  role: RecipientRole;
  publicKey: PublicKeyInput;
}

export interface EncryptionContext {
  tenantId?: string;
  resourceType?: string;
  resourceId?: string;
  contentType?: string;
}

export interface RecipientKeyEnvelope {
  recipientId: string;
  role: RecipientRole;
  ephemeralPublicKey: string;
  salt: string;
  wrapIv: string;
  wrappedKey: string;
}

export interface EncryptedPayloadEnvelope {
  version: typeof ENVELOPE_VERSION;
  cipher: typeof CONTENT_CIPHER;
  kdf: typeof KEY_DERIVATION;
  iv: string;
  ciphertext: string;
  context?: EncryptionContext;
  recipients: RecipientKeyEnvelope[];
}

export interface EncryptOptions {
  recipients: RecipientPublicKey[];
  context?: EncryptionContext;
}

export interface DecryptOptions {
  recipientId?: string;
  expectedRole?: RecipientRole;
  expectedContext?: EncryptionContext;
}

export class SelectiveCryptoError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'SelectiveCryptoError';
  }
}
