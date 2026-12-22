import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

/**
 * Analyse zu #219 & #275: `Button` und `Chip` sind Flex-Container ohne `gap`, rohe Knöpfe und Links sind
 * fast immer Flex-Container. Ein Leerraum zwischen Symbol und Beschriftung wird dort nicht
 * gezeichnet. Der Abstand gehört logisch ans Symbol (`me-*` vor dem Text, `ms-*` danach) oder als `gap-*`
 * an den Knopf; physische `mr-*`/`ml-*`-Klassen wandern bei RTL nicht mit. `buttonSymbolAbstand.test.ts`
 * hält die Quelle darauf fest.
 */
const SRC = path.resolve(import.meta.dirname, '../../..');
const IST_GAP = /(^|:)(gap|gap-x|space-x)-/;
const IST_FLEX = /(^|:)(inline-)?flex$/;
const IST_KLASSEN_HELFER = new Set(['cn', 'clsx', 'twMerge', 'classNames']);
const BREAKPOINTS = ['sm', 'md', 'lg', 'xl', '2xl'] as const;
const IST_ANZEIGE_KLASSE = /^(block|inline|inline-block|flex|inline-flex|grid|inline-grid|table|table-cell)$/;
const IST_PHYSISCHER_RAND = /(^|:)-?(mr|ml)-(auto|\d+(?:\.\d+)?|\[[^\]]+\])$/;

type Klassen = string[] | null;
type Oeffnung = ts.JsxOpeningElement | ts.JsxSelfClosingElement;
type Glied =
  | { art: 'symbol'; elemente: Oeffnung[] }
  | { art: 'text'; text: string }
  | { art: 'inhalt'; element: Oeffnung };
interface Quelle {
  datei: string;
  text: string;
}
/** Komponente, die einen `<button>` als Wurzel zurückgibt; Flex und `gap` sitzen in ihr, nicht an der Aufrufstelle. */
interface Huelle {
  flex: boolean;
  gap: boolean;
}
interface Fund {
  ort: string;
  text: string;
}

function vereine(teile: Klassen[]): Klassen {
  const da = teile.filter((t): t is string[] => t !== null);
  return da.length === 0 ? null : da.flat();
}

/** Klassenteile eines Ausdrucks; `null`, wenn der Quelltext sie nicht hergibt (Props, berechnet). */
function sammle(ausdruck: ts.Expression, konstanten: Map<string, string[]>, gesehen: Set<ts.Node>): Klassen {
  if (ts.isStringLiteral(ausdruck) || ts.isNoSubstitutionTemplateLiteral(ausdruck)) return [ausdruck.text];
  if (ts.isTemplateExpression(ausdruck)) {
    return [ausdruck.head.text, ...ausdruck.templateSpans.map((s) => s.literal.text)];
  }
  if (ts.isIdentifier(ausdruck)) {
    if (gesehen.has(ausdruck)) return null;
    gesehen.add(ausdruck);
    return konstanten.get(ausdruck.text) ?? null;
  }
  if (ts.isConditionalExpression(ausdruck)) {
    return vereine([
      sammle(ausdruck.whenTrue, konstanten, gesehen),
      sammle(ausdruck.whenFalse, konstanten, gesehen),
    ]);
  }
  if (ts.isBinaryExpression(ausdruck)) {
    if (ausdruck.operatorToken.kind === ts.SyntaxKind.PlusToken) {
      return vereine([sammle(ausdruck.left, konstanten, gesehen), sammle(ausdruck.right, konstanten, gesehen)]);
    }
    return sammle(ausdruck.right, konstanten, gesehen);
  }
  if (ts.isParenthesizedExpression(ausdruck) || ts.isAsExpression(ausdruck) || ts.isNonNullExpression(ausdruck)) {
    return sammle(ausdruck.expression, konstanten, gesehen);
  }
  if (ts.isCallExpression(ausdruck)) {
    const callee = ts.isIdentifier(ausdruck.expression) ? ausdruck.expression.text : null;
    if (!callee || !IST_KLASSEN_HELFER.has(callee)) return null;
    return vereine(
      ausdruck.arguments.map((a) => (ts.isExpression(a) ? sammle(a, konstanten, gesehen) : null)),
    );
  }
  return null;
}

