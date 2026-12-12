import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../../i18n';
import { PasskeyStatusCard } from '../PasskeyStatusCard';
import { MfaGate } from '../../auth/MfaGate';

describe('Passkey & Smartphone-Biometrie UI', () => {
  it('rendert die PasskeyStatusCard mit DSGVO-Hinweis und Multi-Geraet-Badge', () => {
    const html = renderToStaticMarkup(<PasskeyStatusCard />);
    expect(html).toContain('Smartphone-Biometrie / Passkey');
    expect(html).toContain('Windows Hello');
    expect(html).toContain('Mehrere Geräte möglich');
    expect(html).toContain('0 Gerät(e) verknüpft');
    expect(html).toContain('data-testid="passkey-multi-device-badge"');
    expect(html).toContain('data-testid="passkey-multi-device-hint"');
    expect(html).toContain('data-testid="passkey-count-badge"');
  });

  it('rendert Multi-Geraete-Passkey-Hinweise auch in weiteren Locales (en, ar)', () => {
    const enHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="en">
        <PasskeyStatusCard />
      </I18nProvider>
    );
    expect(enHtml).toContain('Multiple devices supported');
    expect(enHtml).toContain('0 device(s) linked');
    expect(enHtml).toContain('Windows Hello');

    const arHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="ar">
        <PasskeyStatusCard />
      </I18nProvider>
    );
    expect(arHtml).toContain('يدعم عدة أجهزة');
    expect(arHtml).toContain('Windows Hello');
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
