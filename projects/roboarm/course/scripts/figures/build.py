#!/usr/bin/env python3
"""Собирает SVG-схемы и вставляет их в docs/*.html.

  build.py                 обновить схемы в уроках
  build.py --check         ничего не писать; код 1, если схемы в уроках устарели
  build.py --preview DIR   сохранить каждую схему отдельным SVG

Место схемы в уроке — пара маркеров <!-- fig:имя --> … <!-- /fig:имя -->.
Подпись (<figcaption>) правится прямо в уроке: сборка её не трогает.
Мини-схемы справочника ищутся по точному названию термина.
Нужен numpy.
"""
import re
import sys
from pathlib import Path

import assembly
import bearings_feedback
import glossary
import kinematics
import mechanics
from svg import BG, figure

DOCS = Path(__file__).resolve().parents[2] / 'docs'

FIG, CAPTION = {}, {}
for module in (kinematics, assembly, mechanics, bearings_feedback):
    for name, item in module.FIG.items():
        FIG[name], CAPTION[name] = item if isinstance(item, tuple) else (item, None)


def lesson(html, used):
    def block(m):
        name, body = m['name'], m['body'] or ''
        if name not in FIG:
            raise SystemExit(f'нет схемы «{name}» для маркера fig:{name}')
        used.add(name)
        bare = name.startswith('variant')  # в карточках компоновок нет <figure>
        pad = 8 if bare else 4
        if '<svg' in body:
            svg = FIG[name].out(pad if bare else pad + 2)
            body = re.sub(r'<svg.*</svg>', lambda _: svg, body, count=1, flags=re.S)
        elif bare:
            body = '\n' + ' ' * pad + FIG[name].out(pad) + '\n' + ' ' * pad
        else:
            body = '\n' + figure(FIG[name], CAPTION[name] or '', pad) + ' ' * pad
        return f'<!-- fig:{name} -->{body}<!-- /fig:{name} -->'
    return re.sub(r'<!-- fig:(?P<name>[\w-]+) -->(?:(?P<body>(?:(?!<!-- fig:).)*?)<!-- /fig:(?P=name) -->)?', block, html, flags=re.S)


def terms(html, used):
    def entry(m):
        term = m['term']
        if term not in glossary.G:
            return m[0]
        used.add(term)
        pic = f'        <div class="glossary-pic">{glossary.G[term].out(8)}</div>\n'
        return m['head'] + pic + '      </div>\n'
    return re.sub(r'(?P<head>      <div class="glossary-entry">\n        <div><div class="glossary-term">(?P<term>[^<]*)</div>[^\n]*\n'
                  r'        <div class="glossary-def">[^\n]*\n)(?:        <div class="glossary-pic">.*?</svg></div>\n)?      </div>\n',
                  entry, html, flags=re.S)


def main(args):
    if args[:1] == ['--preview'] and len(args) == 2:
        out = Path(args[1])
        out.mkdir(parents=True, exist_ok=True)
        for i, (name, svg) in enumerate([*FIG.items(), *glossary.G.items()]):
            file = name if name in FIG else f'glossary-{i - len(FIG):02d}'
            (out / f'{file}.svg').write_text(svg.out(0).replace('<svg ', f'<svg style="background:{BG}" ', 1))
        return 0
    if args not in ([], ['--check']):
        print(__doc__)
        return 2
    used, stale = set(), []
    for page in sorted(DOCS.glob('*.html')):
        old = page.read_text()
        new = lesson(old, used)
        if page.name == 'glossary.html':
            new = terms(new, used)
        if new != old:
            stale.append(page.name)
            if not args:
                page.write_text(new)
    lost = (set(FIG) | set(glossary.G)) - used
    if lost:
        print('нет места в уроках:', ', '.join(sorted(lost)))
    if stale:
        print('устарели:' if args else 'обновлены:', ', '.join(stale))
    return 1 if lost or (args and stale) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
