#!/usr/bin/env python3
"""Generuje js/plans/maraton-2027.js z plan-maraton.md.

Użycie:
    python3 tools/gen-maraton.py

Z pliku .md brane są: linie nagłówkowe (Format / Tempa / Cel), „Założenia”,
tabele tygodni („Wprowadzenie”, „Faza I”, „Faza II”, „Faza III”), notatki pod
tabelami oraz „Zasady i korekty”. Reszta — w bloku USTAWIENIA.

UWAGA: skrypt nadpisuje plik wynikowy — ręczne zmiany w nim przepadną.
"""
import datetime as dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'plan-maraton.md'
OUT = ROOT / 'js' / 'plans' / 'maraton-2027.js'

# ── USTAWIENIA ────────────────────────────────────────────────────────────

PLAN_START = dt.date(2026, 10, 5)   # poniedziałek tygodnia B1

META = dict(
    id='maraton-2027',
    name='Maraton Juranda 2027',
    title='Maraton<br><em>Juranda</em> 2027',
    eyebrow='Lipowiec, 4.04.2027 · Daniels, VDOT 41',
    planStart=PLAN_START.isoformat(),
    raceDate='2027-04-04',
    quality={'Śr': 'J1', 'Sob': 'J2'},
    countdowns=[dict(label='do Półmaratonu Warszawskiego', date='2027-03-14')],
    stats=[
        dict(label='Start', value='04.04.2027'),
        dict(label='Cel', value='3:45–3:50', accent=True),
        dict(label='Tygodnie', value='8 + 18'),
        dict(label='Kilometraż', value='42 → 60 km'),
    ],
)
PACES_NOTE = '(Maraton Juranda, cel ok. 3:45–3:50)'

# (nagłówek sekcji w .md, id fazy, ikona, tytuł, daty, czy tygodnie bazowe)
PHASES = [
    ('## Wprowadzenie', 'p1', '🧱', 'Wprowadzenie — regeneracja i lekka jakość', '5.10 – 29.11.2026', True),
    ('## Faza I', 'p2', '⚡', 'Faza I — Próg i rytmy', '30.11.2026 – 10.01.2027', False),
    ('## Faza II', 'p3', '🔥', 'Faza II — Interwały i próg', '11.01 – 21.02.2027', False),
    ('## Faza III', 'p4', '🏁', 'Faza III — Specyfika maratonu i start', '22.02 – 4.04.2027', False),
]

BASE_LABELS = {
    'B1': 'Regeneracja', 'B2': 'Regeneracja', 'B3': 'Podbiegi', 'B4': 'P 3 km',
    'B5': 'R 8×200 m', 'B6': 'P 4 km', 'B7': 'Podbiegi + R', 'B8': 'Lżejszy · test 5 km',
}
LABELS = {
    '1': 'P 3×1,6 km · BD 16 km', '2': 'R 8×200 m · 6 km M', '3': 'P 4 km · BD 18 km',
    '4': 'Lżejszy · R 6×400 m', '5': 'P 4×1,6 km · BD 19 km', '6': 'R 10×200 m · 8 km M',
    '7': 'I 5×1 km · BD 22 km', '8': 'P 2×3,2 km · 12 km M', '9': 'Lżejszy · BD 20 km',
    '10': 'Start kontrolny 10 km', '11': 'I 6×1 km · BD 26 km', '12': 'P 3×3,2 km · 14 km M',
    '13': 'Lżejszy · BD 22 km', '14': 'P 4,8 + 3,2 km · BD 30 km', '15': 'Półmaraton Warszawa (próba)',
    '16': 'P 3×1,6 km · BD 18 km', '17': 'Taper · 10 km M', '18': 'Tydzień startowy',
}
TYP = {'4': 'regen', '9': 'regen', '13': 'regen', '17': 'regen',
       '10': 'test', '15': 'test', '18': 'start',
       '11': 'szczyt', '12': 'szczyt', '14': 'szczyt'}
# Tygodnie z inną rozpiską sesji J (start w niedzielę zamiast sobotniej J2)
WEEK_QUALITY = {'10': {'Śr': 'J1', 'Nd': 'J2'}, '15': {'Śr': 'J1', 'Nd': 'J2'},
                '18': {'Wt': 'J1', 'Nd': 'J2'}}