function attribut(stelle: Oeffnung, name: string, sf: ts.SourceFile): ts.JsxAttribute | undefined {
  return stelle.attributes.properties.find(
    (p): p is ts.JsxAttribute => ts.isJsxAttribute(p) && p.name.getText(sf) === name,
  );
}

function klassen(stelle: Oeffnung, sf: ts.SourceFile, konstanten: Map<string, string[]>): Klassen {
  const init = attribut(stelle, 'className', sf)?.initializer;
  if (init === undefined) return [];
  if (ts.isStringLiteral(init)) return init.text.split(/\s+/);
  if (ts.isJsxExpression(init) && init.expression) {
    return sammle(init.expression, konstanten, new Set())?.map((t) => t.split(/\s+/)).flat() ?? null;
  }
  return null;
}

/** Breakpoint, ab dem ein Inhaltselement sichtbar wird (z. B. `hidden xl:inline` -> `'xl'`); `null`, wenn immer sichtbar. */
function sichtbarAbBreakpoint(
  glied: Glied,
  sf: ts.SourceFile,
  konstanten: Map<string, string[]>,
): number | null {
  if (glied.art !== 'inhalt') return null;
  const teile = klassen(glied.element, sf, konstanten);
  if (!teile || !teile.includes('hidden')) return null;
  let fruehester: number | null = null;
  for (const t of teile) {
    const doppelpunkt = t.lastIndexOf(':');
    if (doppelpunkt === -1) continue;
    const bp = t.slice(0, doppelpunkt);
    const lokal = t.slice(doppelpunkt + 1);
    const idx = BREAKPOINTS.indexOf(bp as (typeof BREAKPOINTS)[number]);
    if (idx !== -1 && IST_ANZEIGE_KLASSE.test(lokal)) {
      fruehester = fruehester === null ? idx : Math.min(fruehester, idx);
    }
  }
  return fruehester;
}

/** `m`/`mx` gelten immer, die benannten Seiten nur, wenn verlangt. Berechnete Klassen gelten als unbekannt (`false`). */
function hatLuft(
  stelle: Oeffnung,
  sf: ts.SourceFile,
  konstanten: Map<string, string[]>,
  seiten: string[],
  labelAbBp: number | null = null,
) {
  const teile = klassen(stelle, sf, konstanten);
  if (teile === null) return false;
  return teile.some((t) => {
    // Negativ und `0` ist kein Abstand; unter einer Variante (`xl:me-1.5`) nur dann, wenn die Beschriftung erst dort (oder später) erscheint.
    if (t.startsWith('-') || /-0$/.test(t)) return false;
    const doppelpunkt = t.lastIndexOf(':');
    const variante = doppelpunkt === -1 ? '' : t.slice(0, doppelpunkt);
    const lokal = doppelpunkt === -1 ? t : t.slice(doppelpunkt + 1);
    const istRand = /^(m|mx)-/.test(lokal) || seiten.some((s) => lokal.startsWith(`${s}-`));
    if (!istRand) return false;
    if (variante === '') return true;
    if (labelAbBp === null) return false;
    const bpIdx = BREAKPOINTS.indexOf(variante as (typeof BREAKPOINTS)[number]);
    return bpIdx !== -1 && bpIdx <= labelAbBp;
  });
}

function istLeerAusdruck(ausdruck: ts.Expression): boolean {
  if (ts.isParenthesizedExpression(ausdruck)) return istLeerAusdruck(ausdruck.expression);
  return (
    ausdruck.kind === ts.SyntaxKind.NullKeyword ||
    ausdruck.kind === ts.SyntaxKind.FalseKeyword ||
    ausdruck.kind === ts.SyntaxKind.TrueKeyword ||
    (ts.isIdentifier(ausdruck) && ausdruck.text === 'undefined') ||
    (ts.isStringLiteralLike(ausdruck) && ausdruck.text === '')
  );
}

