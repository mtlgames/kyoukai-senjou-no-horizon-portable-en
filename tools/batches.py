"""Translation batches (docs/translator-brief.md): split untranslated text, check translator output, merge it back.

    python -X utf8 tools/batches.py split [--size 6000] [--only REGEX] [--form REGEX]
                                                          work/tl/bNNN.tsv and build/terms_bNNN.txt for untranslated JP
                                                          (REGEX on the script file name / window form)
    python -X utf8 tools/batches.py auto                  fill lines that are only punctuation
    python -X utf8 tools/batches.py check [bNNN ...] [--overflow-out FILE]   a batch's output; with no batch, the phase
                                                          gate: every line, glossary, reviews, story pass, graphics rows
    python -X utf8 tools/batches.py merge bNNN ... [--overwrite]   check, then write the English into script/
    python -X utf8 tools/batches.py fix FILE [--dry] [--since PAIRS]   review fixes, key<TAB>English rows from any
                                                          batches: check, then overwrite (--dry: check only); --since:
                                                          skip and list rows whose English changed after that pairs file
                                                          (default: the work/review/ one FILE is named after, as
                                                          fix_b012.tsv for b012.txt; `--since none` turns it off)
    python -X utf8 tools/batches.py lint                  whole script: check, and every JP line has English or a
                                                          script/keep_jp.txt line "key reason"
    python -X utf8 tools/batches.py pairs bNNN ... --out FILE   reviewer pairs file, +-2 context lines
    python -X utf8 tools/batches.py chapters [--synopsis docs/synopsis.md] [--out work/qa/story/chapters]
                                                          one story-pass file per chapter, in story order
    python -X utf8 tools/batches.py fit "text" [--box FORM | --id KEY]   width per line against that window's limit;
                                                          --id: that entry's limit and every check, as check runs them
    python -X utf8 tools/batches.py terms                 names and term families in 2+ batches missing from glossary.md
    python -X utf8 tools/batches.py where KEY ...         script file, row id, windows, JP and English of a key

From the skill's assets/batches.py; tools/tltext.py holds this game's text format (keys, wrapping, stored form).
Batch TSV: key, speaker, form, limit (lines x letters), JP. Lines starting with # name the scene. Output:
work/tl/bNNN.out.tsv, key<TAB>English, every key once, same order.
"""
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

import tltext
from tltext import BR, CODE, SCRIPT, SPOKEN, width_problems

ROOT = Path(__file__).resolve().parents[1]
TL = ROOT / "work/tl"
GLOSSARY = ROOT / "glossary.md"
MAX_ENTRIES = 220
JAPANESE = re.compile(r"[぀-ヿ一-鿿ｦ-ﾟ「」、。]")
WORDS = re.compile(r"[぀-ヺー-ヿ一-鿿ｦ-ﾟＡ-Ｚａ-ｚ０-９々]")
PRINTF = re.compile(r"%(?:2|ll)?[ds]")
HONORIFICS = {"さん": "-san", "様": "-sama", "殿": "-dono", "君": "-kun", "先生": "-sensei"}
PUNCT = {"「": '"', "」": '"', "『": "'", "』": "'", "…": "...", "・・・": "...", "･･･": "...", "！": "!", "？": "?",
         "―": "--", "─": "--", "、": ",", "。": ".", "～": "~", "〜": "~", "\u3000": " ", "“": "'", "”": "'", "っ": ""}


def needs_english(e):
    # A format with a %s argument and no words (%s【%s】) still needs ASCII, or the engine draws it unsqueezed.
    return not e["en"] and (bool(WORDS.search(CODE.sub("", e["jp"])))
                            or "%s" in e["jp"] and not e["jp"].isascii() and tltext.squeezable(e))


def punctuation(jp):
    for a, b in PUNCT.items():
        jp = jp.replace(a, b)
    jp = re.sub(r"-{3,}", "--", re.sub(r"\.{4,}", "...", jp))
    return jp if jp.isascii() and "[" not in CODE.sub("", jp) else None


def limit_label(e):
    px, count, cells = tltext.limits(e)
    return f"{count}x{min(px * 10 // 72, cells or 999)}"


def encodable(char):
    return " " <= char <= "~" or char in tltext.SYMBOLS