# Tempa z linii „Tempa … (VDOT 41, …): …” → karty legendy i chipy
ZONES = {
    'BS/BD': ('card-bs', 'pace-bs', 'bieg spokojny / długi (E)'),
    'M': ('card-m', 'pace-m', 'maraton'),
    'P': ('card-tp', 'pace-tp', 'próg'),
    'I': ('card-i', 'pace-i', 'interwał'),
    'R': ('card-r', 'pace-r', 'rytm'),
}
# Założenia zaczynające się tym tekstem → ramka zamiast kafelka
CALLOUT_PREFIX = 'Świadome odstępstwo'

# ── PARSOWANIE ────────────────────────────────────────────────────────────

md = SRC.read_text(encoding='utf-8')


def section(head):
    start = md.index(head)
    end = md.find('\n## ', start + 1)
    return md[start:end if end != -1 else len(md)]


def heading(sec):
    return sec.split('\n', 1)[0].lstrip('# ').strip()


def body(sec):
    return sec.split('\n', 1)[1]


def rows(sec):
    lines = [l for l in sec.splitlines() if l.startswith('|')]
    return [[c.strip() for c in l.strip().strip('|').split(' | ')] for l in lines[2:]]


def notes(sec):
    """Akapity poza tabelą (po niej)."""
    after = sec.split('\n|')[-1].split('\n', 1)
    text = after[1] if len(after) > 1 else ''
    return [l for l in text.split('\n') if l.strip() and not l.startswith('|')]


def inline(t):
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)


def jtags(t):
    return re.sub(r'\bJ([123])\b', r'<span class="q-tag q-tag-j\1">J\1</span>', t)


def paras(lines):
    return ''.join(f'<p>{inline(l)}</p>' for l in lines)


def label_split(t):
    """'Etykieta: tekst' → (etykieta, tekst); bez dwukropka — pierwsze słowo jako etykieta."""
    head, sep, rest = t.partition(': ')
    if sep and len(head) <= 40:
        return head, rest
    words = t.split(' ')
    n = 2 if len(words) > 1 and words[1].isupper() else 1   # „Nowy VDOT …”
    return ' '.join(words[:n]), ' '.join(words[n:])


def day(t):
    if t is None or t.strip() == 'wolne':
        return None
    t = inline(t)
    return re.sub(r' \((przerwa|ciągły|bez przerw)', r'\n(\1', t)


def week_dates(i):
    a = PLAN_START + dt.timedelta(weeks=i)
    b = a + dt.timedelta(days=6)
    if a.month == b.month:
        return f'{a.day}–{b.day}.{b.month:02d}'
    return f'{a.day}.{a.month:02d}–{b.day}.{b.month:02d}'


def km(s):
    return f'{s} km' if s[-1].isdigit() else s


def split_sunday(sob):
    """'… ; Nd 7.02: start …' w kolumnie Sob → (sobota, niedziela)."""
    m = re.match(r'(.+?); Nd \d+\.\d+: (.+)', sob)
    return (m.group(1), m.group(2)) if m else (sob, None)


# Linie nagłówkowe przed pierwszym '## '
top = md.split('\n## ', 1)[0].split('\n')[1:]
top = [l for l in top if l.strip()]
intro = {l.split(' ', 1)[0].rstrip(':'): l for l in top}   # Format / Tempa / Cel

# Założenia
zal = section('## Założenia')
facts, callout = [], None
for line in body(zal).split('\n'):
    if not line.startswith('- '):
        continue
    text = line[2:]
    lab, rest = label_split(text)
    if text.startswith(CALLOUT_PREFIX):
        callout = dict(title=lab, text=inline(rest))
    else:
        facts.append(dict(label=lab, text=jtags(inline(rest))))

# Zasady i korekty
zas = section('## Zasady i korekty')
rules = []
for line in body(zas).split('\n'):
    m = re.match(r'(\d+)\. (.+)', line)
    if m:
        lab, rest = label_split(m.group(2))
        rules.append(dict(num=m.group(1), label=lab, text=jtags(inline(rest))))