function istSymbolElement(knoten: ts.JsxSelfClosingElement | ts.JsxElement, sf: ts.SourceFile): boolean {
  const oeffnung = ts.isJsxElement(knoten) ? knoten.openingElement : knoten;
  const tag = oeffnung.tagName.getText(sf);
  // Ein Schmuck-Zeichen (`<span aria-hidden="true">Σ</span>`) ist ein Symbol; Komponenten mit Kindern (z. B. `<Beschriftung>Text</Beschriftung>`) sind Inhalt.
  const ariaHidden = attribut(oeffnung, 'aria-hidden', sf);
  const ariaInit = ariaHidden?.initializer;
  const schmuck =
    ariaHidden !== undefined &&
    (ariaInit === undefined || ['"true"', '{true}'].includes(ariaInit.getText(sf)));
  const hatKinder =
    ts.isJsxElement(knoten) && knoten.children.some((c) => !ts.isJsxText(c) || /\S/.test(c.text));
  return tag === 'svg' || schmuck || (/^[A-Z]/.test(tag) && !hatKinder);
}

/** Blatt-Elemente in `{on ? <A/> : <B/>}`, `{on ? <A/> : null}` oder `{on && <A/>}`; sonst `null`. */
function symboleImAusdruck(ausdruck: ts.Expression, sf: ts.SourceFile): Oeffnung[] | null {
  if (ts.isJsxSelfClosingElement(ausdruck)) return istSymbolElement(ausdruck, sf) ? [ausdruck] : null;
  if (ts.isJsxElement(ausdruck)) return istSymbolElement(ausdruck, sf) ? [ausdruck.openingElement] : null;
  if (ts.isParenthesizedExpression(ausdruck)) return symboleImAusdruck(ausdruck.expression, sf);
  if (ts.isConditionalExpression(ausdruck)) {
    const ja = symboleImAusdruck(ausdruck.whenTrue, sf);
    const nein = symboleImAusdruck(ausdruck.whenFalse, sf);
    if (ja && nein) return [...ja, ...nein];
    if (ja && istLeerAusdruck(ausdruck.whenFalse)) return ja;
    if (nein && istLeerAusdruck(ausdruck.whenTrue)) return nein;
    return null;
  }
  if (ts.isBinaryExpression(ausdruck)) return symboleImAusdruck(ausdruck.right, sf);
  return null;
}

function glieder(kinder: readonly ts.JsxChild[], sf: ts.SourceFile): Glied[] {
  return kinder.flatMap<Glied>((kind) => {
    if (ts.isJsxText(kind)) return /\S/.test(kind.text) ? [{ art: 'text', text: kind.text }] : [];
    if (ts.isJsxFragment(kind)) return glieder(kind.children, sf);
    if (ts.isJsxExpression(kind)) {
      const ausdruck = kind.expression;
      // Kommentar `{/* … */}` und leere `{}`: die öffentliche API gibt dafür keinen Ausdruck her.
      if (!ausdruck) return [];
      const elemente = symboleImAusdruck(ausdruck, sf);
      if (elemente) return [{ art: 'symbol', elemente }];
      // Nicht aufgelöstes JSX (z. B. `.map(...)`) gilt als gerenderter Inhalt, nicht als Symbol.
      return [{ art: 'text', text: ausdruck.getText(sf) }];
    }
    const oeffnung = ts.isJsxElement(kind) ? kind.openingElement : kind;
    return istSymbolElement(kind, sf)
      ? [{ art: 'symbol', elemente: [oeffnung] }]
      : [{ art: 'inhalt', element: oeffnung }];
  });
}

function konstantenVon(sf: ts.SourceFile): Map<string, string[]> {
  const konstanten = new Map<string, string[]>();
  (function besuche(knoten: ts.Node) {
    if (ts.isVariableDeclaration(knoten) && ts.isIdentifier(knoten.name) && knoten.initializer) {
      const werte = sammle(knoten.initializer, new Map(), new Set());
      if (werte) konstanten.set(knoten.name.text, werte);
    }
    ts.forEachChild(knoten, besuche);
  })(sf);
  return konstanten;
}

