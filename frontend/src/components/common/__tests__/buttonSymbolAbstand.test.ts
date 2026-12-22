import { describe, expect, it } from 'vitest';
import { HUELLEN, QUELLEN, klebendeSymbole, physischeRaender } from './buttonSymbolAbstandHelfer';

const HINWEIS = 'Abstand ans Symbol: me-1.5 (Symbol vor der Beschriftung) oder ms-1.5 (danach)';

const KLEBT = [
  `<Button onClick={() => go()}><Search className="h-4 w-4" aria-hidden="true" /> Zeitraum prüfen</Button>`,
  `<button className="inline-flex items-center"><Plus className="h-4 w-4" /> Hinzufügen</button>`,
  `<button className="inline-flex items-center">Weiter<ChevronRight className="h-4 w-4" /></button>`,
  `<Button>{on ? <Ban className="h-3.5 w-3.5" /> : <X className="h-3.5 w-3.5" />}{label}</Button>`,
  `<button className="hidden sm:inline-flex"><Plus className="h-4 w-4" />Text</button>`,
  `<Button>Los{' '}<Play className="h-4 w-4" /></Button>`,
  `<a className="inline-flex items-center" href="/a"><ChevronRight className="h-3 w-3" />Team A</a>`,
  `<Chip><span aria-hidden="true">Σ</span>Stunden</Chip>`,
  `<Chip>{spalte.aggregate && <span aria-hidden="true">Σ</span>}{spalte.label}</Chip>`,
  `<Button><Plus className="me-0" />Text</Button>`,
  `<Button><Plus className="-mr-1" />Text</Button>`,
  // Sieben Mutanten (#278):
  `<Button>{offen ? <ChevronUp className="h-4 w-4" /> : null}Details</Button>`,
  `<Button><Smartphone className="sm:mr-1.5 h-4 w-4" />Als App</Button>`,
  `<Button><span className="flex items-center"><Save className="h-4 w-4" />Speichern</span></Button>`,
  `<label className="inline-flex items-center"><Upload className="h-4 w-4" />Datei wählen</label>`,
  `<Button><MapPin className="h-4 w-4" />{orte.map((o) => <span key={o}>{o}</span>)}</Button>`,
  `<Button><Save className="h-4 w-4" /><Beschriftung>Speichern</Beschriftung></Button>`,
  `<button className={knopfKlasse(v)}><Plus className="h-4 w-4" />Text</button>`,
  `<button className={cls}><Plus className="h-4 w-4" />Text</button>`,
  `<Button><Plus className={klasse} />Text</Button>`,
  // Physische Randklassen wandern bei RTL nicht mit (#275):
  `<Button><Plus className="mr-1.5 h-4 w-4" />Text</Button>`,
  `<Button>Weiter<ChevronRight className="ml-1.5 h-4 w-4" /></Button>`,
  `<button className="inline-flex items-center"><Plus className="mr-1 h-4 w-4" />Text</button>`,
  `<a className="inline-flex items-center" href="/a"><ChevronRight className="mr-1 h-3 w-3" />Team A</a>`,
  `<Chip><span aria-hidden="true" className="mr-1">Σ</span>Stunden</Chip>`,
];
const OK = [
  `<Button><Search className="me-1.5 h-4 w-4" /> Zeitraum prüfen</Button>`,
  `<button className="inline-flex items-center gap-2"><Plus className="h-4 w-4" /> Hinzufügen</button>`,
  `<button className="inline-flex items-center">Weiter<ChevronRight className="ms-1.5 h-4 w-4" /></button>`,
  `<Button isLoading>{label}</Button>`,
  `<Button>{on ? <X className="me-1" /> : null}Text</Button>`,
  `<button className="rounded border"><Plus className="h-4 w-4" /> Text</button>`,
  `<button className="inline-flex items-center"><span className="ms-1"><Plus className="h-4 w-4" />Text</span></button>`,
  `<Button><span className="flex items-center"><Save className="me-1.5 h-4 w-4" />Speichern</span></Button>`,
  `<Button><span className="flex items-center gap-1.5"><Save className="h-4 w-4" />Speichern</span></Button>`,
  `<label className="inline-flex items-center gap-1.5"><Upload className="h-4 w-4" />Datei wählen</label>`,
  `<Button><MapPin className="me-1.5 h-4 w-4" />{orte.map((o) => <span key={o}>{o}</span>)}</Button>`,
  `<Button><Save className="me-1.5 h-4 w-4" /><Beschriftung>Speichern</Beschriftung></Button>`,
  `<button className={knopfKlasse('primary')}><Plus className="me-1.5 h-4 w-4" />Text</button>`,
  `<button className="flex flex-col items-center"><HardHat className="mb-1 h-4 w-4" /><span>Monteur</span></button>`,
  `<button className="flex items-center justify-between"><span>Gruppe</span><ChevronDown className="h-3.5 w-3.5" /></button>`,
  `<button className="flex items-center"><Plus className="h-4 w-4" /><span className="absolute -bottom-5">Pause</span></button>`,
  `<Link className="inline-flex items-center"><History className="h-4 w-4" /><span className="sr-only">Historie</span></Link>`,
  `<a className="inline-flex items-center" href="/a"><ChevronRight className="me-1 h-3 w-3" />Team A</a>`,
  `<Chip><span aria-hidden="true" className="me-1">Σ</span>Stunden</Chip>`,
  `<Button><Smartphone className="h-4 w-4 xl:me-1.5" /><span className="hidden xl:inline">Als App</span></Button>`,
  `<div className="flex items-center"><Plus className="h-4 w-4" />Text</div>`,
];