# Tempa
tempa_line = intro['Tempa']
vdot = re.search(r'VDOT \d+', tempa_line)
# nagłówek może mieć nawias z dwukropkiem w środku („(VDOT 41, test 5 km 26.11: 23:34)”)
zones = re.match(r'Tempa[^:(]*(?:\([^)]*\))?: (.+?)\. PB', tempa_line).group(1)
cards, chips = [], []
for z in zones.split(' · '):
    abbr, val = z.split(' ', 1)
    card_cls, chip_cls, name = ZONES[abbr]
    cards.append(dict(cls=card_cls, abbr=abbr.replace('/', ' / '), name=name, desc=f'Tempo /km: {val}'))
    chips.append(dict(cls=chip_cls, text=f"{abbr} {val.split(' (')[0]}"))
pb = re.search(r'PB = (.+?)\.(?: |$)', tempa_line)
if pb:
    cards.append(dict(cls='card-p', abbr='PB', name='przebieżki', desc=pb.group(1)))

faza2 = section('## Faza II')
faza3 = section('## Faza III')

META['legend'] = [
    dict(title=heading(zal), html=paras([intro['Format'], intro['Cel']]), facts=facts, callout=callout),
    dict(title=heading(zas), rules=rules),
    dict(title=f'Tempa treningowe ({vdot.group(0)})' if vdot else 'Tempa treningowe',
         cards=cards, after=paras(notes(faza2))),
    dict(title='Strategia na maraton',
         html=paras([l.removeprefix('Strategia na maraton: ') for l in notes(faza3)])),
]
META['paces'] = dict(label=f'Tempa {vdot.group(0)}' if vdot else 'Tempa', note=PACES_NOTE, chips=chips)

# Tygodnie
phases, idx = [], 0
for head, pid, icon, title, dates, is_base in PHASES:
    weeks = []
    for r in rows(section(head)):
        n = r[0].split()[0]
        if is_base:
            # Od | Wt | Czw | Sob | Nd | Suma
            days = dict(Pn=None, Wt=day(r[2]), Śr=None, Czw=day(r[3]), Pt=None, Sob=day(r[4]), Nd=day(r[5]))
            q = {}
            if r[2].startswith('J: '):
                q['Wt'] = 'J1'
                days['Wt'] = day(r[2][len('J: '):])
            if 'TEST' in r[5]:
                q['Nd'] = 'J2'
            typ = 'regen' if '(regeneracja)' in r[0] else 'test' if 'test' in r[0] else 'bud'
            w = dict(id=n, label=f'{BASE_LABELS[n]} · {km(r[6])}',
                     dates=week_dates(idx), typ=typ, quality=q, days=days)
        else:
            # Od | Wt | Śr | Czw | Pt | Sob | Suma
            sob, nd = split_sunday(r[6])
            days = dict(Pn=None, Wt=day(r[2]), Śr=day(r[3]), Czw=day(r[4]), Pt=day(r[5]),
                        Sob=day(sob), Nd=day(nd))
            w = dict(id=f'T{n}', label=f'{LABELS[n]} · {km(r[7])}',
                     dates=week_dates(idx), typ=TYP.get(n, 'jak'), days=days)
            if n in WEEK_QUALITY:
                w['quality'] = WEEK_QUALITY[n]
        weeks.append(w)
        idx += 1
    phase = dict(id=pid)
    if is_base:
        phase['quality'] = {}
    phase.update(icon=icon, title=title, dates=dates, weeks=weeks)
    phases.append(phase)

assert [len(p['weeks']) for p in phases] == [8, 6, 6, 6], [len(p['weeks']) for p in phases]

# ── ZAPIS ─────────────────────────────────────────────────────────────────

def js(v, ind=0):
    p = '  ' * ind
    if isinstance(v, dict):
        return '{\n' + ''.join(f'{p}  {k}: {js(x, ind + 1)},\n' for k, x in v.items()) + p + '}'
    if isinstance(v, list):
        if all(isinstance(x, str) for x in v):
            return json.dumps(v, ensure_ascii=False)
        return '[\n' + ''.join(f'{p}  {js(x, ind + 1)},\n' for x in v) + p + ']'
    if v is None:
        return 'null'
    return json.dumps(v, ensure_ascii=False)


OUT.write_text(f'export const meta = {js(META)};\n\nexport const phases = {js(phases)};\n', encoding='utf-8')
print(f'Zapisano {OUT.relative_to(ROOT)}: {idx} tygodni')
