"""Independent reviews through the review agent named in docs/decisions.md (D8), several at a time.

    python -X utf8 tools/review.py batches b004 b005 ..   one report per batch: work/review/bNNN.report.md
    python -X utf8 tools/review.py story [CHAPTER ..]     chapters without a current verdict: work/qa/story/reports/
    python -X utf8 tools/review.py fixes NAME ..          Critical/Important replacement lines of those reports to
                                                          work/tl/fix_NAME.tsv, checked; Minors to docs/polish.md
    python -X utf8 tools/review.py cycle b004 ..          merge what passes, review it, apply the fixes that pass; what
                                                          it prints as held back needs a hand-written line
    python -X utf8 tools/review.py batches p001 ..        the same for composed text: parts and every line made from them
    python -X utf8 tools/review.py judge                  ask about each Critical/Important finding that was not taken as
                                                          suggested and has no ruling: work/review/judge_NN.md
    python -X utf8 tools/review.py judged                 record those answers in docs/review-rulings.tsv; still open ones
                                                          go to work/review/judge_open.tsv
    python -X utf8 tools/review.py rule FILE              record rulings by hand: review, key, fixed|rejected, reason
    python -X utf8 tools/review.py gate                   fails on lines no review covered and on unsettled findings
    --agent SPEC (default codex), --jobs N (default 4), --redo (review batches that already have a report),
    --final (story: no Minor notes)

A report ends with `### Fixes`: key<TAB>English for every Critical and Important issue.
"""
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import batches
import compose
import tltext

ROOT = Path(__file__).resolve().parents[1]
RULINGS = ROOT / 'docs/review-rulings.tsv'
REVIEW = ROOT / 'work/review'
STORY = ROOT / 'work/qa/story'
POLISH = ROOT / 'docs/polish.md'
FIXES = '''
After the Assessment add a last section, exactly:
### Fixes
one line per Critical and Important issue: `key<TAB>full replacement English line` (a real tab, no bullets, no quotes
added around the line, nothing else on it). Rules for these lines: spoken lines keep one pair of double quotes around
the whole line and single quotes inside; at most about 125 letters; ASCII only; no square brackets other than tags in the
Japanese; glossary names exactly; no line breaks except a literal \\n that the current English has. Only list a line you
would really replace: a matter of taste is Minor. Write `(none)` if there are none.
Everything you need is in this prompt; you can't run commands. Report on every part, down to the END line.
'''


def read(path):
    return (ROOT / path).read_text(encoding='utf8')


def cast():
    """The who-is-who table and plot paragraphs of the synopsis, without file lists."""
    return '\n'.join(x for x in read('docs/synopsis.md').splitlines() if not x.startswith('scripts:'))


def terms(text):
    jp = re.sub(r'\\n', '', text)
    return '\n'.join(f"{j} = {' / '.join(ens)}" for jps, ens, _ in batches.glossary(True) for j in jps
                     if batches.has_term(jp, j))


FINAL = """

# FINAL READ
The Minor notes of every earlier round are settled. Read the whole text as before, but report Critical and Important
issues only: a wrong meaning, a lost plot point or joke, broken English, a wrong name, a voice that is clearly not the
speaker's. Leave the Minor section empty. A preference between two good wordings is not an issue."""


def prompt(brief, body):
    return '\n\n'.join([read(brief) + FIXES, '# docs/style-reference.md\n' + read('docs/style-reference.md'),
                        '# docs/synopsis.md\n' + cast(), '# Glossary rows in this text\n' + terms(body),
                        '# TEXT TO REVIEW\n' + body])


def ask(name, text, out, agent):
    out.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([sys.executable, '-X', 'utf8', 'tools/skill.py', 'review_agent.py', agent, '--out', str(out)],
                       input=text, cwd=ROOT, capture_output=True, text=True, encoding='utf8', errors='replace')
    ok = p.returncode == 0 and out.exists() and '### Fixes' in out.read_text(encoding='utf8')
    if not ok and out.exists():
        out.rename(out.with_suffix('.bad'))
    return name, ok, (p.stdout + p.stderr)[-300:]


def run(jobs, agent, count):
    failed = 0
    with ThreadPoolExecutor(count) as pool:
        for name, ok, log in pool.map(lambda j: ask(*j, agent), jobs):
            failed += not ok
            print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ': ' + log.strip()), flush=True)
    return 1 if failed else 0


