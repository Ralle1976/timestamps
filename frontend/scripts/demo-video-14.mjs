#!/usr/bin/env node
/**
 * Produces training video 14 (resource type selection in the planner) from real
 * UI input. The script in demo-video-14-script.mjs is the single source of truth:
 * one spoken sentence per step, the clicks that belong to it and the result that
 * must be on screen when the sentence ends. Pipeline: narration per sentence →
 * timeline → Playwright recording (1280x720, 25 fps) that runs every step inside
 * its sentence window → mux → keyframes per step plus a timeline JSON as proof.
 *
 * Runs against a REAL stack whose demo tenant is freshly seeded (no Fahrzeug or
 * Maschine yet, see scripts/seed_demo.py --reset):
 *   VIDEO_BASE_URL=http://127.0.0.1:51277 VIDEO_EMAIL=… VIDEO_PASSWORD=… \
 *   node scripts/demo-video-14.mjs
 * Narration: VIDEO_TTS_PYTHON=<python with edge-tts>. Without it the video gets a
 * silent track and is timed from an estimated speaking rate.
 * The password is read from the environment only and never written anywhere.
 */
import { chromium } from '@playwright/test';
import { spawnSync } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { SCHRITTE, VIDEO } from './demo-video-14-script.mjs';

const base = process.env.VIDEO_BASE_URL ?? 'http://127.0.0.1:51277';
const email = process.env.VIDEO_EMAIL ?? '';
const passwort = process.env.VIDEO_PASSWORD ?? '';
const ttsPython = process.env.VIDEO_TTS_PYTHON ?? '';
const stimme = 'de-DE-ChristophNeural';
const tempo = '-4%';

const frontend = resolve(import.meta.dirname, '..');
const ausgabe = resolve(frontend, VIDEO.ausgabe);
const proof = resolve(frontend, 'visual-proof');
const tmp = resolve(frontend, '.demo-video-14');
/** Seconds before the first sentence: the cursor enters, the viewer orientates. */
const LEAD_IN = 0.9;
const ABSTAND = 0.5;
/** Static planner before the cursor enters: the longest freeze of the raw take. */
const RUHE_VOR_START = 2600;
const ZEICHEN_PRO_SEKUNDE = 15.5;

if (!email || !passwort) {
  console.error('VIDEO_EMAIL und VIDEO_PASSWORD muessen gesetzt sein.');
  process.exit(2);
}
rmSync(tmp, { recursive: true, force: true });
mkdirSync(tmp, { recursive: true });
mkdirSync(proof, { recursive: true });

function ffmpeg(args) {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...args], { encoding: 'utf8', maxBuffer: 256 << 20 });
  if (r.status !== 0) throw new Error(`ffmpeg ${args.slice(0, 3).join(' ')} fehlgeschlagen: ${r.stderr}`);
  return r;
}

function dauerVon(datei) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', datei], { encoding: 'utf8' });
  return Number(r.stdout.trim());
}

