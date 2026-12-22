/**
 * Deutsche Texte für Pydantic-Validierungsfehler (#122).
 *
 * FastAPI antwortet auf ungültige Eingaben mit 422 und einer Liste
 * [{type, loc, msg, input, ctx}]. `msg` ist der englische Standardtext von
 * Pydantic („Input should be greater than or equal to 2000“). Übersetzt wird
 * nur, wenn `msg` genau dem Standardtext seines `type` entspricht — Texte, die
 * das Backend selbst setzt („Feld fehlt“), bleiben unverändert.
 */

/** type → [Muster des englischen Standardtexts, deutscher Satz; {n} ist der Schwellenwert]. */
// eine Map, kein Object: der type kommt vom Server, und „toString“ & Co. dürfen nichts treffen
const STANDARDTEXTE = new Map<string, [RegExp, string]>([
  ['missing', [/^Field required$/, 'ist erforderlich']],
  [
    'int_parsing',
    [/^Input should be a valid integer, unable to parse string as an integer$/, 'muss eine ganze Zahl sein'],
  ],
  ['int_type', [/^Input should be a valid integer$/, 'muss eine ganze Zahl sein']],
  [
    'int_from_float',
    [/^Input should be a valid integer, got a number with a fractional part$/, 'muss eine ganze Zahl sein'],
  ],
  [
    'float_parsing',
    [/^Input should be a valid number, unable to parse string as a number$/, 'muss eine Zahl sein'],
  ],
  ['float_type', [/^Input should be a valid number$/, 'muss eine Zahl sein']],
  ['string_type', [/^Input should be a valid string$/, 'muss ein Text sein']],
  ['greater_than_equal', [/^Input should be greater than or equal to (-?[\d.]+)$/, 'muss mindestens {n} sein']],
  ['greater_than', [/^Input should be greater than (-?[\d.]+)$/, 'muss größer als {n} sein']],
  ['less_than_equal', [/^Input should be less than or equal to (-?[\d.]+)$/, 'muss höchstens {n} sein']],
  ['less_than', [/^Input should be less than (-?[\d.]+)$/, 'muss kleiner als {n} sein']],
  ['string_too_short', [/^String should have at least (\d+) characters$/, 'muss mindestens {n} Zeichen lang sein']],
  ['string_too_long', [/^String should have at most (\d+) characters$/, 'darf höchstens {n} Zeichen lang sein']],
]);

const QUELLEN = ['body', 'query', 'path', 'header', 'cookie'];

/** Das benannte Feld am Ende von loc; ohne eines (der ganze Body fehlt) die „Eingabe“. */
function feldName(item: object): string {
  const loc = 'loc' in item && Array.isArray(item.loc) ? item.loc : [];
  let name = 'Eingabe';
  for (const segment of loc) {
    if (typeof segment === 'string' && !QUELLEN.includes(segment)) name = segment;
  }
  return `„${name}“`;
}

/** Den Text eines Listeneintrags: deutsch, soweit übersetzbar, sonst `msg`. */
export function validationItemText(item: object): string | null {
  if (!('msg' in item) || item.msg === undefined || item.msg === null) return null;
  // Pydantic stellt „Value error, “ vor den Text eines Validators: Der Praefix
  // ist englischer Standard, der Text dahinter setzt das Backend.
  const msg = String(item.msg).replace(/^Value error, /, '');
  const eintrag =
    'type' in item && typeof item.type === 'string' ? STANDARDTEXTE.get(item.type) : undefined;
  if (!eintrag) return msg;
  const [muster, satz] = eintrag;
  const treffer = muster.exec(msg);
  return treffer ? `${feldName(item)} ${satz.replace('{n}', treffer[1] ?? '')}` : msg;
}
