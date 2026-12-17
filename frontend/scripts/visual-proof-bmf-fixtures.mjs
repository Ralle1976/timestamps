/**
 * Fixtures for visual-proof-bmf.mjs, split out to keep the script under the
 * 500-line limit: the admin user, the built-in standard table, an uploaded
 * stand and the model of the server assessment. The wordings mirror
 * backend/app/services/bmf_bewertung.py and must stay character-for-character
 * identical - the screenshots and the script's text assertions rely on them.
 */

const GEWAHR = 'Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr';

const admin = {
  id: '12345678-1234-1234-1234-123456789013',
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: '87654321-4321-4321-4321-210987654321',
  erfassungsmodus: 'kommen_gehen',
  kolonnen: [],
};

// The 20 rows of the built-in standard, as /aussendienst/vma-pauschalen returns them.
const STANDARD_SAETZE = [
  ['DE', 'Deutschland (Inland)', null, '28.00', '14.00', '20.00'],
  ['AT', 'Österreich', null, '50.00', '33.00', '117.00'],
  ['CH', 'Schweiz', 'Im Übrigen', '70.00', '47.00', '195.00'],
  ['CH-BERN', 'Schweiz', 'Bern', '82.00', '55.00', '195.00'],
  ['CH-GENF', 'Schweiz', 'Genf', '70.00', '47.00', '197.00'],
  ['FR', 'Frankreich', 'Im Übrigen', '53.00', '36.00', '105.00'],
  ['FR-PARIS', 'Frankreich', 'Paris & Dép. 77, 78, 91–95', '58.00', '39.00', '159.00'],
  ['IT', 'Italien', 'Im Übrigen', '42.00', '28.00', '150.00'],
  ['IT-ROM', 'Italien', 'Rom', '48.00', '32.00', '150.00'],
  ['IT-MAILAND', 'Italien', 'Mailand', '42.00', '28.00', '191.00'],
  ['NL', 'Niederlande', null, '47.00', '32.00', '144.00'],
  ['BE', 'Belgien', null, '59.00', '40.00', '142.00'],
  ['LU', 'Luxemburg', null, '63.00', '42.00', '139.00'],
  ['DK', 'Dänemark', null, '75.00', '50.00', '183.00'],
  ['PL', 'Polen', 'Im Übrigen', '34.00', '23.00', '94.00'],
  ['CZ', 'Tschechien', null, '32.00', '21.00', '115.00'],
  ['ES', 'Spanien', 'Im Übrigen', '34.00', '23.00', '123.00'],
  ['GB', 'Großbritannien', 'Im Übrigen', '52.00', '35.00', '155.00'],
  ['GB-LONDON', 'Großbritannien', 'London', '66.00', '44.00', '224.00'],
  ['US', 'USA', 'Im Übrigen', '59.00', '40.00', '201.00'],
];

function saetze(abweichung) {
  return STANDARD_SAETZE.map(([code, land, stadt, vma24, vma8, ueber]) => {
    const satz = { code, land, stadt, vma_24h_eur: vma24, vma_8h_eur: vma8, uebernachtung_eur: ueber, waehrung: 'EUR' };
    return abweichung?.(satz) ?? satz;
  });
}

const QUELLE_URL =
  'https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/Steuerarten/Lohnsteuer/' +
  'BMF_Schreiben_Allgemeines/bmf_schreiben_allgemeines.html';

const standard = {
  kennung: 'bmf-standard-2026',
  gueltig_ab: '2026-01-01',
  stand_datum: '2025-12-05',
  quelle_hinweis: 'Mitgelieferter Standard (BMF-Schreiben vom 2025-12-05)',
  quelle_url: QUELLE_URL,
  quelle_typ: 'fixture',
  pruefsumme: 'b1ef1b4d71b04331954f1727f4c83ab2659452571dfb104f81a604ae2f9b9320',
  importiert_am: null,
  ist_standard: true,
  pauschalen: saetze(),
};