/** One mp3 per sentence; without TTS the duration is estimated from the text length. */
function vertonen() {
  const dauer = [];
  let stumm = !ttsPython;
  SCHRITTE.forEach((schritt, i) => {
    const datei = resolve(tmp, `satz-${i + 1}.mp3`);
    if (!stumm) {
      const r = spawnSync(ttsPython, ['-m', 'edge_tts', '--voice', stimme, '--rate', tempo, '--text', schritt.satz, '--write-media', datei], {
        encoding: 'utf8',
        cwd: tmp,
      });
      if (r.status !== 0 || r.error) {
        console.error(`TTS fuer Satz ${i + 1} fehlgeschlagen, weiter ohne Ton. ${r.error ?? r.stderr}`);
        stumm = true;
      }
    }
    dauer.push(stumm ? schritt.satz.length / ZEICHEN_PRO_SEKUNDE + 0.4 : dauerVon(datei));
  });

  let t = LEAD_IN;
  const zeitlinie = SCHRITTE.map((schritt, i) => {
    const start = t;
    const ende = start + dauer[i] + ABSTAND;
    t = ende;
    return { nr: i + 1, satz: schritt.satz, start, ende, sichtbar: schritt.sichtbar, aktionen: [] };
  });
  const gesamt = t + 1.6;
  const spur = resolve(tmp, 'narration.wav');

  if (stumm) {
    ffmpeg(['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-t', String(gesamt), spur]);
  } else {
    const eingaenge = [];
    const verzuege = [];
    zeitlinie.forEach((satz, i) => {
      eingaenge.push('-i', resolve(tmp, `satz-${i + 1}.mp3`));
      const ms = Math.round(satz.start * 1000);
      verzuege.push(`[${i}:a]aresample=48000,pan=stereo|c0=c0|c1=c0,adelay=${ms}|${ms}[a${i}]`);
    });
    const filter = `${verzuege.join(';')};${zeitlinie.map((_, i) => `[a${i}]`).join('')}amix=inputs=${zeitlinie.length}:normalize=0:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=11,apad=whole_dur=${gesamt}[out]`;
    ffmpeg([...eingaenge, '-filter_complex', filter, '-map', '[out]', '-ar', '48000', '-ac', '2', '-t', String(gesamt), spur]);
  }
  return { zeitlinie, gesamt, spur, stumm };
}

/** Cursor arrow, click ripple and caption bar on top of the page (pointer-events: none). */
const OVERLAY = `(() => {
  const einbauen = () => {
    if (document.getElementById('demo-cursor')) return;
    const cursor = document.createElement('div');
    cursor.id = 'demo-cursor';
    cursor.style.cssText = 'position:fixed;left:0;top:0;width:26px;height:26px;z-index:2147483646;pointer-events:none;transform:translate(-100px,-100px);filter:drop-shadow(0 1px 2px rgba(0,0,0,.5))';
    cursor.innerHTML = '<svg viewBox="0 0 24 24" width="26" height="26"><path d="M4 2l16 9.5-7.2 1.6L9 21z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.documentElement.appendChild(cursor);
    const caption = document.createElement('div');
    caption.id = 'demo-caption';
    caption.style.cssText = 'position:fixed;left:50%;bottom:22px;transform:translateX(-50%);max-width:1040px;z-index:2147483647;pointer-events:none;background:rgba(17,17,17,.88);color:#fff;font:600 21px/1.35 ui-sans-serif,system-ui,"Segoe UI",Roboto,sans-serif;padding:12px 22px;border-radius:12px;text-align:center;opacity:0;transition:opacity .25s';
    document.documentElement.appendChild(caption);
    const stil = document.createElement('style');
    stil.textContent = '@keyframes demo-klick{from{transform:scale(.4);opacity:1}to{transform:scale(1.5);opacity:0}}';
    document.head.appendChild(stil);
    addEventListener('mousemove', (e) => {
      cursor.style.transform = 'translate(' + (e.clientX - 3) + 'px,' + (e.clientY - 2) + 'px)';
    }, true);
    addEventListener('mousedown', (e) => {
      const ripple = document.createElement('div');
      ripple.style.cssText = 'position:fixed;left:' + (e.clientX - 22) + 'px;top:' + (e.clientY - 22) + 'px;width:44px;height:44px;border-radius:50%;border:3px solid #c2410c;z-index:2147483645;pointer-events:none;animation:demo-klick .5s ease-out forwards';
      document.documentElement.appendChild(ripple);
      setTimeout(() => ripple.remove(), 520);
    }, true);
    window.__demoCaption = (text) => {
      caption.textContent = text;
      caption.style.opacity = text ? '1' : '0';
    };
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', einbauen);
  else einbauen();
})();`;

async function einloggen(page) {
  await page.goto(`${base}/login`);
  await page.getByLabel('E-Mail').fill(email);
  await page.getByLabel('Passwort').fill(passwort);
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();
  await page.waitForURL(/\/dashboard$/, { timeout: 20_000 });
}

