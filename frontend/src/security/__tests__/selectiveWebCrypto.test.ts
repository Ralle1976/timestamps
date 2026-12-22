import { describe, expect, it, vi } from 'vitest';
import {
  CONTENT_CIPHER,
  ENVELOPE_VERSION,
  KEY_DERIVATION,
  SelectiveCryptoError,
  decryptBytes,
  decryptText,
  encryptBytes,
  encryptText,
  exportPrivateKeyPkcs8,
  exportPublicKeySpki,
  generateEcdhKeyPair,
  importPrivateKeyPkcs8,
  importPublicKeySpki,
  verifyEnvelopeStructure,
} from '../selectiveWebCrypto';

// Browsers decode base64url through the forgiving `atob`; hiding `Buffer` runs
// the browser branch of `decodeBase64Url` under vitest.
async function withoutBuffer<T>(run: () => Promise<T>): Promise<T> {
  vi.stubGlobal('Buffer', undefined);
  try {
    return await run();
  } finally {
    vi.unstubAllGlobals();
  }
}

describe('selectiveWebCrypto (ECDH P-256 + HKDF-SHA256 + AES-256-GCM)', () => {
  it('encrypts confidential note for user + tenant_admin_recovery and allows recovery after device loss', async () => {
    const userKeys = await generateEcdhKeyPair(false);
    const adminRecoveryKeys = await generateEcdhKeyPair(true);
    const secretNote = 'Bauakte #407: Zugangscode Tor B und vertrauliche Abnahme-Notiz.';

    const envelope = await encryptText(secretNote, {
      recipients: [
        {
          recipientId: 'passkey:employee-1',
          role: 'user',
          publicKey: userKeys.publicKey,
        },
        {
          recipientId: 'recovery:tenant-admin-1',
          role: 'tenant_admin_recovery',
          publicKey: await exportPublicKeySpki(adminRecoveryKeys.publicKey),
        },
      ],
      context: {
        tenantId: '87654321-4321-4321-4321-210987654321',
        resourceType: 'auftrag_akte_eintrag',
        resourceId: 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee',
        contentType: 'text/plain',
      },
    });

    expect(envelope.version).toBe(ENVELOPE_VERSION);
    expect(envelope.cipher).toBe(CONTENT_CIPHER);
    expect(envelope.kdf).toBe(KEY_DERIVATION);
    expect(envelope.recipients).toHaveLength(2);

    // Employee decrypts with their device key
    const decryptedByUser = await decryptText(envelope, userKeys.privateKey, {
      recipientId: 'passkey:employee-1',
      expectedRole: 'user',
      expectedContext: {
        tenantId: '87654321-4321-4321-4321-210987654321',
        resourceType: 'auftrag_akte_eintrag',
      },
    });
    expect(decryptedByUser).toBe(secretNote);

    // Smartphone lost: Tenant Admin recovers via exported PKCS8 recovery key
    const pkcs8Backup = await exportPrivateKeyPkcs8(adminRecoveryKeys.privateKey);
    const restoredAdminPrivKey = await importPrivateKeyPkcs8(pkcs8Backup, false);
    const recoveredByAdmin = await decryptText(envelope, restoredAdminPrivKey, {
      expectedRole: 'tenant_admin_recovery',
      expectedContext: { tenantId: '87654321-4321-4321-4321-210987654321' },
    });
    expect(recoveredByAdmin).toBe(secretNote);
  });

  it('encrypts and decrypts binary Bauakte attachment bytes via JWK and SPKI public keys', async () => {
    const userKeys = await generateEcdhKeyPair(false);
    const adminKeys = await generateEcdhKeyPair(false);
    const userJwk = await globalThis.crypto.subtle.exportKey('jwk', userKeys.publicKey);
    const adminSpki = await exportPublicKeySpki(adminKeys.publicKey);

    const attachmentBytes = new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d, 0x31, 0x2e, 0x37, 0x00, 0xff, 0x10]);

    const envelope = await encryptBytes(attachmentBytes, {
      recipients: [
        { recipientId: 'user-jwk', role: 'user', publicKey: userJwk },
        {
          recipientId: 'admin-spki',
          role: 'tenant_admin_recovery',
          publicKey: await importPublicKeySpki(adminSpki),
        },
      ],
      context: {
        tenantId: '11111111-1111-4111-8111-111111111111',
        resourceType: 'auftrag_dokument',
        contentType: 'application/pdf',
      },
    });

    const decodedByUser = await decryptBytes(envelope, userKeys.privateKey);
    const decodedByAdmin = await decryptBytes(envelope, adminKeys.privateKey);
    expect(decodedByUser).toEqual(attachmentBytes);
    expect(decodedByAdmin).toEqual(attachmentBytes);
  });

  it('uses fresh IVs and ephemeral keys for identical plaintexts (IND-CPA)', async () => {
    const userKeys = await generateEcdhKeyPair(false);
    const adminKeys = await generateEcdhKeyPair(false);
    const opts = {
      recipients: [
        { recipientId: 'u1', role: 'user' as const, publicKey: userKeys.publicKey },
        {
          recipientId: 'a1',
          role: 'tenant_admin_recovery' as const,
          publicKey: adminKeys.publicKey,
        },
      ],
    };

    const envA = await encryptText('identical secret', opts);
    const envB = await encryptText('identical secret', opts);

    expect(envA.iv).not.toBe(envB.iv);
    expect(envA.ciphertext).not.toBe(envB.ciphertext);
    expect(envA.recipients[0].ephemeralPublicKey).not.toBe(envB.recipients[0].ephemeralPublicKey);
    expect(envA.recipients[0].wrappedKey).not.toBe(envB.recipients[0].wrappedKey);
  });

  it('enforces mandatory tenant_admin_recovery and user dual-escrow invariant', async () => {
    const userKeys = await generateEcdhKeyPair(false);
    const adminKeys = await generateEcdhKeyPair(false);

    // Missing tenant_admin_recovery key
    await expect(
      encryptText('no recovery', {
        recipients: [{ recipientId: 'u1', role: 'user', publicKey: userKeys.publicKey }],
      })
    ).rejects.toThrow(SelectiveCryptoError);

    // Two user keys, still missing tenant_admin_recovery
    await expect(
      encryptText('two users no admin', {
        recipients: [
          { recipientId: 'u1', role: 'user', publicKey: userKeys.publicKey },
          { recipientId: 'u2', role: 'user', publicKey: adminKeys.publicKey },
        ],
      })
    ).rejects.toThrow(SelectiveCryptoError);

    // Missing user key
    await expect(
      encryptText('admin only', {
        recipients: [
          { recipientId: 'a1', role: 'tenant_admin_recovery', publicKey: adminKeys.publicKey },
          { recipientId: 'a2', role: 'tenant_admin_recovery', publicKey: userKeys.publicKey },
        ],
      })
    ).rejects.toThrow(SelectiveCryptoError);

    // Identical key used for both user and recovery
    await expect(
      encryptText('same key escrow bypass', {
        recipients: [
          { recipientId: 'u1', role: 'user', publicKey: userKeys.publicKey },
          {
            recipientId: 'a1',
            role: 'tenant_admin_recovery',
            publicKey: userKeys.publicKey,
          },
        ],
      })
    ).rejects.toThrow(SelectiveCryptoError);

    // Duplicate recipientId
    await expect(
      encryptText('dup id', {
        recipients: [
          { recipientId: 'dup', role: 'user', publicKey: userKeys.publicKey },
          { recipientId: 'dup', role: 'tenant_admin_recovery', publicKey: adminKeys.publicKey },
        ],
      })
    ).rejects.toThrow(SelectiveCryptoError);
  });

  it('rejects a non-canonical base64url spelling of the same key in every decoder', async () => {
    const userKeys = await generateEcdhKeyPair(false);
    const adminKeys = await generateEcdhKeyPair(false);
    const canonicalSpki = await exportPublicKeySpki(userKeys.publicKey);
    // The last character only carries data in its upper bits; flipping one of
    // the padding bits keeps the decoded SPKI bytes identical.
    expect('AQgw').toContain(canonicalSpki.slice(-1));
    const variantSpki = `${canonicalSpki.slice(0, -1)}${String.fromCharCode(
      canonicalSpki.charCodeAt(canonicalSpki.length - 1) + 1
    )}`;

    const sameKeyEscrow = {
      recipients: [
        { recipientId: 'u1', role: 'user' as const, publicKey: userKeys.publicKey },
        { recipientId: 'a1', role: 'tenant_admin_recovery' as const, publicKey: variantSpki },
      ],
    };

    await expect(importPublicKeySpki(variantSpki)).rejects.toThrow(SelectiveCryptoError);
    await expect(withoutBuffer(() => importPublicKeySpki(variantSpki))).rejects.toThrow(
      SelectiveCryptoError
    );
    await expect(withoutBuffer(() => encryptText('escrow bypass', sameKeyEscrow))).rejects.toThrow(
      SelectiveCryptoError
    );
    // A length that no base64url payload can have fails `atob` before decoding
    await expect(withoutBuffer(() => importPublicKeySpki('abcde'))).rejects.toThrow(
      SelectiveCryptoError
    );

    const envelope = await withoutBuffer(() =>
      encryptText('distinct keys', {
        recipients: [
          { recipientId: 'u1', role: 'user', publicKey: canonicalSpki },
          { recipientId: 'a1', role: 'tenant_admin_recovery', publicKey: adminKeys.publicKey },
        ],
      })
    );
    expect(envelope.recipients).toHaveLength(2);
  });

  it('fails closed on wrong key, tampered ciphertext, tampered AAD context, or cross-tenant swap', async () => {
    const userKeys = await generateEcdhKeyPair(false);
    const adminKeys = await generateEcdhKeyPair(false);
    const attackerKeys = await generateEcdhKeyPair(false);

    const envelope = await encryptText('Vertraulicher Bauplan', {
      recipients: [
        { recipientId: 'u1', role: 'user', publicKey: userKeys.publicKey },
        {
          recipientId: 'a1',
          role: 'tenant_admin_recovery',
          publicKey: adminKeys.publicKey,
        },
      ],
      context: {
        tenantId: '11111111-1111-4111-8111-111111111111',
        resourceType: 'auftrag_dokument',
      },
    });

    // Wrong private key
    await expect(decryptText(envelope, attackerKeys.privateKey)).rejects.toThrow(
      SelectiveCryptoError
    );

    // Cross-tenant context mismatch
    await expect(
      decryptText(envelope, adminKeys.privateKey, {
        expectedContext: { tenantId: '22222222-2222-4222-8222-222222222222' },
      })
    ).rejects.toThrow(SelectiveCryptoError);

    // Tampered context metadata breaks AAD verification in both wrapKey & content GCM
    const tamperedContext = structuredClone(envelope);
    tamperedContext.context = {
      tenantId: '22222222-2222-4222-8222-222222222222',
      resourceType: 'auftrag_dokument',
    };
    await expect(decryptText(tamperedContext, adminKeys.privateKey)).rejects.toThrow(
      SelectiveCryptoError
    );

    // Tampered ciphertext: flip the first character, which carries only data
    // bits, so the GCM tag has to catch it rather than the canonical decoder
    const tamperedCipher = structuredClone(envelope);
    tamperedCipher.ciphertext =
      (tamperedCipher.ciphertext.startsWith('A') ? 'B' : 'A') + tamperedCipher.ciphertext.slice(1);
    await expect(decryptText(tamperedCipher, userKeys.privateKey)).rejects.toThrow(
      SelectiveCryptoError
    );

    // Tampered envelope missing recovery recipient fails structure verification
    const strippedRecovery = structuredClone(envelope);
    strippedRecovery.recipients = [strippedRecovery.recipients[0]];
    expect(() => verifyEnvelopeStructure(strippedRecovery)).toThrow(SelectiveCryptoError);
  });

  it('rejects transplanted recipient entries, relabelled roles and empty context expectations', async () => {
    const userKeys = await generateEcdhKeyPair(false);
    const adminKeys = await generateEcdhKeyPair(false);
    const recipients = [
      { recipientId: 'u1', role: 'user' as const, publicKey: userKeys.publicKey },
      { recipientId: 'a1', role: 'tenant_admin_recovery' as const, publicKey: adminKeys.publicKey },
    ];
    const envelope = await encryptText('Vertraulicher Bauplan', {
      recipients,
      context: { tenantId: '11111111-1111-4111-8111-111111111111' },
    });
    const otherTenant = await encryptText('Anderer Bauplan', {
      recipients,
      context: { tenantId: '22222222-2222-4222-8222-222222222222' },
    });

    // Recipient entry from another tenant: the wrap AAD carries the context
    const transplanted = structuredClone(envelope);
    transplanted.recipients[0] = otherTenant.recipients[0];
    await expect(decryptText(transplanted, userKeys.privateKey)).rejects.toThrow(
      SelectiveCryptoError
    );

    // Swapped roles: the KEK info and the wrap AAD carry the role
    const relabelled = structuredClone(envelope);
    relabelled.recipients[0].role = 'tenant_admin_recovery';
    relabelled.recipients[1].role = 'user';
    await expect(decryptText(relabelled, userKeys.privateKey)).rejects.toThrow(
      SelectiveCryptoError
    );
    await expect(
      decryptText(envelope, userKeys.privateKey, { expectedRole: 'tenant_admin_recovery' })
    ).rejects.toThrow(SelectiveCryptoError);

    // An expectation without any field must not silently skip the check
    for (const expectedContext of [{}, { tenantId: undefined }]) {
      await expect(decryptText(envelope, userKeys.privateKey, { expectedContext })).rejects.toThrow(
        SelectiveCryptoError
      );
    }
  });
});