// An uploaded stand from 1 July: same table, slightly higher rates for two countries.
const nachtrag = {
  kennung: 'bmf-2027-neu',
  gueltig_ab: '2027-07-01',
  stand_datum: '2026-11-28',
  quelle_hinweis: 'Beispiel: Nachtrag Verpflegungspauschalen ab Juli 2027',
  quelle_url: null,
  quelle_typ: 'upload',
  pruefsumme: 'de0a0443f8d63c8ee2adc67840694f1ae84d5cf66dc4669329a1ce5a27bd5131',
  importiert_am: '2026-12-01T10:00:00+00:00',
  ist_standard: false,
  pauschalen: saetze((satz) =>
    satz.code === 'AT'
      ? { ...satz, vma_24h_eur: '52.00', vma_8h_eur: '34.00' }
      : satz.code === 'CH-BERN'
        ? { ...satz, vma_24h_eur: '84.00', vma_8h_eur: '56.00' }
        : satz
  ),
};

// --- model of the server assessment (bmf_registry.bewerte_zeitraum), wordings unchanged ---

function eintrag(bezugsdatum, version, bestaetigtAm) {
  const jahr = Number(bezugsdatum.slice(0, 4));
  const bestaetigt = bestaetigtAm !== null;
  const fixture = version.quelle_typ === 'fixture';
  const quelle = fixture ? 'mitgelieferter Standard' : `geladener Stand "${version.quelle_hinweis}"`;
  const warnung = bestaetigt
    ? ''
    : fixture
      ? `Hinweis: ${GEWAHR} - Jahr ${jahr}: es gilt der mitgelieferte Standard (Stand ${version.stand_datum}, gültig ab ${version.gueltig_ab}), noch nicht bestätigt.`
      : `Hinweis: ${GEWAHR} - Jahr ${jahr}: ${quelle} (${version.stand_datum}) ist noch nicht bestätigt.`;
  const hinweis = bestaetigt
    ? `BMF-Pauschalen ${jahr}: Tabellenstand vom ${version.stand_datum} (gültig ab ${version.gueltig_ab}) am ${bestaetigtAm.slice(0, 10)} geprüft und bestätigt.`
    : `BMF-Pauschalen ${jahr}: ${quelle} vom ${version.stand_datum} (gültig ab ${version.gueltig_ab}), nicht bestätigt - ohne Gewähr.`;
  return {
    status: bestaetigt ? 'bestaetigt' : 'standard',
    bezugsdatum,
    bezugsjahr: jahr,
    bestaetigt,
    geladen: !fixture,
    veraltet: !bestaetigt,
    warnung,
    hinweis,
    stand_jahr: Number(version.gueltig_ab.slice(0, 4)),
    bmf_schreiben_datum: version.stand_datum,
    stand_datum: version.stand_datum,
    gueltig_ab: version.gueltig_ab,
    quelle_url: version.quelle_url,
    quelle_hinweis: version.quelle_hinweis,
    quelle_typ: version.quelle_typ,
    kennung: version.kennung,
    pruefsumme: version.pruefsumme,
    bestaetigt_am: bestaetigtAm,
    bestaetigt_von: bestaetigtAm ? admin.id : null,
    letzte_pruefung: bestaetigtAm,
  };
}

function wirksam(tag, versionen) {
  return versionen
    .filter((version) => version.gueltig_ab <= tag)
    .sort((a, b) =>
      a.gueltig_ab !== b.gueltig_ab
        ? a.gueltig_ab < b.gueltig_ab
          ? -1
          : 1
        : Number(a.quelle_typ === 'fixture') - Number(b.quelle_typ === 'fixture')
    )
    .at(-1);
}

