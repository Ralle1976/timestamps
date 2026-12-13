/**
 * Browser-Wrapper fuer W3C WebAuthn / Passkeys (Smartphone Face ID / Fingerabdruck / Windows Hello).
 */

export function isWebAuthnSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.PublicKeyCredential !== 'undefined' &&
    typeof navigator !== 'undefined' &&
    typeof navigator.credentials?.create === 'function' &&
    typeof navigator.credentials?.get === 'function'
  );
}

export function b64urlToUint8Array(value: string): Uint8Array {
  const padded = value.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((value.length + 3) % 4);
  const bin = atob(padded);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

export function bufferToB64url(buf: ArrayBuffer): string {
  const bytes = new Uint8Array(buf);
  let bin = '';
  for (let i = 0; i < bytes.length; i += 1) {
    bin += String.fromCharCode(bytes[i]);
  }
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function mapWebAuthnError(err: unknown): Error {
  if (err instanceof DOMException) {
    if (err.name === 'NotAllowedError') {
      return new Error('Biometrie- / Passkey-Abfrage abgebrochen oder Zeitüberschreitung.');
    }
    if (err.name === 'InvalidStateError') {
      return new Error('Dieses Gerät ist bereits als Passkey für Ihr Konto registriert.');
    }
    if (err.name === 'SecurityError') {
      return new Error('Passkeys erfordern eine sichere HTTPS-Verbindung.');
    }
    if (err.name === 'NotSupportedError') {
      return new Error('Dieses Gerät oder dieser Browser unterstützt keine Passkeys.');
    }
  }
  return err instanceof Error ? err : new Error('Passkey-Vorgang fehlgeschlagen.');
}

interface RawDescriptor {
  type: PublicKeyCredentialType;
  id: string;
  transports?: AuthenticatorTransport[];
}

export interface ServerCreationOptions {
  challenge: string;
  rp: { id: string; name: string };
  user: { id: string; name: string; displayName: string };
  pubKeyCredParams: PublicKeyCredentialParameters[];
  timeout?: number;
  attestation?: AttestationConveyancePreference;
  excludeCredentials?: RawDescriptor[];
  authenticatorSelection?: AuthenticatorSelectionCriteria;
}

export interface ServerRequestOptions {
  challenge: string;
  rpId?: string;
  timeout?: number;
  userVerification?: UserVerificationRequirement;
  allowCredentials?: RawDescriptor[];
}

export async function erstellePasskeyImBrowser(serverOptions: ServerCreationOptions) {
  if (!isWebAuthnSupported()) {
    throw new Error('Dieser Browser unterstützt keine Smartphone-Biometrie / Passkeys.');
  }
  try {
    const publicKey: PublicKeyCredentialCreationOptions = {
      ...serverOptions,
      challenge: b64urlToUint8Array(serverOptions.challenge) as BufferSource,
      user: {
        ...serverOptions.user,
        id: b64urlToUint8Array(serverOptions.user.id) as BufferSource,
      },
      excludeCredentials: (serverOptions.excludeCredentials ?? []).map((desc) => ({
        ...desc,
        id: b64urlToUint8Array(desc.id) as BufferSource,
      })),
    };
    const cred = (await navigator.credentials.create({ publicKey })) as PublicKeyCredential | null;
    if (!cred) throw new Error('Kein Passkey vom Gerät erhalten.');
    const response = cred.response as AuthenticatorAttestationResponse;
    const transports =
      typeof response.getTransports === 'function' ? response.getTransports() : undefined;
    return {
      raw_id: bufferToB64url(cred.rawId),
      client_data_json: bufferToB64url(response.clientDataJSON),
      attestation_object: bufferToB64url(response.attestationObject),
      transports,
    };
  } catch (err) {
    throw mapWebAuthnError(err);
  }
}

export async function bestaetigePasskeyImBrowser(serverOptions: ServerRequestOptions) {
  if (!isWebAuthnSupported()) {
    throw new Error('Dieser Browser unterstützt keine Smartphone-Biometrie / Passkeys.');
  }
  try {
    const publicKey: PublicKeyCredentialRequestOptions = {
      ...serverOptions,
      challenge: b64urlToUint8Array(serverOptions.challenge) as BufferSource,
      allowCredentials: serverOptions.allowCredentials?.map((desc) => ({
        ...desc,
        id: b64urlToUint8Array(desc.id) as BufferSource,
      })),
    };
    const cred = (await navigator.credentials.get({ publicKey })) as PublicKeyCredential | null;
    if (!cred) throw new Error('Passkey-Bestätigung abgebrochen.');
    const response = cred.response as AuthenticatorAssertionResponse;
    return {
      raw_id: bufferToB64url(cred.rawId),
      client_data_json: bufferToB64url(response.clientDataJSON),
      authenticator_data: bufferToB64url(response.authenticatorData),
      signature: bufferToB64url(response.signature),
    };
  } catch (err) {
    throw mapWebAuthnError(err);
  }
}