/** Komponenten, die einen `<button>` als Wurzel zurückgeben (z. B. `Chip`), mit dessen Flex und `gap`. */
function knopfHuellen(quellen: Quelle[]): Map<string, Huelle> {
  const huellen = new Map<string, Huelle>();
  for (const { text } of quellen) {
    const sf = ts.createSourceFile('x.tsx', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
    (function besuche(k: ts.Node) {
      const rumpf = ts.isArrowFunction(k) ? k.body : ts.isReturnStatement(k) ? k.expression : undefined;
      const wurzel = rumpf && ts.isParenthesizedExpression(rumpf) ? rumpf.expression : rumpf;
      if (wurzel && ts.isJsxElement(wurzel) && wurzel.openingElement.tagName.getText(sf) === 'button') {
        for (let p: ts.Node | undefined = k.parent; p; p = p.parent) {
          if (
            (ts.isFunctionDeclaration(p) || ts.isVariableDeclaration(p)) &&
            p.name &&
            ts.isIdentifier(p.name)
          ) {
            const teile = klassen(wurzel.openingElement, sf, konstantenVon(sf)) ?? [];
            // Gleicher Name in zwei Dateien (Common-`Chip`, Tafel-`Chip`): Flex, wenn eine es hat, `gap` nur, wenn alle es haben.
            const alt = huellen.get(p.name.text);
            const gap = teile.some((t) => IST_GAP.test(t));
            huellen.set(p.name.text, {
              flex: Boolean(alt?.flex) || teile.some((t) => IST_FLEX.test(t)),
              gap: alt === undefined ? gap : alt.gap && gap,
            });
            break;
          }
        }
      }
      ts.forEachChild(k, besuche);
    })(sf);
  }
  return huellen;
}

/** Meldet jedes Symbol, das in einem Knopf ohne Abstand direkt neben der Beschriftung steht. */
export function klebendeSymbole(quelltext: string, datei: string, huellen: Map<string, Huelle>): Fund[] {
  const sf = ts.createSourceFile(datei, quelltext, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const konstanten = konstantenVon(sf);
  const funde: Fund[] = [];

  (function besuche(knoten: ts.Node, imKnopf: boolean) {
    let naechsterImKnopf = imKnopf;
    if (ts.isJsxElement(knoten)) {
      if (pruefe(knoten.openingElement, knoten.children, imKnopf)) {
        naechsterImKnopf = true;
      }
    }
    ts.forEachChild(knoten, (kind) => besuche(kind, naechsterImKnopf));
  })(sf, false);

  return funde;

  function pruefe(oeffner: ts.JsxOpeningElement, kinder: readonly ts.JsxChild[], imKnopf: boolean): boolean {
    const tag = oeffner.tagName.getText(sf);
    const role = attribut(oeffner, 'role', sf)?.initializer;
    const huelle = huellen.get(tag);
    const knopfWurzel =
      huelle !== undefined ||
      ['button', 'a', 'Link', 'label'].includes(tag) ||
      (role !== undefined && ts.isStringLiteral(role) && ['button', 'tab'].includes(role.text));
    if (!knopfWurzel && !imKnopf) return false;
    const box = klassen(oeffner, sf, konstanten);
    const luft = (stelle: Oeffnung, seiten: string[], labelAbBp: number | null = null) =>
      hatLuft(stelle, sf, konstanten, seiten, labelAbBp);
    const hatGap = Boolean(huelle?.gap || box?.some((t) => IST_GAP.test(t)));
    const hatFlex = Boolean(huelle?.flex || box?.some((t) => IST_FLEX.test(t)));
    // Bei einem rohen Knopf mit berechneter Klasse (`box === null`) ist Flex unbekannt -> trotzdem prüfen;
    // bei verschachtelten Elementen im Knopf nur prüfen, wenn sie explizit Flex sind.
    const pruefbar = knopfWurzel ? hatFlex || box === null : hatFlex;
    if (
      !hatGap &&
      pruefbar &&
      !box?.some((t) => /(^|:)(flex-col(-reverse)?|justify-between)$/.test(t))
    ) {
      // Unsichtbare Inhalte sind keine Flex-Glieder: absolut positioniert (z. B. die Unterschrift
      // unter einem runden Knopf) oder nur für den Screenreader (Beschriftung eines Symbol-Knopfs).
      const folge = glieder(kinder, sf).filter(
        (g) =>
          !(
            g.art === 'inhalt' &&
            klassen(g.element, sf, konstanten)?.some((t) => /(^|:)(absolute|fixed|sr-only)$/.test(t))
          ),
      );
      folge.slice(0, -1).forEach((a, i) => {
        const b = folge[i + 1];
        if (a.art === 'symbol' && b.art !== 'symbol') {
          // Symbol vor dem Inhalt: es braucht logisch rechts (`me-`) Luft, oder der Inhalt links (`ms-`).
          const labelAbBp = sichtbarAbBreakpoint(b, sf, konstanten);
          const inhaltHatLuft = b.art === 'inhalt' && luft(b.element, ['ms']);
          if (!inhaltHatLuft && a.elemente.some((s) => !luft(s, ['me'], labelAbBp))) melden(a, b);
        } else if (b.art === 'symbol' && a.art !== 'symbol') {
          // Symbol nach dem Inhalt: es braucht logisch links (`ms-`) Luft, oder der Inhalt rechts (`me-`).
          const labelAbBp = sichtbarAbBreakpoint(a, sf, konstanten);
          const inhaltHatLuft = a.art === 'inhalt' && luft(a.element, ['me']);
          if (!inhaltHatLuft && b.elemente.some((s) => !luft(s, ['ms'], labelAbBp))) melden(a, b);
        }
      });
    }
    return knopfWurzel;

    function melden(a: Glied, b: Glied) {
      funde.push({
        ort: `${datei}:${sf.getLineAndCharacterOfPosition(oeffner.getStart(sf)).line + 1}`,
        text: (a.art === 'text' ? a.text : b.art === 'text' ? b.text : '').trim().slice(0, 50),
      });
    }
  }
}

/** Meldet jede physische Horizontal-Randklasse (`mr-*`/`ml-*`) in JSX-`className`-Attributen (#275). */
export function physischeRaender(quelltext: string, datei: string): Fund[] {
  const sf = ts.createSourceFile(datei, quelltext, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const konstanten = konstantenVon(sf);
  const funde: Fund[] = [];

  (function besuche(knoten: ts.Node) {
    if (ts.isJsxOpeningElement(knoten) || ts.isJsxSelfClosingElement(knoten)) {
      const teile = klassen(knoten, sf, konstanten) ?? [];
      const treffer = teile.filter((t) => IST_PHYSISCHER_RAND.test(t));
      if (treffer.length > 0) {
        funde.push({
          ort: `${datei}:${sf.getLineAndCharacterOfPosition(knoten.getStart(sf)).line + 1}`,
          text: treffer.join(' '),
        });
      }
    }
    ts.forEachChild(knoten, besuche);
  })(sf);

  return funde;
}

function quelltexte(): Quelle[] {
  const dateien: Quelle[] = [];
  (function lauf(dir: string) {
    for (const eintrag of fs.readdirSync(dir, { withFileTypes: true })) {
      const pfad = path.join(dir, eintrag.name);
      if (eintrag.isDirectory()) {
        if (eintrag.name !== '__tests__') lauf(pfad);
      } else if (/\.tsx$/.test(eintrag.name) && !/\.(test|spec)\.tsx$/.test(eintrag.name)) {
        dateien.push({
          datei: path.relative(SRC, pfad).replace(/\\/g, '/'),
          text: fs.readFileSync(pfad, 'utf8'),
        });
      }
    }
  })(SRC);
  return dateien;
}

export const QUELLEN = quelltexte();
export const HUELLEN = knopfHuellen(QUELLEN);