def split_report(text):
    """({key: English}, [minor lines], assessment line)"""
    fixes = {}
    for line in text.split('### Fixes', 1)[-1].splitlines():
        m = re.match(r'[`>* -]*([0-9A-Z]{4})`?(?:\t+| *<TAB> *| {2,})(.+?)`?\s*$', line)
        if m:
            fixes[m[1]] = m[2]
    minor = re.search(r'#+ *Minor.*?\n(.*?)(?=\n#+ |\Z)', text, re.S)
    lines = [re.sub(r'^[-* ]+', '', x) for x in (minor[1] if minor else '').splitlines()]
    verdict = re.search(r'#+ *Assessment.*?\n+(.+)', text)
    return fixes, [x for x in lines if re.match(r'`?[0-9A-Z]{4}\b', x)], verdict[1] if verdict else ''


def fixes(names):
    entries, bad = batches.index(), 0
    polish = POLISH.read_text(encoding='utf8') if POLISH.exists() else '# Polish pass\n\n'
    for name in names:
        report = REVIEW / f'{name}.report.md'
        if not report.exists():
            report = STORY / 'reports' / f'{name}.md'
        new, minor, verdict = split_report(report.read_text(encoding='utf8'))
        good, held = {}, []
        for k, en in new.items():
            wrong = batches.problems(entries[k], en, batches.glossary()) if k in entries else ['unknown key']
            if wrong:
                held.append(f'  {k}: {"; ".join(wrong)}: {en!r}')
            else:
                good[k] = en
        (ROOT / f'work/tl/fix_{name}.tsv').write_text(''.join(f'{k}\t{en}\n' for k, en in good.items()),
                                                     encoding='utf8', newline='\n')
        for line in minor:
            if line not in polish:
                polish += f'- [ ] {line}\n'
        bad += len(held)
        print(f'{name}: {len(good)} fixes, {len(held)} held back, {len(minor)} minor. {verdict[:140]}')
        print('\n'.join(held))
    POLISH.write_text(polish, encoding='utf8', newline='\n')
    return 1 if bad else 0


def cycle(names, agent, count):
    """Merge the batches that pass their check, review them, apply the reviewers' fixes that pass it too."""
    log = tool('batches.py', 'merge', *names)[1]
    ready = [b for b in names if f'{b}: OK\n' in log]
    print('merged', ready, 'not passing', sorted(set(names) - set(ready)), flush=True)
    batches.loaded.cache_clear()
    jobs = []
    for b in ready:
        batches.pairs([b], REVIEW / f'{b}.txt')
        body = (REVIEW / f'{b}.txt').read_text(encoding='utf8')
        jobs.append((b, prompt('docs/reviewer-brief.md', body), REVIEW / f'{b}.report.md'))
    failed = run(jobs, agent, count)
    done = [b for b in ready if (REVIEW / f'{b}.report.md').exists()]
    failed |= fixes(done)
    if done:
        failed |= tool('batches.py', 'fix', *[f'work/tl/fix_{b}.tsv' for b in done])[0]
    return failed


def part_ids():
    """{'P0A1': parts.tsv row}: P and the row number in base 36."""
    return {'P' + tltext.key(n)[1:]: r for n, r in enumerate(compose.table())}


def part_pairs(name):
    """work/review/pNNN.txt: the batch's parts, each with every line composed from it as the first part (or two samples).
    The last batch also takes the parts no batch lists."""
    ids = part_ids()
    batch = {tuple(r[1::-1]): p.stem for p in sorted(batches.TL.glob('p???.tsv')) for r in batches.read_tsv(p)}
    last = max(batch.values())
    led, used = defaultdict(list), defaultdict(list)
    for e, need, _ in compose.recipes():
        led[need[0]].append(e)
        for p in need[1:]:
            used[p].append(e)
    text, seen, lines = [], [], []
    for i, r in ids.items():
        part = (r[1], r[0])
        if batch.get(part, last) != name:
            continue
        seen.append(f'{i}\t{batches.digest(r[4])}\n')
        text.append(f'>> {i} | {r[1]}{f", {r[3]} letters" if r[3] else ""} | {r[0]}\n   {r[4]}\n')
        text += [f'     {e["id"]} {e["box"]} | {e["jp"]} | {e["en"]}\n' for e in led[part] or used[part][:2]]
        lines += [f'{e["id"]}\t{batches.digest(e["en"])}\n' for e in led[part]]
    (REVIEW / f'{name}.txt').write_text(''.join(text) + f'## END - {len(seen)} entries\n', encoding='utf8', newline='\n')
    (REVIEW / f'{name}.txt.hashes').write_text(''.join(seen + lines), encoding='utf8', newline='\n')