async function main() {
  const { zeitlinie, gesamt, spur, stumm } = vertonen();
  console.log(`Ton: ${stumm ? 'stumm' : `${stimme} ${tempo}`}, Laenge ${gesamt.toFixed(1)} s`);

  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: VIDEO.breite, height: VIDEO.hoehe },
    deviceScaleFactor: 1,
    locale: 'de-DE',
    timezoneId: 'Europe/Berlin',
    recordVideo: { dir: tmp, size: { width: VIDEO.breite, height: VIDEO.hoehe } },
  });
  await context.addInitScript(OVERLAY);
  const seitenfehler = [];
  const page = await context.newPage();
  page.on('pageerror', (fehler) => seitenfehler.push(String(fehler)));
  await einloggen(page);
  await page.goto(`${base}/planer`);
  await page.getByTestId('planer-ressourcentyp').waitFor({ timeout: 30_000 });
  await page.getByTestId(/^planer-zeile-/).first().waitFor();
  await page.waitForTimeout(1500);
  const platzhalter = {
    MITARBEITER_ZEILE: (await page.getByTestId(/^planer-zeile-/).first().getAttribute('data-testid')).slice('planer-zeile-'.length),
    SPRINTER: 'Sprinter Nord',
  };
  await page.waitForTimeout(RUHE_VOR_START);

  let stelle = { x: -40, y: -40 };
  const gleiten = async (nach) => {
    const schritte = Math.min(34, Math.max(6, Math.round(Math.hypot(nach.x - stelle.x, nach.y - stelle.y) / 16)));
    for (let i = 1; i <= schritte; i++) {
      await page.mouse.move(stelle.x + ((nach.x - stelle.x) * i) / schritte, stelle.y + ((nach.y - stelle.y) * i) / schritte);
      await page.waitForTimeout(14);
    }
    stelle = nach;
  };
  const ziel = (art, ...werte) => {
    const name = werte[0] in platzhalter ? platzhalter[werte[0]] : werte[0];
    if (art === 'klickLink') return page.getByRole('link', { name, exact: true }).or(page.getByRole('button', { name, exact: true })).first();
    if (art === 'klickText') return page.getByText(name, { exact: true }).first();
    if (art === 'waehle') return page.getByLabel(name, { exact: true }).first();
    if (art === 'zelle') return page.getByTestId(`planer-zeile-${name}`).locator('..').getByTestId(/^planer-zelle-/).nth(werte[1]);
    return page.getByTestId(name);
  };
  const aktion = async (befehl) => {
    const [art, ...werte] = befehl;
    if (art === 'warte') return page.waitForTimeout(werte[0]);
    const element = ziel(art, ...werte);
    await element.scrollIntoViewIfNeeded();
    await element.waitFor({ state: 'visible', timeout: 10_000 });
    const box = await element.boundingBox();
    await gleiten({ x: box.x + box.width / 2, y: box.y + box.height / 2 });
    if (art === 'zeiger') return;
    if (art === 'tipp') {
      await element.click();
      await page.keyboard.press('Control+A');
      await page.keyboard.type(werte[1], { delay: 55 });
      return;
    }
    await element.click();
    await page.waitForTimeout(140);
    if (art === 'waehle') {
      for (let n = 0; n < werte[1]; n++) await page.keyboard.press('ArrowDown');
      await page.keyboard.press('Enter');
      await page.waitForTimeout(150);
    }
  };

  // Video time = seconds since t0: the mux cuts the raw take at this instant.
  const t0 = Date.now();
  const uhr = () => (Date.now() - t0) / 1000;
  const bis = async (sekunden) => {
    const rest = sekunden * 1000 - (Date.now() - t0);
    if (rest > 0) await page.waitForTimeout(rest);
    return uhr();
  };
  await gleiten({ x: VIDEO.breite / 2, y: VIDEO.hoehe * 0.42 });
  let verspaetung = 0;
  for (const [i, schritt] of SCHRITTE.entries()) {
    const satz = zeitlinie[i];
    await bis(satz.start);
    await page.evaluate((text) => window.__demoCaption(text), satz.satz);
    for (const befehl of schritt.tun) {
      await aktion(befehl);
      satz.aktionen.push({ befehl: befehl.join(' '), fertig: Math.round(uhr() * 100) / 100 });
    }
    verspaetung = Math.max(verspaetung, (await bis(satz.ende)) - satz.ende);
    console.log(`Satz ${satz.nr}: letzte Aktion ${satz.aktionen.at(-1)?.fertig ?? '-'} s, Satz ${satz.start.toFixed(1)}–${satz.ende.toFixed(1)} s`);
  }
  await page.evaluate(() => window.__demoCaption(''));
  await bis(gesamt - 0.1);
  const video = page.video();
  await context.close();
  const roh = await video.path();
  await browser.close();

  // The raw take starts at its first painted frame. The cursor entering at t0
  // ends the longest freeze, so that frame is the origin of the narration too.
  const scan = spawnSync('ffmpeg', ['-hide_banner', '-i', roh, '-vf', "select='gt(scene,0.003)',showinfo", '-an', '-f', 'null', '-'], { encoding: 'utf8', maxBuffer: 256 << 20 });
  const wechsel = [...scan.stderr.matchAll(/pts_time:([\d.]+)/g)].map((m) => Number(m[1]));
  let ruhe = { dauer: 0, ende: 0 };
  for (let i = 1; i < wechsel.length; i++) {
    if (wechsel[i] - wechsel[i - 1] > ruhe.dauer) ruhe = { dauer: wechsel[i] - wechsel[i - 1], ende: wechsel[i] };
  }
  const vorspann = ruhe.ende;
  console.log(`Vorspann der Rohaufnahme: ${vorspann.toFixed(2)} s (laengste Ruhe ${ruhe.dauer.toFixed(2)} s, ${wechsel.length} Bildwechsel)`);

  ffmpeg(['-ss', vorspann.toFixed(3), '-i', roh, '-i', spur, '-t', gesamt.toFixed(3), '-map', '0:v', '-map', '1:a',
    '-r', '25', '-c:v', 'libvpx-vp9', '-crf', '34', '-b:v', '0', '-row-mt', '1', '-deadline', 'good', '-cpu-used', '2', '-pix_fmt', 'yuv420p',
    '-c:a', 'libopus', '-b:a', '96k', '-ar', '48000', '-ac', '2', ausgabe]);

  for (const satz of zeitlinie) {
    for (const [kuerzel, zeit] of [['a', satz.start + 0.7], ['b', satz.ende - 0.35]]) {
      ffmpeg(['-ss', zeit.toFixed(3), '-i', ausgabe, '-frames:v', '1', '-vf', 'scale=960:-1',
        resolve(proof, `video-14-s${String(satz.nr).padStart(2, '0')}-${kuerzel}.png`)]);
    }
  }
  writeFileSync(resolve(proof, 'video-14-zeitlinie.json'), `${JSON.stringify({
    video: VIDEO.ausgabe,
    ton: stumm ? 'stumm' : `edge-tts ${stimme} ${tempo}`,
    laengeSekunden: Math.round(gesamt * 10) / 10,
    keyframes: 'a = 0,7 s nach Satzbeginn (Bild vor der Aktion), b = 0,35 s vor Satzende (Ergebnis)',
    schritte: zeitlinie,
  }, null, 2)}\n`);
  rmSync(tmp, { recursive: true, force: true });

  console.log(`Fertig: ${ausgabe} (${gesamt.toFixed(1)} s)`);
  if (verspaetung > 0.05) console.log(`ACHTUNG: Aktionen haben die Saetze um bis zu ${verspaetung.toFixed(2)} s ueberzogen.`);
  if (seitenfehler.length) console.log(`Seitenfehler waehrend der Aufnahme:\n  ${seitenfehler.join('\n  ')}`);
}

main().catch((fehler) => {
  console.error(fehler);
  process.exit(1);
});