function zeitraum(von, bis, versionen, bestaetigungen) {
  const stichtage = new Set([von]);
  for (let jahr = Number(von.slice(0, 4)) + 1; jahr <= Number(bis.slice(0, 4)); jahr++) {
    stichtage.add(`${jahr}-01-01`);
  }
  for (const version of versionen) {
    if (von < version.gueltig_ab && version.gueltig_ab <= bis) stichtage.add(version.gueltig_ab);
  }
  const abschnitte = [...stichtage].sort().map((tag) => {
    const version = wirksam(tag, versionen);
    const bestaetigt = bestaetigungen.find(
      (b) => b.jahr === Number(tag.slice(0, 4)) && b.kennung === version.kennung && b.pruefsumme === version.pruefsumme
    );
    return eintrag(tag, version, bestaetigt ? bestaetigt.bestaetigt_am : null);
  });
  const jahre = [];
  for (const abschnitt of abschnitte) {
    const letzter = jahre.at(-1);
    if (letzter && letzter.bezugsjahr === abschnitt.bezugsjahr) {
      if (letzter.status === 'bestaetigt' && abschnitt.status !== 'bestaetigt') jahre[jahre.length - 1] = abschnitt;
    } else {
      jahre.push(abschnitt);
    }
  }
  const rang = { bestaetigt: 0, standard: 1, fehlt: 2 };
  const schlimmster = jahre.reduce((a, b) => (rang[b.status] > rang[a.status] ? b : a));
  // per year every section of the worst state: two unconfirmed stands are both named
  const rangJeJahr = new Map();
  for (const abschnitt of abschnitte) {
    rangJeJahr.set(abschnitt.bezugsjahr, Math.max(rangJeJahr.get(abschnitt.bezugsjahr) ?? 0, rang[abschnitt.status]));
  }
  const warnungen = [
    ...new Set(
      abschnitte
        .filter((a) => rang[a.status] === rangJeJahr.get(a.bezugsjahr))
        .map((a) => a.warnung)
        .filter(Boolean)
    ),
  ];
  return {
    ...schlimmster,
    bezugsdatum: bis,
    bezugsjahr: Number(bis.slice(0, 4)),
    jahre,
    abschnitte,
    warnung: warnungen.join(' '),
    fallback: false,
    geprueft_am: '2026-12-15T09:15:00+00:00',
  };
}

function tabellenStand(bezugsdatum, versionen, bestaetigungen, quelleKonfiguriert) {
  const { pauschalen, ...version } = wirksam(bezugsdatum, versionen);
  const summen = new Map(versionen.map((v) => [v.kennung, v.pruefsumme]));
  return {
    bmf_aktualitaet: zeitraum(bezugsdatum, bezugsdatum, versionen, bestaetigungen),
    version,
    pauschalen,
    versionen: versionen.map(({ pauschalen: _, ...info }) => info),
    bestaetigungen: bestaetigungen.map((b) => ({ ...b, gueltig: summen.get(b.kennung) === b.pruefsumme })),
    quelle_konfiguriert: quelleKonfiguriert,
    amtliche_quelle_url: QUELLE_URL,
  };
}

const bestaetigt2026 = {
  jahr: 2026,
  kennung: standard.kennung,
  pruefsumme: standard.pruefsumme,
  bestaetigt_am: '2026-12-15T09:12:00+00:00',
};
// confirmed in January, before the stand under this kennung was imported again with other rates
const entwertet2027 = {
  jahr: 2027,
  kennung: nachtrag.kennung,
  pruefsumme: '0'.repeat(64),
  bestaetigt_am: '2027-01-20T08:00:00+00:00',
};

/** `szenario`: 'offen' (nothing confirmed), 'teilweise' (2027 with a second stand), 'bestaetigt'. */
function datenFuer(szenario) {
  if (szenario === 'bestaetigt') return { versionen: [standard], bestaetigungen: [bestaetigt2026] };
  if (szenario === 'teilweise') return { versionen: [standard, nachtrag], bestaetigungen: [entwertet2027] };
  return { versionen: [standard], bestaetigungen: [] };
}

export { admin, datenFuer, tabellenStand, zeitraum };
