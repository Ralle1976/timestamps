/**
 * ZeitmodellForm (MS 7): Anlegen/Bearbeiten eines Zeitmodells. Die
 * Konfigurationsfelder haengen vom Typ ab (woche/monat/jahr/saison/
 * gleitzeit); Validierungsfehler des Backends (400) werden angezeigt.
 */

import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import { createZeitmodell, getErrorMessage, updateZeitmodell } from '../../services';
import { ZEITMODELL_TYPEN } from '../../types';
import type { Zeitmodell } from '../../types';
import type { ZeitmodellInput } from '../../services/zeitmodellService';

const WOCHENTAGE = ['mo', 'di', 'mi', 'do', 'fr', 'sa', 'so'];

interface Props {
  modell?: Zeitmodell | null;
  onGespeichert: () => void;
  onAbbrechen?: () => void;
}

export const ZeitmodellForm: React.FC<Props> = ({ modell, onGespeichert, onAbbrechen }) => {
  const [name, setName] = useState(modell?.name ?? '');
  const [typ, setTyp] = useState<Zeitmodell['typ']>(modell?.typ ?? 'woche');
  const [isActive, setIsActive] = useState(modell?.is_active ?? true);
  const [konfig, setKonfig] = useState<Record<string, unknown>>(modell?.konfiguration ?? {});
  const [speichert, setSpeichert] = useState(false);

  const setFeld = (key: string, wert: unknown) => setKonfig({ ...konfig, [key]: wert });

  const arbeitstage: string[] = (konfig.arbeitstage as string[] | undefined) ?? [];
  const toggleTag = (tag: string) => {
    setKonfig({
      ...konfig,
      arbeitstage: arbeitstage.includes(tag)
        ? arbeitstage.filter((t) => t !== tag)
        : [...arbeitstage, tag],
    });
  };

  const speichern = async () => {
    if (speichert) return;
    setSpeichert(true);
    try {
      const input: ZeitmodellInput = { name, typ, konfiguration: konfig, is_active: isActive };
      if (modell) {
        await updateZeitmodell(modell.id, input);
        toast.success('Zeitmodell gespeichert');
      } else {
        await createZeitmodell(input);
        toast.success('Zeitmodell angelegt');
      }
      onGespeichert();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  const inputCls = 'w-full rounded border border-ink-border px-2 py-1 text-sm';
  const brauchtArbeitstage = typ === 'woche' || typ === 'saison' || typ === 'gleitzeit';

  return (
    <Card variant="bordered">
      <CardHeader>
        <CardTitle>{modell ? 'Zeitmodell bearbeiten' : 'Zeitmodell anlegen'}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zm-name">Name</label>
            <input id="zm-name" className={inputCls} value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zm-typ">Typ</label>
            <select id="zm-typ" className={inputCls} value={typ} onChange={(e) => setTyp(e.target.value as Zeitmodell['typ'])}>
              {ZEITMODELL_TYPEN.map((t) => (
                <option key={t.wert} value={t.wert}>{t.label}</option>
              ))}
            </select>
          </div>
        </div>
        {brauchtArbeitstage && (
          <div>
            <span className="text-xs font-medium text-ink">Arbeitstage</span>
            <div className="mt-1 flex flex-wrap gap-2">
              {WOCHENTAGE.map((tag) => (
                <label key={tag} className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer items-center gap-1.5 text-sm text-ink">
                  <input type="checkbox" className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600" checked={arbeitstage.includes(tag)} onChange={() => toggleTag(tag)} />
                  {tag}
                </label>
              ))}
            </div>
          </div>
        )}
        {(typ === 'woche' || typ === 'gleitzeit') && (
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zm-ws">Soll-Wochenstunden *</label>
            <input id="zm-ws" type="number" step="0.5" min="0.5" className={inputCls}
              value={(konfig.soll_wochenstunden as number) ?? ''}
              onChange={(e) => setFeld('soll_wochenstunden', e.target.value === '' ? undefined : Number(e.target.value))} />
          </div>
        )}
        {(typ === 'woche' || typ === 'gleitzeit' || typ === 'jahr') && (
          <div>
            <span className="mb-1 block text-xs font-medium text-ink">Arbeitstage</span>
            <div className="flex flex-wrap gap-2">
              {(['mo', 'di', 'mi', 'do', 'fr', 'sa', 'so'] as const).map((tag) => {
                const aktivTage = Array.isArray(konfig.arbeitstage)
                  ? (konfig.arbeitstage as string[])
                  : ['mo', 'di', 'mi', 'do', 'fr'];
                const checked = aktivTage.includes(tag);
                return (
                  <label key={tag} className="inline-flex min-h-[44px] sm:min-h-[34px] cursor-pointer items-center gap-1.5 rounded border border-ink-border px-2 text-xs uppercase text-ink">
                    <input
                      type="checkbox"
                      className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600"
                      checked={checked}
                      onChange={(e) => {
                        const next = e.target.checked
                          ? [...aktivTage, tag]
                          : aktivTage.filter((x) => x !== tag);
                        setFeld('arbeitstage', next);
                      }}
                    />
                    {tag}
                  </label>
                );
              })}
            </div>
          </div>
        )}
        {typ === 'monat' && (
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zm-ms">Soll-Monatsstunden</label>
            <input id="zm-ms" type="number" step="0.5" className={inputCls}
              value={(konfig.soll_monatsstunden as number) ?? ''}
              onChange={(e) => setFeld('soll_monatsstunden', e.target.value === '' ? undefined : Number(e.target.value))} />
          </div>
        )}
        {typ === 'jahr' && (
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zm-js">Soll-Jahresstunden</label>
            <input id="zm-js" type="number" step="1" className={inputCls}
              value={(konfig.soll_jahresstunden as number) ?? ''}
              onChange={(e) => setFeld('soll_jahresstunden', e.target.value === '' ? undefined : Number(e.target.value))} />
          </div>
        )}
        {typ === 'saison' && (
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-sw">Sommer-Wochenstunden</label>
              <input id="zm-sw" type="number" step="0.5" className={inputCls}
                value={(konfig.sommer_wochenstunden as number) ?? ''}
                onChange={(e) => setFeld('sommer_wochenstunden', e.target.value === '' ? undefined : Number(e.target.value))} />
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-ww">Winter-Wochenstunden</label>
              <input id="zm-ww" type="number" step="0.5" className={inputCls}
                value={(konfig.winter_wochenstunden as number) ?? ''}
                onChange={(e) => setFeld('winter_wochenstunden', e.target.value === '' ? undefined : Number(e.target.value))} />
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-sv">Sommer von (MM-DD)</label>
              <input id="zm-sv" className={inputCls} placeholder="04-01"
                value={(konfig.sommer_von as string) ?? ''}
                onChange={(e) => setFeld('sommer_von', e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-sb">Sommer bis (MM-DD)</label>
              <input id="zm-sb" className={inputCls} placeholder="10-31"
                value={(konfig.sommer_bis as string) ?? ''}
                onChange={(e) => setFeld('sommer_bis', e.target.value)} />
            </div>
          </div>
        )}
        {typ === 'gleitzeit' && (
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-rv">Rahmenzeit von (HH:MM)</label>
              <input id="zm-rv" className={inputCls} placeholder="06:00"
                value={(konfig.rahmenzeit_von as string) ?? ''}
                onChange={(e) => setFeld('rahmenzeit_von', e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-rb">Rahmenzeit bis (HH:MM)</label>
              <input id="zm-rb" className={inputCls} placeholder="20:00"
                value={(konfig.rahmenzeit_bis as string) ?? ''}
                onChange={(e) => setFeld('rahmenzeit_bis', e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-kv">Kernzeit von (HH:MM)</label>
              <input id="zm-kv" className={inputCls} placeholder="09:00"
                value={(konfig.kernzeit_von as string) ?? ''}
                onChange={(e) => setFeld('kernzeit_von', e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="zm-kb">Kernzeit bis (HH:MM)</label>
              <input id="zm-kb" className={inputCls} placeholder="15:00"
                value={(konfig.kernzeit_bis as string) ?? ''}
                onChange={(e) => setFeld('kernzeit_bis', e.target.value)} />
            </div>
          </div>
        )}
        <label className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer items-center gap-2 text-sm text-ink">
          <input type="checkbox" className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />
          Aktiv
        </label>
        <div className="flex gap-2">
          <Button onClick={() => void speichern()} disabled={speichert || !name.trim()}>
            {modell ? 'Speichern' : 'Anlegen'}
          </Button>
          {onAbbrechen && <Button variant="secondary" onClick={onAbbrechen}>Abbrechen</Button>}
        </div>
      </CardContent>
    </Card>
  );
};
