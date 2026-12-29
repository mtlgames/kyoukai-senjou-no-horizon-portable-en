"""Independent reviews through the review agent named in docs/decisions.md (D8), several at a time.

    python -X utf8 tools/review.py batches b004 b005 ..   one report per batch: work/review/bNNN.report.md
    python -X utf8 tools/review.py story [CHAPTER ..]     chapters without a current verdict: work/qa/story/reports/
    python -X utf8 tools/review.py fixes NAME ..          Critical/Important replacement lines of those reports to
                                                          work/tl/fix_NAME.tsv, checked; Minors to docs/polish.md
    python -X utf8 tools/review.py cycle b004 ..          merge what passes, review it, apply the fixes that pass; what
                                                          it prints as held back needs a hand-written line
    --agent SPEC (default codex), --jobs N (default 4), --redo (review batches that already have a report)

A report ends with `### Fixes`: key<TAB>English for every Critical and Important issue.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import batches
import tltext

ROOT = Path(__file__).resolve().parents[1]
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


def tool(*args):
    """(exit code, stdout) of one of this repo's tools."""
    p = subprocess.run([sys.executable, '-X', 'utf8', 'tools/' + args[0], *args[1:]], cwd=ROOT, capture_output=True,
                       text=True, encoding='utf8', errors='replace')
    if p.returncode:
        print('\n'.join((p.stdout + p.stderr).splitlines()[:60]))
    return p.returncode, p.stdout


def main(argv):
    agent, count = batches.opt(argv, '--agent', 'codex'), int(batches.opt(argv, '--jobs', 4))
    redo = '--redo' in argv
    mode, *names = [a for a in argv if a != '--redo']
    if mode == 'fixes':
        return fixes(names)
    if mode == 'cycle':
        return cycle(names, agent, count)
    jobs = []
    if mode == 'batches':
        for b in names:
            out = REVIEW / f'{b}.report.md'
            if redo or not out.exists():
                batches.pairs([b], REVIEW / f'{b}.txt')
                body = (REVIEW / f'{b}.txt').read_text(encoding='utf8')
                jobs.append((b, prompt('docs/reviewer-brief.md', body), out))
    elif mode == 'story':
        for f in sorted((STORY / 'chapters').glob('*.txt')):
            out = STORY / 'reports' / f'{f.stem}.md'
            if (not names or f.stem in names) and (redo or not out.exists()):
                jobs.append((f.stem, prompt('docs/story-reviewer-brief.md', f.read_text(encoding='utf8')), out))
    return run(jobs, agent, count)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