def kind(char):
    if "぀" <= char <= "ゟ":
        return "hiragana"
    if "゠" <= char <= "ヿ" and char != "・":
        return "katakana"
    if "一" <= char <= "鿿" or char == "々":
        return "kanji"
    return "other"


def has_term(jp, term):
    """term occurs as a whole kana or kanji run: ミン isn't in タイミング, くも isn't in ぼくも."""
    if term not in jp:  # past 512 terms re's cache overflows and every call compiles: lint took minutes
        return False
    for m in re.finditer(re.escape(term), jp):
        a, b = m.start(), m.end()
        if (a == 0 or kind(jp[a - 1]) != kind(term[0])) and (b == len(jp) or kind(jp[b]) != kind(term[-1])):
            return True
    return False


@lru_cache
def glossary(advisory=False):
    """[(JP forms, EN forms, avoid forms)] from glossary.md's | JP | EN | max | notes | Avoid | tables. Tables under a
    heading with "(advisory)" are ordinary words or many-sensed terms: listed for translators, not enforced."""
    rows, loose = [], False
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            loose = "(advisory)" in line
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 2 and cells[0] not in ("JP", "") and not set(cells[0]) <= set("-: ") \
                and (advisory or not loose):
            avoid = [x.strip() for x in re.split(r"[/,]", cells[4]) if x.strip()] if len(cells) > 4 else []
            rows.append(([x.strip() for x in cells[0].split("/")], [x.strip() for x in cells[1].split("/")], avoid))
    return rows


def problems(e, en, terms):
    """Every rule, on one line of English."""
    jp = e["jp"]
    if not en.strip():
        return ["empty English"] if WORDS.search(CODE.sub("", jp)) else []
    out = []
    plain = CODE.sub("", en).replace(BR, " ")
    if JAPANESE.search(plain):
        out.append("Japanese left in the English")
    if bad := sorted({c for c in plain if not encodable(c) and not JAPANESE.match(c)}):
        out.append(f"unencodable characters {bad}")
    if en != en.strip() or "  " in en.strip():
        out.append("blank at an end or double space (the tool restores the layout's blanks)")
    if "\\" in plain or "\t" in en:
        out.append("backslash or tab in the English")
    # The game shows nothing for a mob's name tag, in Japanese either, so English may leave it out.
    want, have = (Counter(x for x in CODE.findall(t) if x[0] == "[" and "モブ" not in x) for t in (jp, en))
    if want != have:
        out.append(f"control codes differ: JP {dict(want)} EN {dict(have)}")
    if "dialogue" in e["boxes"] and re.search(r"[\[\]]", plain):
        out.append("square bracket: the event engine swallows [..], use ( )")
    if (fmt := PRINTF.findall(jp)) != PRINTF.findall(en):
        out.append(f"printf conversions differ: JP {fmt} EN {PRINTF.findall(en)}")
    if re.search(r"%(?:2|ll)?d(st|nd|rd|th)\b", en):
        out.append('ordinal suffix after a number variable (write "No. %d")')
    if SPOKEN & set(e["boxes"]) and jp.startswith("「") and jp.endswith("」"):
        body = CODE.sub("", en)
        if not (len(body) > 2 and body[0] == body[-1] == '"') or '"' in body[1:-1]:
            out.append('spoken line needs one pair of double quotes around it, single quotes inside')
    jp_plain = CODE.sub("", jp).replace(BR, "")
    en_terms = " ".join(plain.split()).lower()
    for jps, ens, avoid in terms:
        hit = any(has_term(jp_plain, j) for j in jps)
        if hit and not any(" ".join(x.split()).lower() in en_terms for x in ens):
            out.append(f"glossary: {jps[0]} -> {' / '.join(ens)}")
        out += [f"glossary Avoid: {a}" for a in avoid if hit and re.search(rf"\b{re.escape(a)}\b", en)]
    names = [j for jps, _, _ in terms for j in jps]
    for jp_form, en_form in HONORIFICS.items():
        if jp_form in jp_plain and en_form not in en and any(
                has_term(jp_plain, n) and re.search(re.escape(n + jp_form) + "(?![々子的])", jp_plain)
                and n + jp_form not in names for n in names):
            out.append(f"honorific {jp_form} needs {en_form}")
    return out + width_problems(e, en)


@lru_cache
def loaded():
    return tltext.load()


def index():
    return loaded()[0]


def scenes():
    return loaded()[1]


