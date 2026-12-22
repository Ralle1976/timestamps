import { afterEach, describe, expect, it, vi } from 'vitest';
import { VrLeitstandSzene } from '../vrLeitstandSzene';

interface Session {
  end: () => Promise<void>;
  addEventListener(typ: string, listener: () => void): void;
}

/** Eine Szene ohne WebGL: nur die Felder, die sessionStarten() und zerstoeren() berühren. */
function szene() {
  const end = vi.fn(() => Promise.resolve());
  const session: Session = { end, addEventListener: vi.fn() };
  let anfrage: (s: Session) => void = () => undefined;
  let gesetzt: () => void = () => undefined;
  vi.stubGlobal('navigator', {
    xr: { requestSession: vi.fn(() => new Promise<Session>((loesen) => { anfrage = loesen; })) },
  });
  const xr = {
    setReferenceSpaceType: vi.fn(),
    setSession: vi.fn(() => new Promise<void>((loesen) => { gesetzt = loesen; })),
  };
  const raum = { sessionSetzen: vi.fn(), vrVerlassen: vi.fn(() => Promise.resolve()) };
  const dom = { removeEventListener: vi.fn(), remove: vi.fn() };
  const beiSessionEnde = vi.fn();
  const s = Object.setPrototypeOf(
    {
      renderer: { xr, domElement: dom, setAnimationLoop: vi.fn(), dispose: vi.fn(), setClearAlpha: vi.fn() },
      raum,
      schale: { visible: true },
      scene: { background: {}, traverse: vi.fn() },
      beobachter: { disconnect: vi.fn() },
      controls: { dispose: vi.fn() },
      umgebung: { dispose: vi.fn() },
      beiSessionEnde,
    },
    VrLeitstandSzene.prototype,
  ) as unknown as VrLeitstandSzene;
  return { s, session, xr, raum, beiSessionEnde, anfrageBeantworten: () => anfrage(session), setSessionBeenden: () => gesetzt() };
}

describe('VrLeitstandSzene.sessionStarten', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('zerstört während der Anfrage: die Session endet sofort und erreicht den Raum nie', async () => {
    const { s, session, xr, raum, anfrageBeantworten } = szene();
    const starten = s.sessionStarten('immersive-vr');

    s.zerstoeren();
    anfrageBeantworten();
    await vi.waitFor(() => expect(session.end).toHaveBeenCalledTimes(1));
    await starten;

    expect(xr.setSession).not.toHaveBeenCalled();
    expect(raum.sessionSetzen).not.toHaveBeenCalled();
  });

  it('zerstört während setSession: die Session endet, der Raum bekommt sie nicht', async () => {
    const { s, session, xr, raum, anfrageBeantworten, setSessionBeenden } = szene();
    const starten = s.sessionStarten('immersive-vr');
    anfrageBeantworten();
    await vi.waitFor(() => expect(xr.setSession).toHaveBeenCalledWith(session));

    s.zerstoeren();
    setSessionBeenden();
    await starten;

    expect(session.end).toHaveBeenCalledTimes(1);
    expect(raum.sessionSetzen).not.toHaveBeenCalled();
  });

  it('unzerstörte Szene: die Session geht an den Raum und meldet ihr Ende', async () => {
    const { s, session, xr, raum, beiSessionEnde, anfrageBeantworten, setSessionBeenden } = szene();
    const starten = s.sessionStarten('immersive-vr');
    anfrageBeantworten();
    await vi.waitFor(() => expect(xr.setSession).toHaveBeenCalledWith(session));
    setSessionBeenden();
    await starten;

    expect(raum.sessionSetzen).toHaveBeenCalledWith(session);
    expect(session.addEventListener).toHaveBeenCalledWith('end', beiSessionEnde);
    expect(session.end).not.toHaveBeenCalled();
  });
});
