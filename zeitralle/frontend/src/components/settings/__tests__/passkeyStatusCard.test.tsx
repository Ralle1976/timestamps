import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { PasskeyStatusCard } from '../PasskeyStatusCard';
import { MfaGate } from '../../auth/MfaGate';

describe('Passkey & Smartphone-Biometrie UI', () => {
  it('rendert die PasskeyStatusCard mit DSGVO-Hinweis', () => {
    const html = renderToStaticMarkup(<PasskeyStatusCard />);
    expect(html).toContain('Smartphone-Biometrie / Passkey');
    expect(html).toContain('Windows Hello');
  });

  it('rendert MfaGate fuer Passkey/TOTP-Wechsel', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <MfaGate
          challenge={{
            mfa_required: 'totp',
            mfa_token: 'mfa-token-1234567890123456',
            verfuegbare_methoden: ['passkey', 'totp'],
          }}
          onErfolg={() => undefined}
          onAbbrechen={() => undefined}
        />
      </MemoryRouter>
    );
    expect(html).toContain('Zwei-Faktor-Prüfung');
    expect(html).toContain('Authenticator-App');
  });
});