describe('Knopf: Symbol und Beschriftung haben Abstand (#219)', () => {
  it('bemängelt klebende Symbole und lässt Abstand, gap und Nicht-Knöpfe durch', () => {
    expect(HUELLEN.get('Button')).toEqual({ flex: true, gap: false });
    expect(HUELLEN.get('Chip')).toEqual({ flex: true, gap: false });
    for (const quelltext of KLEBT) {
      expect(klebendeSymbole(quelltext, 'beispiel.tsx', HUELLEN).map((f) => f.ort), quelltext).toEqual([
        'beispiel.tsx:1',
      ]);
    }
    for (const quelltext of OK) {
      expect(klebendeSymbole(quelltext, 'beispiel.tsx', HUELLEN), quelltext).toEqual([]);
    }
  });

  // Der Scan parst jede `.tsx`-Datei der Quelle: allein 2,5–3,5 s, zu nah am Standardlimit von 5 s,
  // sobald die Suite parallel läuft.
  it('führt in keinem Knopf ein Symbol ohne Abstand an die Beschriftung', () => {
    const klebend = QUELLEN.flatMap(({ datei, text }) =>
      klebendeSymbole(text, datei, HUELLEN).map((f) => `${f.ort}  ${f.text}`),
    );
    expect(klebend, HINWEIS).toEqual([]);
  }, 60_000);

  it('verwendet in keinem UI-Element physische mr-/ml-Klassen statt logischem me-/ms- (#275)', () => {
    const verboten = [
      `<ShieldCheck className="mr-1 inline h-3.5 w-3.5" />`,
      `<span className="ml-2 text-xs">inaktiv</span>`,
      `<div className="ml-auto flex gap-1" />`,
      `<input className="file:mr-3" />`,
      `<Button><Plus className="sm:mr-1.5 h-4 w-4" />Text</Button>`,
    ];
    for (const quelltext of verboten) {
      expect(physischeRaender(quelltext, 'beispiel.tsx').map((f) => f.ort), quelltext).toEqual([
        'beispiel.tsx:1',
      ]);
    }
    const funde = QUELLEN.flatMap(({ datei, text }) =>
      physischeRaender(text, datei).map((f) => `${f.ort}  ${f.text}`),
    );
    expect(funde, 'Physische mr-/ml-Klassen durch logisches me-/ms- ersetzen').toEqual([]);
  }, 60_000);
});
