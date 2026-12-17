import React from 'react';
import { Link } from 'react-router-dom';
import { FolderKanban } from 'lucide-react';
import { useI18n } from '../../i18n';
import type { NotizSichtbarkeit } from '../../types';

interface BuchungNotizFelderProps {
  auftragId: string;
  istProduktiv: boolean;
  unproduktivGrund: string;
  notiz: string;
  notizSichtbarkeit: NotizSichtbarkeit;
  onChangeIstProduktiv: (v: boolean) => void;
  onChangeUnproduktivGrund: (v: string) => void;
  onChangeNotiz: (v: string) => void;
  onChangeNotizSichtbarkeit: (v: NotizSichtbarkeit) => void;
}

export const BuchungNotizFelder: React.FC<BuchungNotizFelderProps> = ({
  auftragId,
  istProduktiv,
  unproduktivGrund,
  notiz,
  notizSichtbarkeit,
  onChangeIstProduktiv,
  onChangeUnproduktivGrund,
  onChangeNotiz,
  onChangeNotizSichtbarkeit,
}) => {
  const { t } = useI18n();

  return (
    <div className="mt-4 space-y-3">
      {/* Produktiv / Unproduktiv Flag (Wave 3C) */}
      <div className="max-w-md space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-3">
        <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm font-medium text-ink">
          <input
            type="checkbox"
            data-testid="zeitbuchung-ist-produktiv"
            checked={istProduktiv}
            onChange={(e) => onChangeIstProduktiv(e.target.checked)}
            className="h-4 w-4 rounded border-ink-strong"
          />
          <span>{t('aussendienst.productive')}</span>
        </label>
        {!istProduktiv && (
          <div>
            <label
              htmlFor="buchung-unproduktiv-grund"
              className="mb-1 block text-xs font-medium text-ink-muted"
            >
              {t('aussendienst.unproductiveReason')}
            </label>
            <input
              id="buchung-unproduktiv-grund"
              data-testid="zeitbuchung-unproduktiv-grund"
              type="text"
              value={unproduktivGrund}
              onChange={(e) => onChangeUnproduktivGrund(e.target.value)}
              maxLength={250}
              placeholder={t('aussendienst.unproductivePlaceholder')}
              className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
            />
          </div>
        )}
      </div>

      <div className="flex max-w-md flex-wrap items-center justify-between gap-2">
        <label htmlFor="buchung-notiz" className="block text-sm font-medium text-ink">
          Notiz / Leistungsbeschreibung (optional)
        </label>
        <div
          role="group"
          aria-label="Sichtbarkeit der Notiz"
          data-testid="m1-notiz-sichtbarkeit"
          className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface text-xs"
        >
          <button
            type="button"
            onClick={() => onChangeNotizSichtbarkeit('intern')}
            aria-pressed={notizSichtbarkeit === 'intern'}
            className={
              notizSichtbarkeit === 'intern'
                ? 'min-h-[44px] bg-ink px-3 py-1.5 font-semibold text-surface'
                : 'min-h-[44px] px-3 py-1.5 text-ink hover:bg-surface-sunken'
            }
          >
            Intern (Standard)
          </button>
          <button
            type="button"
            onClick={() => onChangeNotizSichtbarkeit('kundenrelevant')}
            aria-pressed={notizSichtbarkeit === 'kundenrelevant'}
            className={
              notizSichtbarkeit === 'kundenrelevant'
                ? 'min-h-[44px] bg-primary-600 px-3 py-1.5 font-semibold text-primary-contrast'
                : 'min-h-[44px] px-3 py-1.5 text-ink hover:bg-primary-50'
            }
          >
            Kundenrelevant
          </button>
        </div>
      </div>
      <input
        id="buchung-notiz"
        type="text"
        value={notiz}
        onChange={(e) => onChangeNotiz(e.target.value)}
        maxLength={1000}
        placeholder={
          notizSichtbarkeit === 'kundenrelevant'
            ? 'Leistungstext für Kundenbericht / Regiebericht…'
            : 'Interne Baustellen-/Team-Notiz (nie im Kunden-PDF)…'
        }
        className="min-h-[44px] w-full max-w-md rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
      />
      {auftragId && (
        <div>
          <Link
            to={`/auftraege/${auftragId}`}
            className="inline-flex min-h-[44px] items-center gap-1.5 text-xs font-semibold text-primary-ink hover:underline"
          >
            <FolderKanban className="h-3.5 w-3.5" aria-hidden="true" />
            Bauakte, Pläne &amp; Fotos öffnen
          </Link>
        </div>
      )}
    </div>
  );
};
