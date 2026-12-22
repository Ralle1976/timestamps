/**
 * Sperr-Hinweis über den Knöpfen des Prüf-Panels: sagt vor dem Klick, warum das
 * Backend die Genehmigung verweigert (409) – die Beschäftigung (#116) oder bereits
 * gebuchte Tage (#217). Der Grund der Beschäftigungs-Sperre kommt aus dem Backend;
 * der Ausweg hängt davon ab, ob die Beschäftigung noch Tage für einen Gegenvorschlag hat.
 */

import React from 'react';
import { InlineAlert } from '../common';
import { formatDate } from '../../utils';
import type { AntragPruefKontext, AntragResponse } from '../../types';
import { gegenvorschlagMoeglich } from './antragPruefKontext';

interface AntragGenehmigungsSperreProps {
  kontext: AntragPruefKontext;
  antrag: AntragResponse | null;
}

export const AntragGenehmigungsSperre: React.FC<AntragGenehmigungsSperreProps> = ({ kontext, antrag }) => {
  // " (01.12.2026 – 04.12.2026) "; kennt die Liste den Antrag nicht mehr, bleibt das Leerzeichen.
  const zeitraum = (
    <>
      {' '}
      {antrag && (
        <>
          (
          <span className="whitespace-nowrap">
            {formatDate(antrag.von_datum)} – {formatDate(antrag.bis_datum)}
          </span>
          ){' '}
        </>
      )}
    </>
  );
  const grund = kontext.beschaeftigungs_sperre_grund;

  return (
    <InlineAlert
      variant="danger"
      title="Genehmigung nicht möglich"
      id="approval-gesperrt-hinweis"
      data-testid="approval-gesperrt-hinweis"
    >
      {grund ? (
        <>
          {grund} Dieser Antrag{zeitraum}kann nicht genehmigt werden: bitte ablehnen
          {gegenvorschlagMoeglich(kontext) &&
            ' oder Tage innerhalb der Beschäftigung als Gegenvorschlag anbieten'}
          .
        </>
      ) : (
        <>
          Dieser Antrag{zeitraum}
          überschneidet sich mit einer bereits gebuchten Abwesenheit dieses Mitarbeiters. Er kann
          nicht genehmigt werden: bitte ablehnen oder freie Tage als Gegenvorschlag anbieten.
        </>
      )}
    </InlineAlert>
  );
};