def english():
    """{key: English now} of script entries and parts."""
    return {k: e['en'] for k, e in batches.index().items()} | {i: r[4] for i, r in part_ids().items()}


def findings():
    """[(review, key, severity, report line, suggested English)] of every Critical and Important finding."""
    out = []
    for path in sorted(REVIEW.glob('[bp][0-9][0-9][0-9].report.md')):
        text = path.read_text(encoding='utf8')
        fix, major = split_report(text)[0], {}
        for severity in ('Critical', 'Important'):
            section = re.search(r'#+ *' + severity + r'.*?\n(.*?)(?=\n#+ |\Z)', text, re.S)
            for line in (section[1] if section else '').splitlines():
                if m := re.match(r'[-*` ]*([0-9A-Z]{4})\b', line):
                    major.setdefault(m[1], (severity, line.strip()))
        for k in fix:
            major.setdefault(k, ('Important', '(only in the report\'s Fixes list)'))
        out += [(path.name[:4], k, *v, fix.get(k, '')) for k, v in major.items()]
    return out


def flat(en):
    return ' '.join(en.replace(tltext.BR, ' ').split())


def rulings():
    """{(review, key): (digest of the English ruled on, ruling, reason)}"""
    rows = batches.read_tsv(RULINGS) if RULINGS.exists() else []
    return {(r[0], r[1]): tuple(r[2:5]) for r in rows}


def unsettled():
    """Findings whose suggestion was not taken and whose present English has no ruling."""
    now, ruled = english(), rulings()
    return [f for f in findings() if f[1] not in now or not (f[4] and flat(now[f[1]]) == flat(f[4]))
            and ruled.get(f[:2], ('',))[0] != batches.digest(now[f[1]])]


def rule(rows):
    """Add [(review, key, ruling, reason)] for the English as it is now."""
    now, table = english(), rulings()
    for review, k, ruling, reason in rows:
        if ruling not in ('fixed', 'rejected') or not reason.strip():
            sys.exit(f'{review} {k}: a ruling is fixed or rejected, with a reason')
        table[review, k] = (batches.digest(now[k]), ruling, ' '.join(reason.split()))
    RULINGS.write_text('# review\tkey\tdigest of the English ruled on\truling\treason (tools/review.py gate reads this)\n'
                       + ''.join('\t'.join(k + v) + '\n' for k, v in sorted(table.items())), encoding='utf8', newline='\n')


JUDGE = '''You settle old review findings on a JP->English fan translation of a PSP game. Read-only; everything is in this prompt.
Each `>>` item has the Japanese, the English NOW in the game (often changed since the review), and the FINDING with its
suggestion. Decide from the Japanese, the glossary rows and the room (lines x letters; a hard limit, about 8 px a letter):
- resolved: NOW no longer has the problem.
- rejected: the finding is wrong, or its suggestion breaks a glossary ruling, and NOW is right. Say why.
- open: NOW still loses or changes something the player needs, or misreads the Japanese. Give a full replacement line that
  fits the room, ASCII only, glossary names exactly, literal \\n only where NOW has one.
Answer with exactly one line per item, nothing else: `review<TAB>key<TAB>resolved|rejected|open<TAB>reason (under 20
words)<TAB>replacement, or - when not open`. Real tabs. Then the last line `### Fixes`.
'''


def judge(agent, count):
    """Ask the review agent about every unsettled finding: work/review/judge_NN.txt and .md."""
    now, entries, parts = english(), batches.index(), part_ids()
    for old in REVIEW.glob('judge_*'):
        old.unlink()
    items = []
    for review, k, severity, line, fix in unsettled():
        e = entries.get(k)
        jp, room = (e['jp'], f"{e['box']} {batches.limit_label(e)}") if e else (parts[k][0], f'part, {parts[k][3]} letters')
        items.append(f'>> {review} {k} {batches.digest(now[k])} | {severity} | {room} | {jp}\n   NOW: {now[k]}\n'
                     f'   FINDING: {line}\n   SUGGESTED: {fix}\n')
    jobs = []
    for n in range(0, len(items), 55):
        body, name = ''.join(items[n:n + 55]), f'judge_{n // 55 + 1:02}'
        (REVIEW / f'{name}.txt').write_text(body, encoding='utf8', newline='\n')
        jobs.append((name, '\n\n'.join([JUDGE, '# Glossary rows\n' + terms(body), '# ITEMS\n' + body]), REVIEW / f'{name}.md'))
    return run(jobs, agent, count)