def read_tsv(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


def existing():
    return sorted(p for p in TL.glob("b*.tsv") if re.fullmatch(r"b\d{3}", p.stem))


def chapter_files(synopsis):
    """[(chapter, [script file, ..])]: each `## heading` of the synopsis with a `scripts: GLOB ..` line."""
    out, heading = [], None
    if not synopsis.exists():
        return out
    for line in synopsis.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
        elif heading and line.lower().startswith("scripts:"):
            names = [p.relative_to(SCRIPT).as_posix() for g in line.split(":", 1)[1].split()
                     for p in sorted(SCRIPT.glob(g))]
            out.append((heading, list(dict.fromkeys(names))))
    return out


def split(size, only, form):
    """Numbers on from the last batch and leaves out keys already batched. Story order; scenes stay whole."""
    TL.mkdir(parents=True, exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    taken = {r[0] for p in existing() for r in read_tsv(p)}
    n = max((int(p.stem[1:]) for p in existing()), default=0)
    entries, played = tltext.load()
    ordered = [f for _, fs in chapter_files(ROOT / "docs/synopsis.md") for f in fs if f in played]
    groups = []
    for name in ordered + [f for f in played if f not in set(ordered)]:
        if only and not re.search(only, name):
            continue
        todo = [e for e in played[name] if needs_english(e) and e["id"] not in taken
                and (not form or re.search(form, e["box"]))]
        taken |= {e["id"] for e in todo}
        part, chars = [], 0
        for e in todo:
            if part and (chars + len(e["jp"]) > size or len(part) >= MAX_ENTRIES):
                groups.append((name, part, chars))
                part, chars = [], 0
            part.append(e)
            chars += len(e["jp"])
        if part:
            groups.append((name, part, chars))
    batches, total, count = [], 0, 0
    for group in groups:
        if not batches or total + group[2] > size or count + len(group[1]) > MAX_ENTRIES:
            batches.append([])
            total = count = 0
        batches[-1].append(group)
        total += group[2]
        count += len(group[1])
    first = n + 1
    for batch in batches:
        n += 1
        name = f"b{n:03d}"
        rows = []
        for scene, part, _ in batch:
            rows.append("# " + Path(scene).name.removesuffix(".json").removesuffix(".bin"))
            rows += [f"{e['id']}\t{e['speaker']}\t{e['box']}\t{limit_label(e)}\t{e['jp']}" for e in part]
        (TL / f"{name}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        refresh_terms(name)
    print(f"{len(batches)} new batches b{first:03d}-b{n:03d}, {sum(g[2] for g in groups)} JP characters")


def refresh_terms(name):
    """build/terms_bNNN.txt: the glossary rows a batch uses. Every check rewrites it, so later terms show up."""
    jps = "\n".join(CODE.sub("", "\t".join(r[4:])).replace(BR, "") for r in read_tsv(TL / f"{name}.tsv"))
    used = [f"{j}\t{' / '.join(ens)}{'  (never: ' + ', '.join(av) + ')' if av else ''}\n"
            for jpl, ens, av in glossary(True) for j in jpl if has_term(jps, j)]
    (ROOT / f"build/terms_{name}.txt").write_text("".join(used) or "(no glossary terms in this batch)\n",
                                                  encoding="utf-8", newline="\n")


def read_out(batch):
    path = TL / f"{batch}.out.tsv"
    return [(r[0], "\t".join(r[1:])) for r in read_tsv(path)] if path.exists() else []


def check_batch(batch, entries, terms):
    want = [r[0] for r in read_tsv(TL / f"{batch}.tsv")]
    rows = read_out(batch)
    bad = []
    if [r[0] for r in rows] != want:
        got = [r[0] for r in rows]
        dup = sorted(i for i, c in Counter(got).items() if c > 1)
        bad.append(f"keys differ: missing {sorted(set(want) - set(got))[:8]} extra {sorted(set(got) - set(want))[:8]} "
                   f"duplicate {dup[:8]} (order must match too)")
    for k, en in rows:
        if k in entries:
            bad += [f"{k}: {p}: {en!r}" for p in problems(entries[k], en, terms)]
    return bad, dict(rows)


def merge(new, overwrite):
    """Refuses to replace different English unless told to, before anything is written."""
    entries = index()
    if not overwrite:
        for k, en in new.items():
            old = entries[k]["en"]
            if old and entries[k]["stored"] != {tltext.store(entries[k], en)}:
                sys.exit(f"{k} would lose {old!r}: pass --overwrite if that is meant")
    print(f"merged: {tltext.write(new)} rows changed")


def two_names(entries):
    """One Japanese name, title or label with two English wordings in the same kind of window. The game spells some
    of them with half-width kana or other blanks in one of its tables, so they are separate entries."""
    seen = {}
    for e in entries.values():
        if e["en"] and not SPOKEN & set(e["boxes"]):
            jp = re.sub(r"\s", "", unicodedata.normalize("NFKC", e["jp"]))
            seen.setdefault((e["box"], jp), {}).setdefault(e["en"], e["id"])
    return [f"{' and '.join(ens.values())}: one Japanese, two wordings: {' / '.join(map(repr, ens))}"
            for ens in seen.values() if len(ens) > 1]


def check_all(entries, terms):
    """All English, and JP with none unless script/keep_jp.txt lists it."""
    bad = two_names(entries)
    for k, e in entries.items():
        if len(e["stored"]) > 1:
            bad.append(f"{k}: copies of one line differ: {sorted(e['stored'])[:3]}")
        elif e["en"]:
            bad += [f"{k}: {p}: {e['en']!r}" for p in problems(e, e["en"], terms)]
            bad += [f"{k}: as stored: {p}" for p in tltext.stored_problems(e)]
    path = SCRIPT / "keep_jp.txt"
    rows = [line.split(None, 1) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    keep = {r[0] for r in rows if r and not r[0].startswith("#")}
    bad += [f"keep_jp.txt: {r[0]}: no reason" for r in rows if len(r) == 1 and not r[0].startswith("#")]
    bad += [f"{k}: no English" for k, e in entries.items() if needs_english(e) and k not in keep]
    print(f"{len(entries)} entries, {len(bad)} problems")
    print("\n".join(bad[:200]))
    return 1 if bad else 0


def gate():
    """Phase 6 done-when: lint, every batch reviewed, current story-pass verdicts, every graphics row settled."""
    manifest = "work/qa/story/manifest.tsv"
    steps = [[sys.executable, "-X", "utf8", *step] for step in (
        ["tools/review.py", "gate"], ["tools/gfx.py", "check"],
        ["tools/skill.py", "qa_gate.py", "check", manifest, "work/qa/story/verdicts"])]
    # The steps only read, so they run beside the lint.
    running = [subprocess.Popen(step, cwd=ROOT) for step in steps]
    failed = check_all(index(), glossary())
    for step, process in zip(steps, running):
        code = process.wait()
        print(f"{'PASS' if code == 0 else 'FAIL'} {' '.join(step[3:])}")
        failed |= code != 0
    return int(failed)


def overflow(path, rows, entries):
    """key, limit, problem, JP, English for each line over its box: the fit agent's whole input."""
    out = [f"{i}\t{limit_label(entries[i])}\t{'; '.join(w)}\t{entries[i]['jp']}\t{en}" for i, en in rows
           if i in entries and en and (w := width_problems(entries[i], en))]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(r + "\n" for r in out), encoding="utf-8", newline="\n")
    print(f"{len(out)} lines over their box to {path}")


def digest(en):
    return hashlib.sha1(en.encode("utf-8")).hexdigest()[:10]


def current(entries, batches):
    """The newest English per key: script/ once merged, else the batch output."""
    now = {k: v for b in batches for k, v in read_out(b)}
    now.update((k, e["en"]) for k, e in entries.items() if e["en"])
    return now


def stale(rows, since):
    """Rows whose English changed after the pairs file `since` was written, and the fresh rest."""
    seen = dict(r[:2] for r in read_tsv(ROOT / f"{since}.hashes"))
    now = current(index(), [p.stem for p in existing()])
    old = [r for r in rows if r[0] in seen and now.get(r[0], "") != r[1] and digest(now.get(r[0], "")) != seen[r[0]]]
    return old, [r for r in rows if r not in old]


def reviewed(name):
    """The pairs file a fix file's name points to (fix_b012.tsv -> work/review/b012.txt), or None."""
    stems = [p.name[:-len(".txt.hashes")] for p in (ROOT / "work/review").glob("*.txt.hashes")]
    hits = [s for s in stems if re.search(rf"(?<![A-Za-z0-9]){re.escape(s)}(?![A-Za-z0-9-])", Path(name).stem)]
    return f"work/review/{max(hits, key=len)}.txt" if hits else None


def pairs(names, out):
    """Reviewer pairs file: `>> key | speaker | JP` / EN for each batch entry, neighbours within 2 lines as context."""
    want = {r[0] for b in names for r in read_tsv(TL / f"{b}.tsv")}
    english = current(index(), names)
    text, done = [], set()
    for scene, entries in scenes().items():
        keys = [e["id"] for e in entries]
        mine = {k for k in keys if k in want and k not in done}
        done |= mine
        show = sorted({j for n, k in enumerate(keys) if k in mine for j in range(max(0, n - 2), min(len(keys), n + 3))})
        if show:
            text.append(f"## {Path(scene).name.removesuffix('.json')}")
        for j, n in enumerate(show):
            if j and n != show[j - 1] + 1:
                text.append("   ...")
            e = entries[n]
            label = e["speaker"] if SPOKEN & set(e["boxes"]) else e["box"]
            text.append(f"{'>>' if keys[n] in mine else '  '} {keys[n]} | {label} | {e['jp']}")
            text.append(f"   {english.get(keys[n], '')}")
    text.append(f"## END - {len(want)} entries")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    (out.parent / f"{out.name}.hashes").write_text(
        "".join(f"{k}\t{digest(english.get(k, ''))}\n" for k in sorted(want)), encoding="utf-8", newline="\n")
    print(f"{len(want)} entries to {out}")
    return 0


def chapters(synopsis, out):
    """One file per chapter for the story pass, `>> key | speaker | JP` / EN in story order."""
    out.mkdir(parents=True, exist_ok=True)
    played = scenes()
    notes = {(f"DATA02.DAT/{scene}.bin.json", k): note for scene, k, note in read_tsv(ROOT / "docs/story-notes.tsv")}
    placed, written = Counter(), set()
    for n, (name, files) in enumerate(chapter_files(synopsis), 1):
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "chapter"
        path = out / f"{n:02d}_{slug}.txt"
        text, count = [], 0
        for f in files:
            placed[f] += 1
            spoken = [e for e in played.get(f, []) if SPOKEN & set(e["boxes"])]
            if spoken:
                text.append(f"## {Path(f).name.removesuffix('.bin.json')}\n")
            for e in spoken:
                text.append(f">> {e['id']} | {e['speaker']} | {e['jp']}\n   {e['en']}\n")
                if (f, e["id"]) in notes:
                    text.append(f"   NOTE: {notes[f, e['id']]}\n")
                count += 1
        path.write_text("".join(text) + f"## END - {count} entries\n", encoding="utf-8", newline="\n")
        written.add(path.name)
    lost = [f for f in played if f.startswith("DATA02.DAT/") and f.endswith(".bin.json") and not placed[f]]
    twice = [f for f, c in placed.items() if c > 1]
    stray = sorted(p.name for p in out.glob("*.txt") if p.name not in written)
    print(f"{len(written)} chapters in {out}")
    for label, names in (("old chapter files not written this run", stray), ("scripts in two chapters", twice),
                         ("scripts in no chapter", lost)):
        if names:
            print(f"{len(names)} {label}: {names[:8]}")
    return 1 if lost or twice or not written else 0


def fit(text, box=None, key=None):
    """Dry run for translators: the wrapped lines and their widths against the window's limit."""
    e = index().get(key) if key else next((e for e in index().values() if box and e["box"] == box), None)
    if e is None:
        sys.exit(f"no entry {key or box!r}")
    for line in tltext.lines(e, text):
        print(f"{tltext.pixels(line, not e['literal']):5}  {line}")
    bad = problems(e, text, glossary()) if key else width_problems(e, text)
    px, count, cells = tltext.limits(e)
    print(f"limit {count} lines of {px} px{f', {cells} letters' if cells else ''}: " + ("; ".join(bad) or "OK"))
    return 1 if bad else 0


def terms():
    """Katakana runs and quoted names in 2+ batches that glossary.md lacks."""
    known = {j for jps, _, _ in glossary(True) for j in jps}
    seen = {}
    for p in existing():
        jp = "\n".join(r[-1] for r in read_tsv(p))
        found = {t.strip("・") for t in re.findall(r"[ァ-ヺ][ァ-ヺー・]{2,}", jp)}
        found |= {a or b for a, b in re.findall(r"『([^』\n]{1,12})』|“([^”\n]{1,12})”", jp)}
        for t in found - known:
            seen.setdefault(t, set()).add(p.stem)
    rows = sorted(((len(b), t, sorted(b)) for t, b in seen.items() if len(b) > 1), key=lambda r: (-r[0], r[1]))
    for n, t, b in rows:
        print(f"{t}\t{n} batches\t{' '.join(b[:6])}")
    print(f"{len(rows)} terms in 2+ batches missing from {GLOSSARY.name}")
    return 0


def opt(args, flag, default=None):
    """The value after flag; both leave args."""
    if flag not in args:
        return default
    i = args.index(flag)
    value = args[i + 1]
    del args[i:i + 2]
    return value


def main(argv):
    if not argv or "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0 if argv else 2
    cmd, args = argv[0], list(argv[1:])
    if cmd == "split":
        return split(int(opt(args, "--size", 6000)), opt(args, "--only"), opt(args, "--form"))
    if cmd == "terms":
        return terms()
    if cmd == "fit":
        box, key = opt(args, "--box"), opt(args, "--id")
        return fit(" ".join(args), box, key)
    if cmd == "chapters":
        return chapters(ROOT / opt(args, "--synopsis", "docs/synopsis.md"),
                        ROOT / opt(args, "--out", "work/qa/story/chapters"))
    if cmd == "pairs":
        out = opt(args, "--out")
        return pairs(args, ROOT / out)
    if cmd == "where":
        docs = {}
        for k in args:
            e = index()[k]
            for name, n in e["refs"][:4]:
                rows = docs.setdefault(name, json.loads((SCRIPT / name).read_text(encoding="utf-8"))["strings"])
                print(k, rows[n]["id"], e["box"], len(e["refs"]), "copies")
            print("  ", e["speaker"], "|", e["jp"], "|", e["en"])
        return 0
    if cmd == "auto":
        new = {k: p for k, e in index().items() if not e["en"] and not WORDS.search(CODE.sub("", e["jp"]))
               and (p := punctuation(e["jp"]))}
        bad = [f"{k}: {p}: {en!r}" for k, en in new.items() for p in problems(index()[k], en, [])]
        print("\n".join(bad[:40]))
        if not bad:
            merge(new, False)
        return 1 if bad else 0
    if cmd == "fix":  # a reviewer's corrections across batches: merge takes only whole batches
        dry, since = "--dry" in args, opt(args, "--since")
        entries, good, failed = index(), {}, 0
        for name in [a for a in args if a != "--dry"]:
            rows = [(r[0], "\t".join(r[1:])) for r in read_tsv(ROOT / name)]
            seen = since or reviewed(name)
            if seen and seen != "none":
                old, rows = stale(rows, seen)
                if old:
                    print(f"{len(old)} rows skipped, English changed since {seen} was reviewed (review them again; "
                          "--since none writes them anyway):")
                    print("\n".join(f"  {i}" for i, _ in old))
            bad = [f"{i}: {p}: {en!r}" for i, en in rows
                   for p in (problems(entries[i], en, glossary()) if i in entries else ["unknown key"])]
            print(f"{name}: " + ("OK" if not bad else f"{len(bad)} problems"))
            for line in bad:
                print("  " + line)
            good.update({} if bad else rows)
            failed |= bool(bad)
        if good and not dry:
            merge(good, True)
        return int(failed)
    overwrite = "--overwrite" in args
    over = opt(args, "--overflow-out")
    names = [a for a in args if a != "--overwrite"]
    if over:
        overflow(ROOT / over, [r for b in names for r in read_out(b)] if names else
                 [(i, e["en"]) for i, e in index().items()], index())
    if cmd == "lint":
        return check_all(index(), glossary())
    if cmd == "check" and not names:
        return gate()
    if cmd not in ("check", "merge") or not names:
        sys.exit(__doc__)
    failed, ready = 0, {}
    for batch in names:
        refresh_terms(batch)
        bad, rows = check_batch(batch, index(), glossary())
        failed += bool(bad)
        print(f"{batch}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        ready.update({} if bad else rows)
    if cmd == "merge" and ready:
        merge(ready, overwrite)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