def judged():
    """Record the judges' resolved and rejected rulings; list the open ones with their replacements."""
    now, rows, left = english(), [], []
    asked = {tuple(m) for p in REVIEW.glob('judge_*.txt')
             for m in re.findall(r'^>> (\w{4}) (\w{4}) (\w{10}) ', p.read_text(encoding='utf8'), re.M)}
    for path in sorted(REVIEW.glob('judge_*.md')):
        for line in path.read_text(encoding='utf8').splitlines():
            r = line.split('\t')
            if r[0] == 'review' and len(r) > 1:  # copied from the format line, sometimes with the digest as the key
                hits = [(review, k) for review, k, digest in asked if r[1] in (k, digest)]
                r[:2] = hits[0] if len(hits) == 1 else ('', '')
            if len(r) != 5 or r[1] not in now:
                continue
            same = (r[0], r[1], batches.digest(now[r[1]])) in asked
            if r[2] in ('resolved', 'rejected') and same:
                rows.append((r[0], r[1], 'fixed' if r[2] == 'resolved' else 'rejected', r[3]))
            elif r[2] == 'open' and flat(now[r[1]]) == flat(r[4]):
                rows.append((r[0], r[1], 'fixed', r[3]))
            elif r[2] == 'open' and same:
                left.append(r)
    rule(rows)
    print(f'{len(rows)} rulings recorded, {len(left)} open')
    (REVIEW / 'judge_open.tsv').write_text(''.join('\t'.join(r) + '\n' for r in left), encoding='utf8', newline='\n')
    return 0


def gate():
    """Every translated line was in a reviewed batch or is made of reviewed parts, and every major finding is settled."""
    done = [p.name[:4] for p in REVIEW.glob('[bp][0-9][0-9][0-9].report.md')]
    seen = {r[0] for d in done if (REVIEW / f'{d}.txt.hashes').exists()
            for r in batches.read_tsv(REVIEW / f'{d}.txt.hashes')}
    lost = [i for i in part_ids() if i not in seen] + [
        k for k, e in batches.index().items()
        if k not in seen and batches.WORDS.search(batches.CODE.sub('', e['jp']))]
    wait = [p.stem for p in batches.TL.glob('[bp][0-9][0-9][0-9].tsv') if p.stem not in done]
    left = unsettled()
    print(f'{len(done)} reviews, {len(findings())} Critical/Important findings, {len(left)} unsettled; '
          f'{len(lost)} lines in no review; {len(wait)} batches without a report')
    for label, names in (('unsettled', [' '.join(f[:3]) for f in left]), ('no review', lost), ('no report', wait)):
        if names:
            print(f'  {label}: {names[:20]}')
    return int(bool(left or lost or wait))


def tool(*args):
    """(exit code, stdout) of one of this repo's tools."""
    p = subprocess.run([sys.executable, '-X', 'utf8', 'tools/' + args[0], *args[1:]], cwd=ROOT, capture_output=True,
                       text=True, encoding='utf8', errors='replace')
    if p.returncode:
        print('\n'.join((p.stdout + p.stderr).splitlines()[:60]))
    return p.returncode, p.stdout


def main(argv):
    agent, count = batches.opt(argv, '--agent', 'codex'), int(batches.opt(argv, '--jobs', 4))
    redo, last = '--redo' in argv, '--final' in argv
    mode, *names = [a for a in argv if a not in ('--redo', '--final')]
    if mode == 'fixes':
        return fixes(names)
    if mode == 'cycle':
        return cycle(names, agent, count)
    if mode in ('gate', 'judged'):
        return gate() if mode == 'gate' else judged()
    if mode == 'judge':
        return judge(agent, count)
    if mode == 'rule':
        rule([tuple(line.split('\t')) for f in names for line in read(f).splitlines() if line])
        return 0
    jobs = []
    if mode == 'batches':
        for b in names:
            out = REVIEW / f'{b}.report.md'
            if redo or not out.exists():
                if b[0] == 'p':
                    part_pairs(b)
                else:
                    batches.pairs([b], REVIEW / f'{b}.txt')
                body = (REVIEW / f'{b}.txt').read_text(encoding='utf8')
                jobs.append((b, prompt(f"docs/{'parts-' * (b[0] == 'p')}reviewer-brief.md", body), out))
    elif mode == 'story':
        for f in sorted((STORY / 'chapters').glob('*.txt')):
            out = STORY / 'reports' / f'{f.stem}.md'
            if (not names or f.stem in names) and (redo or not out.exists()):
                text = prompt('docs/story-reviewer-brief.md', f.read_text(encoding='utf8'))
                jobs.append((f.stem, text + FINAL * last, out))
    return run(jobs, agent, count)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
