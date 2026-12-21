#!/usr/bin/env python3
"""AI BRAIN 2.3 - a memory + token-saver for any codebase. Pure Python 3.8+ standard library. Makes no network calls itself (start/brief/handoff run `git fetch origin`).
Never executes your project's source; run / check / do execute only the commands you configure or pass in.

START   brief ["task words"]   the ONE command to begin a session: terse rules + project + status + handoff (+ task context). ~600 tokens.
FIND    ctx "task"             task-aware retrieval: the files, symbols, tests, lessons and router rows for what you are about to do
        find NAME [--all]      where is it defined? (+range, params)  outline FILE [--all]   every symbol of a file with line ranges (--all = nested helpers too)
        show NAME [--lines N]  the body of a symbol (capped)     map [DIR]      STRUCTURE.md for one folder only
        guide [SECTION]        one AI_GUIDE section, or the list of sections with their token cost
IMPACT  impact NAME            who calls / imports it, which tests, blast radius      tests-for FILE|NAME   tests that cover it
RUN     run "cmd" [--max N]    run a command, print only failures + summary (ANSI stripped, repeats folded); full log kept
        diff [--hunks]         compact diff: files + purpose + size                   cost   what reading things would cost in tokens
KEEP    learn "text" [--ref a,b] [--test path]   add a lesson (docs/LESSONS.md)        audit   stale / broken / contradicting lessons, router, guide, plans
        handoff ["note"]       write docs/HANDOFF.md so the next chat resumes exactly here
        secrets [--staged|--all]   find keys/tokens before they are committed
SYSTEM  init [--tool all|claude,cursor,copilot,windsurf,gemini,agents,cline,aider] [--no-hooks]   index   structure [--draft]   inventory
        start   ready (is the brain filled in and fresh? READY / what is missing)   retro (what to learn: mistakes, repeats, misses, token hogs)   recipe / do (named commands)   bench (does ctx find the right file?)   check [--changed]   hooks   selftest   version
Config: brain/brain.json. Languages: Python, JS/TS, Go, Rust, Java/Kotlin/C#, Ruby, PHP, C/C++, Swift, Dart, shell, SQL, HTML ids, CSS classes.
"""
import collections, contextlib, datetime, difflib, fnmatch, hashlib, io, json, math, os, re, shlex, subprocess, sys, time

VERSION = '2.4.0'
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)          # brain/ lives at the project root
CACHE = os.path.join(HERE, '.cache')
CFG_NAME = 'brain.json'
TERSE = ('OUTPUT RULES (terse): no narration ("let me check..."), no recap of what you just did, no asking permission for obvious steps, '
         'code/diff first. Final reply = what changed / what could not be verified / what the owner must decide.')

LIST_KEYS = ('ignore_dirs', 'ignore_globs', 'structure_ignore', 'index_ignore_globs', 'register_calls')
DEFAULT_CFG = {
    "project": "",
    "ignore_dirs": [".git", "node_modules", "dist", "build", "out", "target", "vendor", "__pycache__", ".venv", "venv", ".next", ".nuxt", ".cache",
                    "coverage", ".idea", ".vscode", ".gradle", "Pods", "bin", "obj", ".terraform", ".pytest_cache"],
    "ignore_globs": ["*.pyc", "*.min.js", "*.min.css", "*.map", "*.lock", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "*.png", "*.jpg", "*.jpeg",
                     "*.gif", "*.webp", "*.ico", "*.svg", "*.woff", "*.woff2", "*.ttf", "*.pdf", "*.zip", "*.mp3", "*.mp4", "*.mov", "*.sqlite", "*.db", ".DS_Store"],
    "structure_ignore": ["symbols.idx", "brain/*", ".claude/*", ".githooks/*", ".cursor/*", ".windsurf/*", ".github/copilot-instructions.md", "AI_GUIDE.md",
                         "STRUCTURE.md", "CLAUDE.md", "AGENTS.md", "GEMINI.md", "CONVENTIONS.md", ".cursorrules", ".windsurfrules", ".clinerules",
                         "docs/ALL_FEATURES.md", "docs/LESSONS.md", "docs/HANDOFF.md"],
    "index_ignore_globs": ["brain/*", ".claude/*"],
    "max_index_file_kb": 1500,
    "register_calls": ["registerPanel", "registerLatePanel", "registerTab", "registerRoute"],   # fn('id', ...) calls whose id becomes a `panel` symbol
    "seen_cache": True,                   # show/outline/explain answer "unchanged since shown N min ago" for an identical repeat (--again prints it)
    "seen_ttl_min": 45,                   # ...and forget what was shown after this many minutes (brief/start also reset it)
    "telemetry": True,                    # local usage log (brain/.cache/usage.jsonl, git-ignored, never sent) that feeds `retro`
    "auto_refresh": True,                 # find/ctx/brief rebuild symbols.idx themselves when a source file is newer or a file vanished
    "commands_checked": False,            # set true once build/syntax/tests are filled in (or confirmed to not exist); `ready` asks for it
    "common_name_threshold": 4,           # a function name defined in this many files (html, render, build...) is a shared helper name: hidden unless --all; 0 = off
    "local_min_len": 3,                   # nested helper functions shorter than this are not indexed
    "commands": {"build": "", "syntax": "", "tests": []},
    "test_cmd": "",                       # template with {test}, used by `check --changed`; auto-detected on init
    "plans_glob": "docs/*PLAN*.md",
    "main_branch": "main",
}

# ------------------------------------------------------------------ helpers
def sh(cmd, cwd=None, timeout=900):
    try:
        r = subprocess.run(cmd, shell=True, cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout, errors='replace')
        return r.returncode, (r.stdout or '').strip(), (r.stderr or '').strip()
    except subprocess.TimeoutExpired:
        return 124, '', 'timeout after %ss' % timeout

def cfg():
    p = os.path.join(HERE, CFG_NAME)
    c = json.loads(json.dumps(DEFAULT_CFG))
    if os.path.exists(p):
        try:
            u = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            print('brain.json is not valid JSON:', e); sys.exit(2)
        for k, v in u.items():
            c[k] = sorted(set(c[k]) | set(v)) if k in LIST_KEYS and isinstance(v, list) else v
    return c

def read(rel):
    try:
        return open(os.path.join(ROOT, rel), encoding='utf-8', errors='replace').read()
    except Exception:
        return ''

def write(rel, text):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
    open(p, 'w', encoding='utf-8').write(text)

def est(s):
    """Rough token estimate (chars / 3.8). Good enough to budget; real tokenizers differ by +-15%."""
    return int(math.ceil(len(s) / 3.8))

def is_binary(path):
    try:
        with open(path, 'rb') as f:
            return b'\0' in f.read(2048)
    except Exception:
        return True

def today():
    return datetime.date.today().isoformat()

_FILES = None
def project_files(c=None):
    """Relative paths of every project file: git-tracked + untracked-not-ignored (or a directory walk when there is no git)."""
    global _FILES
    if _FILES is not None:
        return _FILES
    c = c or cfg()
    rc, out, _ = sh('git ls-files -co --exclude-standard')
    files = [f for f in out.split('\n') if f] if rc == 0 and out else []
    if not files:
        for d, ds, fs in os.walk(ROOT):
            ds[:] = [x for x in sorted(ds) if x not in c['ignore_dirs']]
            files += [os.path.relpath(os.path.join(d, f), ROOT) for f in sorted(fs)]
    keep = []
    for f in files:
        f = f.replace('\\', '/')
        parts = f.split('/')
        if any(p in c['ignore_dirs'] for p in parts[:-1]):
            continue
        if any(fnmatch.fnmatch(parts[-1], g) or fnmatch.fnmatch(f, g) for g in c['ignore_globs']):
            continue
        if os.path.isfile(os.path.join(ROOT, f)):
            keep.append(f)
    _FILES = sorted(set(keep))
    return _FILES

def lines_bytes(rel):
    p = os.path.join(ROOT, rel)
    if is_binary(p):
        return 0, os.path.getsize(p)
    b = open(p, 'rb').read()
    return b.count(b'\n') + (1 if b and not b.endswith(b'\n') else 0), len(b)

def kb(b):
    return '%.1f KB' % (b / 1024) if b < 1048576 else '%.2f MB' % (b / 1048576)

def is_test(rel):
    parts = rel.lower().split('/'); b = parts[-1]
    return (any(p in ('test', 'tests', '__tests__', 'spec', 'specs', 'e2e') for p in parts[:-1]) or b.startswith('test_') or
            bool(re.search(r'(_test|\.test|\.spec|_spec|test)\.[a-z]+$', b)))

_TEXT = {}
def text_of(rel):
    if rel not in _TEXT:
        p = os.path.join(ROOT, rel)
        _TEXT[rel] = '' if (is_binary(p) or os.path.getsize(p) > 1500 * 1024) else open(p, encoding='utf-8', errors='replace').read()
    return _TEXT[rel]

# ------------------------------------------------------------------ symbol index
P = re.compile
LANG = {
    'py':   [('class', P(r'^\s{0,8}class\s+([A-Za-z_]\w*)')), ('fn', P(r'^\s{0,8}(?:async\s+)?def\s+([A-Za-z_]\w*)')), ('const', P(r'^([A-Z][A-Z0-9_]{2,})\s*[:=]'))],
    'js':   [('class', P(r'^\s{0,4}(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)')),
             ('fn', P(r'^\s{0,4}(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)')),
             ('fn', P(r'^\s{0,4}(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>')),
             ('fn', P(r'^\s{0,4}(?:window|globalThis|exports|module\.exports)\.([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?function')),
             ('const', P(r'^\s{0,4}(?:export\s+)?(?:const|let|var)\s+([A-Z][A-Z0-9_]{2,})\s*=')),
             ('type', P(r'^\s{0,4}(?:export\s+)?(?:interface|type|enum)\s+([A-Za-z_$][\w$]*)'))],
    'go':   [('fn', P(r'^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)')), ('type', P(r'^type\s+([A-Za-z_]\w*)\s+(?:struct|interface)'))],
    'rs':   [('fn', P(r'^\s{0,8}(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+([A-Za-z_]\w*)')),
             ('type', P(r'^\s{0,4}(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|union)\s+([A-Za-z_]\w*)'))],
    'jvm':  [('class', P(r'^\s{0,4}(?:public\s+|private\s+|protected\s+|internal\s+|abstract\s+|final\s+|open\s+|sealed\s+|data\s+|static\s+)*(?:class|interface|enum|object|record)\s+([A-Za-z_]\w*)')),
             ('fn', P(r'^\s{0,8}(?:public|private|protected|internal)?\s*(?:static\s+)?(?:suspend\s+)?(?:fun|void|[A-Z][\w<>\[\],? ]*)\s+([a-z_]\w*)\s*\([^;]*\)\s*(?:\{|:|=|throws)'))],
    'rb':   [('class', P(r'^\s{0,6}(?:class|module)\s+([A-Z]\w*)')), ('fn', P(r'^\s{0,8}def\s+(?:self\.)?([a-z_]\w*[?!=]?)'))],
    'php':  [('class', P(r'^\s{0,4}(?:abstract\s+|final\s+)?(?:class|interface|trait)\s+([A-Za-z_]\w*)')), ('fn', P(r'^\s{0,8}(?:public\s+|private\s+|protected\s+|static\s+)*function\s+&?([A-Za-z_]\w*)'))],
    'c':    [('type', P(r'^\s{0,2}(?:typedef\s+)?(?:struct|enum|union|class|namespace)\s+([A-Za-z_]\w*)')),
             ('fn', P(r'^[A-Za-z_][\w \t\*&:<>,]*?[ \t\*&]([A-Za-z_]\w*)\s*\([^;{]*\)\s*(?:const\s*)?\{?\s*$')), ('const', P(r'^#define\s+([A-Z][A-Z0-9_]{2,})'))],
    'swift': [('class', P(r'^\s{0,4}(?:public\s+|private\s+|internal\s+|final\s+|open\s+)*(?:class|struct|enum|protocol|extension|actor)\s+([A-Za-z_]\w*)')),
              ('fn', P(r'^\s{0,8}(?:public\s+|private\s+|internal\s+|static\s+|override\s+|@\w+\s+)*func\s+([A-Za-z_]\w*)'))],
    'dart': [('class', P(r'^\s{0,2}(?:abstract\s+)?(?:class|mixin|enum|extension)\s+([A-Za-z_]\w*)')), ('fn', P(r'^\s{0,2}[A-Za-z_<>?,\[\] ]+\s+([a-zA-Z_]\w*)\s*\([^;]*\)\s*(?:async\s*)?\{'))],
    'sh':   [('fn', P(r'^\s{0,2}(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{?'))],
    'sql':  [('fn', P(r'^\s*create\s+(?:or\s+replace\s+)?(?:table|view|function|procedure|index|trigger)\s+(?:if\s+not\s+exists\s+)?([\w."]+)', re.I))],
    'html': [('id', P(r'''\bid=["']([A-Za-z][\w:-]*)["']'''))],
    'css':  [('class', P(r'^\s*\.([A-Za-z_][\w-]*)\s*[{,:\s]'))],
}
EXT = {'.py': 'py', '.js': 'js', '.jsx': 'js', '.mjs': 'js', '.cjs': 'js', '.ts': 'js', '.tsx': 'js', '.vue': 'js', '.svelte': 'js', '.go': 'go', '.rs': 'rs',
       '.java': 'jvm', '.kt': 'jvm', '.kts': 'jvm', '.cs': 'jvm', '.scala': 'jvm', '.rb': 'rb', '.php': 'php', '.c': 'c', '.h': 'c', '.cc': 'c', '.cpp': 'c',
       '.hpp': 'c', '.swift': 'swift', '.dart': 'dart', '.sh': 'sh', '.bash': 'sh', '.sql': 'sql', '.html': 'html', '.htm': 'html', '.css': 'css', '.scss': 'css'}

def lang_of(rel):
    return EXT.get(os.path.splitext(rel)[1].lower())

Sym = collections.namedtuple('Sym', 'name kind rel line end sig')
STR_RX = re.compile(r'''("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)''')
CSS_CLASS = P(r'^\s*\.([A-Za-z_][\w-]*)\s*[{,:\s]')
# a file wrapped in one IIFE: "(function () {" / "(() => {" - its direct children count as top level
JS_WRAP = P(r'^\s*[;!]?\s*\(\s*(?:async\s+)?(?:function\s*\*?\s*\([^)]*\)|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)\s*\{\s*$')
JS_SYMS = [
    ('class', P(r'^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)')),
    ('fn', P(r'^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)')),
    ('fn', P(r'^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>')),
    ('fn', P(r'^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?function\b')),
    ('fn', P(r'^\s*(?:window|globalThis|self)\.([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)')),
    ('global', P(r'^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:window|globalThis|self)\.[A-Za-z_$][\w$]*\s*=(?!=)')),
    ('global', P(r'^\s*(?:window|globalThis|self)\.([A-Za-z_$][\w$]*)\s*=(?!=)')),
    ('obj', P(r'^\s*(?:export\s+)?(?:const|let|var)\s+([A-Z][\w$]+)\s*=\s*(?:\{|\[|Object\.|\(\s*function|\(\s*\(\s*\)\s*=>|new\s)')),
    ('const', P(r'^\s*(?:export\s+)?(?:const|let|var)\s+([A-Z][A-Z0-9_]+)\s*=')),
    ('type', P(r'^\s*(?:export\s+)?(?:interface|type|enum)\s+([A-Za-z_$][\w$]*)')),
]

def _sig(code, end_of_name):
    """Parameter list right after the name: `name(a, b)`, `= (a, b) =>`, `= function (a)`, `= x =>`; never a call inside the body."""
    t = code[end_of_name:]
    m = re.match(r'\s*(?:=\s*(?:async\s*)?)?(?:function\s*\*?\s*[\w$]*\s*)?\(([^()]*)\)', t) or re.match(r'\s*:?=\s*(?:async\s+)?([A-Za-z_$][\w$]*)\s*=>', t)
    return '(' + re.sub(r'\s+', ' ', m.group(1)).strip()[:60] + ')' if m else ''

def generic_name(name, maxlen=7):
    """html, text, build, toast, btn: short single lowercase words are shared helper names. camelCase / long / snake_case names are distinctive."""
    return len(name) <= maxlen and re.fullmatch(r'[A-Za-z][a-z0-9]*', name) is not None

def index_js(rel, c):
    """JS/TS: brace-depth aware. Top level (or direct children of a whole-file IIFE) = real symbols; deeper helpers = kind 'local'
    (stored, hidden by default). Adds window.X / namespace objects, registerXxx('id') panels, end line and parameter list."""
    lines = text_of(rel).split('\n')
    regs = c.get('register_calls') or []
    reg_rx = P(r'''\b(?:%s)\s*\(\s*['"]([\w:./-]+)['"]''' % '|'.join(re.escape(x) for x in regs)) if regs else None
    minlen = int(c.get('local_min_len', 3))
    base = 1 if any(JS_WRAP.match(l) for l in lines[:40] if not l.lstrip().startswith(('//', '/*', '*'))) else 0
    out, seen, seen_loc, stack = [], set(), set(), []
    depth = 0; in_blk = in_tpl = False
    if lines and sum(len(l) for l in lines) / len(lines) > 400:
        return []                              # minified / bundled: not a source file
    for i, raw in enumerate(lines, 1):
        if len(raw) > 20000:
            continue
        code = STR_RX.sub('""', raw)
        if in_blk:
            k = code.find('*/')
            if k < 0:
                continue
            code = code[k + 2:]; in_blk = False
        code = re.sub(r'/\*.*?\*/', '', code)
        if '/*' in code:
            code = code[:code.index('/*')]; in_blk = True
        if in_tpl:
            if code.count('`') % 2 == 1:
                in_tpl = False
            continue
        if '`' in code:
            code = code[:code.index('`')]; in_tpl = True
        code = re.sub(r'//.*$', '', code)
        d0 = depth
        if base == 0 and d0 > 0 and raw[:1] not in (' ', '\t', '') and re.match(r'(?:export\s+)?(?:async\s+)?(?:function|class)\b', raw):
            for it in stack:                       # depth drifted (regex literal etc.): resync at a column-0 declaration
                out[it[0]][4] = i - 1
            stack = []; depth = d0 = 0
        o, cl = code.count('{'), code.count('}')
        depth = max(0, d0 + o - cl)
        for it in stack[:]:
            if depth > it[1]:
                it[2] = True
            if it[2] and depth <= it[1]:
                out[it[0]][4] = i; stack.remove(it)
            elif not it[2] and i - out[it[0]][3] >= 3:
                stack.remove(it)
        hit = None
        for kind, rx in JS_SYMS:
            m = rx.match(code)
            if m:
                hit = (kind, m.group(1), m); break
        if hit:
            kind, name, m = hit; orig = kind; ok = True
            if d0 > base:
                if kind in ('fn', 'class') and len(name) >= minlen and generic_name(name):
                    if name in seen_loc:
                        ok = False
                    else:
                        seen_loc.add(name); kind = 'local'
                elif kind in ('fn', 'class') and len(name) >= minlen and (name, kind) not in seen:
                    seen.add((name, kind))             # distinctive nested name (buildFullReportText): keep visible
                else:
                    ok = False
            elif kind in ('fn', 'class') and len(name) < 2:
                ok = False
            elif kind in ('fn', 'class') and (name, kind) in seen:
                ok = False
            else:
                seen.add((name, kind))
            if ok:
                out.append([name, kind, rel, i, i, _sig(code, m.end(1)) if orig == 'fn' else ''])
                r = len(out) - 1
                if o > 0 and depth > d0:
                    stack.append([r, d0, True])
                elif o == 0 and not code.rstrip().endswith((';', ',')):
                    stack.append([r, d0, False])
        if len(code) > 120:                         # dense style: several `function x(){...}` on one line
            first = hit[2].start(1) if hit else -1
            for xm in re.finditer(r'(?<![\w$.])(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(', code):
                if xm.start(1) == first:
                    continue
                dp = d0 + code[:xm.start()].count('{') - code[:xm.start()].count('}')
                nm = xm.group(1)
                if dp > base and generic_name(nm):
                    if len(nm) < minlen or nm in seen_loc:
                        continue
                    seen_loc.add(nm); k2 = 'local'
                elif dp > base:
                    if len(nm) < minlen or (nm, 'fn') in seen:
                        continue
                    seen.add((nm, 'fn')); k2 = 'fn'
                elif len(nm) < 2 or (nm, 'fn') in seen:
                    continue
                else:
                    seen.add((nm, 'fn')); k2 = 'fn'
                out.append([nm, k2, rel, i, i, _sig(code, xm.end(1))])
        if reg_rx and not raw.lstrip().startswith(('//', '*', '/*')):
            for rm in reg_rx.finditer(raw):
                if ('panel', rm.group(1)) not in seen:
                    seen.add(('panel', rm.group(1))); out.append([rm.group(1), 'panel', rel, i, i, ''])
    return [Sym(*r) for r in out]

def index_css(rel, c):
    """CSS/SCSS: class selectors + custom properties (--token). Usage counts are added by cmd_index."""
    out, seen = [], set()
    for i, line in enumerate(text_of(rel).split('\n'), 1):
        if len(line) > 400:
            continue
        for t in re.findall(r'(?<![\w-])(--[A-Za-z][\w-]*)\s*:', line):
            if ('token', t) not in seen:
                seen.add(('token', t)); out.append(Sym(t, 'token', rel, i, i, ''))
        m = CSS_CLASS.search(line)
        if m and ('class', m.group(1)) not in seen:
            seen.add(('class', m.group(1))); out.append(Sym(m.group(1), 'class', rel, i, i, ''))
    return out

def index_generic(rel, c, lang):
    lines = text_of(rel).split('\n'); out, seen = [], set()
    for i, line in enumerate(lines, 1):
        if len(line) > 400:
            continue
        for kind, rx in LANG[lang]:
            m = rx.search(line)
            if not m:
                continue
            name = m.group(1)
            if (name, kind) in seen and kind in ('class', 'fn'):
                break
            seen.add((name, kind)); end, sig = i, ''
            if kind in ('fn', 'class', 'type') and lang not in ('html', 'css', 'sql') and len(lines) <= 4000:
                try:
                    end = max(i, body_range(lines, i - 1, lang, 400)[1] + 1)
                except Exception:
                    end = i
                if kind == 'fn':
                    sig = _sig(line, m.end(1))
            out.append(Sym(name, kind, rel, i, end, sig)); break
    return out

def index_file(rel, c):
    lang = lang_of(rel)
    if not lang:
        return []
    p = os.path.join(ROOT, rel)
    if os.path.getsize(p) > c['max_index_file_kb'] * 1024 or is_binary(p):
        return []
    if lang == 'js':
        return index_js(rel, c)
    if lang == 'css':
        return index_css(rel, c)
    return index_generic(rel, c, lang)

def prefix_groups(rows, d=None):
    """CSS class / token families (panel-*, --accent-*): the vocabulary a UI overhaul needs."""
    g = {}
    for r in rows:
        if r.kind not in ('class', 'token') or lang_of(r.rel) != 'css' or (d and not r.rel.startswith(d)):
            continue
        n = r.name.lstrip('-')
        if '-' in n:
            k = ('.' if r.kind == 'class' else '--') + n.split('-')[0] + '-*'
            g[k] = g.get(k, 0) + 1
    return sorted(((k, v) for k, v in g.items() if v >= 3), key=lambda kv: -kv[1])[:12]

def area_of(rel):
    parts = rel.split('/')
    if len(parts) == 1:
        return '(root)'
    if parts[0] in ('apps', 'packages', 'services', 'modules', 'libs', 'src') and len(parts) > 2:
        return '/'.join(parts[:2])
    return parts[0]

_IDX = None
def idx_stale(p):
    """True when a source file is newer than symbols.idx or an indexed file no longer exists (so the map would mislead)."""
    c = cfg()
    if not c.get('auto_refresh', True):
        return False
    try:
        t = os.path.getmtime(p)
        files = project_files(c); fs = set(files)
        for f in files:
            if lang_of(f) and not any(fnmatch.fnmatch(f, g) for g in c['index_ignore_globs']) and os.path.getmtime(os.path.join(ROOT, f)) > t:
                return True
        for ln in open(p, encoding='utf-8'):
            a = ln.split('\t')
            if not ln.startswith('#') and len(a) >= 3 and a[2].rpartition(':')[0] not in fs:
                return True
    except OSError:
        return True
    return False

def load_idx(build_if_missing=True):
    """[Sym(name, kind, rel, line, end, sig)] from symbols.idx (rebuilt when absent). Reads v1 (file:line) and v2 (file:start-end<TAB>sig)."""
    global _IDX
    if _IDX is not None:
        return _IDX
    p = os.path.join(ROOT, 'symbols.idx')
    if build_if_missing and (not os.path.exists(p) or idx_stale(p)):
        cmd_index(quiet=True)
    rows = []
    if os.path.exists(p):
        for ln in open(p, encoding='utf-8'):
            if ln.startswith('#') or '\t' not in ln:
                continue
            a = ln.rstrip('\n').split('\t')
            if len(a) >= 3 and ':' in a[2]:
                rel, _, num = a[2].rpartition(':')
                s0, _, e0 = num.partition('-')
                line = int(s0) if s0.isdigit() else 0
                sig = a[3] if len(a) > 3 and (a[3].startswith(('(', 'used x')) or a[3] == 'unused') else ''
                rows.append(Sym(a[0], a[1], rel, line, int(e0) if e0.isdigit() else line, sig))
    _IDX = rows
    return rows

def cmd_index(c=None, quiet=False):
    global _IDX
    c = c or cfg()
    files = project_files(c)
    rows, by_area = [], {}
    for rel in files:
        n, b = lines_bytes(rel)
        a = by_area.setdefault(area_of(rel), [0, 0, 0]); a[0] += 1; a[1] += n; a[2] += b
        if any(fnmatch.fnmatch(rel, g) for g in c['index_ignore_globs']):
            continue
        rows += index_file(rel, c)
    use = {}
    for f in files:
        if lang_of(f) in ('css', 'html', 'js'):
            for m in re.finditer(r'var\(\s*(--[\w-]+)', text_of(f)):
                use[m.group(1)] = use.get(m.group(1), 0) + 1
    th = int(c.get('common_name_threshold', 4)); where = {}
    for r in rows:
        if r.kind == 'fn':
            where.setdefault(r.name, set()).add(r.rel)
    if th > 0:
        rows = [r._replace(kind='local') if r.kind == 'fn' and len(where[r.name]) >= th else r for r in rows]
    rows = [r._replace(sig=('used x%d' % use[r.name]) if use.get(r.name) else 'unused') if r.kind == 'token' else r for r in rows]
    lines = ['# AUTO-GENERATED by brain/brain.py - do not edit. Format v2: name<TAB>kind<TAB>file:start-end<TAB>(params | used xN)',
             '# kinds: fn class const type id global obj panel token local(nested helper: hidden unless --all). Use: python3 brain/brain.py find NAME   (never read this file whole)']
    lines += [('%s\t%s\t%s:%s\t%s' % (r.name, r.kind, r.rel, ('%d-%d' % (r.line, r.end)) if r.end > r.line else str(r.line), r.sig)).rstrip('\t')
              for r in sorted(rows, key=lambda r: (r.name.lower(), r.rel, r.line))]
    write('symbols.idx', '\n'.join(lines) + '\n')
    _IDX = None
    top = sorted(by_area.items(), key=lambda kv: -kv[1][1])[:14]
    auto = ['<!-- AUTO:START (rewritten by `python3 brain/brain.py index`; keep this block small) -->',
            '_%d files, %s lines, %d symbols. Biggest areas:_' % (len(files), format(sum(v[1] for v in by_area.values()), ','), len(rows)), '',
            '| Area | Files | Lines |', '|---|---:|---:|'] + ['| `%s` | %d | %s |' % (a, v[0], format(v[1], ',')) for a, v in top]
    auto.append('<!-- AUTO:END -->')
    block = '\n'.join(auto)
    g = read('AI_GUIDE.md') or '# AI_GUIDE.md\n\n## 8. Auto-generated map (do not edit)\n<!-- AUTO:START -->\n<!-- AUTO:END -->\n'
    if 'AUTO:START' in g:
        g = re.sub(r'<!-- AUTO:START.*?<!-- AUTO:END -->', lambda m: block, g, flags=re.S)
    else:
        g = g.rstrip('\n') + '\n\n## 8. Auto-generated map (do not edit)\n' + block + '\n'
    write('AI_GUIDE.md', g)
    if not quiet:
        print('index: %d files, %d symbols (%d local helpers, hidden unless --all) -> symbols.idx (+ small stats block in AI_GUIDE.md)' % (len(files), len(rows), sum(1 for r in rows if r.kind == 'local')))

# ------------------------------------------------------------------ find / outline / show
RANK = {'global': 0, 'obj': 0, 'class': 1, 'fn': 1, 'panel': 1, 'type': 2, 'const': 2, 'token': 3, 'id': 3, 'local': 5}

def fmt_loc(r):
    return '%s:%d' % (r.rel, r.line) + ('-%d' % r.end if r.end > r.line else '')

def cmd_find(args):
    show_all = '--all' in args
    args = [a for a in args if a != '--all']
    if not args:
        print('usage: find NAME [--all]'); return 2
    q = args[0].lower(); allrows = load_idx()
    rows = [r for r in allrows if show_all or r.kind != 'local']
    key = lambda r: (RANK.get(r.kind, 4) + (2 if r.kind == 'class' and lang_of(r.rel) == 'css' else 0), r.rel, r.line)
    ex = sorted([r for r in rows if r.name.lower() == q], key=key)
    pre = sorted([r for r in rows if r.name.lower().startswith(q) and r not in ex], key=key)
    sub = sorted([r for r in rows if len(q) > 3 and q in r.name.lower() and r not in ex and r not in pre], key=key)
    hits = (ex + pre + sub)[:30]
    for r in hits:
        print('%s\t%s\t%s' % (r.name, r.kind, fmt_loc(r)) + ('\t' + r.sig if r.sig else ''))
    hidden = [r for r in allrows if r.kind == 'local' and r.name.lower() == q] if not show_all else []
    if not hits:
        _EXTRA['miss'] = args[0]
        print('no symbol like "%s". Try: ctx "words about it"  (finds by meaning), or grep inside one folder.' % args[0])
    elif len(ex + pre + sub) > 30:
        print('... more; use a longer name')
    if hidden:
        print('(+%d local helper(s) named "%s" hidden; add --all to list them)' % (len(hidden), args[0]))
    return 0

def cmd_outline(args):
    if not args:
        print('usage: outline FILE [--all]'); return 2
    show_all = '--all' in args
    args = [a for a in args if a != '--all']
    rel = args[0]
    cands = [f for f in project_files() if f == rel or f.endswith('/' + rel)]
    if not cands:
        print('no such file in the project: %s' % rel); return 1
    rel = cands[0]
    n, b = lines_bytes(rel)
    purpose = parse_structure().get(rel, '')
    print('%s  (%d lines, ~%d tokens)%s' % (rel, n, est(text_of(rel)), ('  - ' + purpose) if purpose else ''))
    allsyms = sorted([r for r in load_idx() if r.rel == rel], key=lambda r: r.line)
    syms = [r for r in allsyms if show_all or r.kind != 'local']
    for r in syms[:200]:
        print('%5d-%-5d %-6s %s%s' % (r.line, r.end, r.kind, r.name, r.sig))
    if len(allsyms) > len(syms):
        print('(+%d local helpers hidden; outline FILE --all)' % (len(allsyms) - len(syms)))
    if not syms:
        print('(no indexed symbols; use: show/Read with offset)')
    return 0

def body_range(lines, i0, lang, maxn):
    n = len(lines)
    start = i0
    while start > 0 and lines[start - 1].lstrip().startswith(('@', '#[')) and i0 - start < 4:
        start -= 1
    first = lines[i0]
    if lang in ('py',) or (lang == 'rb' and not first.rstrip().endswith('end')):
        ind = len(first) - len(first.lstrip())
        if lang == 'rb':
            j = i0 + 1
            while j < n and not (lines[j].strip() == 'end' and len(lines[j]) - len(lines[j].lstrip()) == ind) and j - i0 < 400:
                j += 1
            return start, min(j, n - 1)
        j = i0 + 1; last = i0
        while j < n and j - i0 < 400:
            if lines[j].strip():
                if len(lines[j]) - len(lines[j].lstrip()) <= ind and not lines[j].lstrip().startswith((')', ']', '}')):
                    break
                last = j
            j += 1
        return start, last
    depth, seen = 0, False
    for j in range(i0, min(n, i0 + 500)):
        s = re.sub(r'''("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)''', '', lines[j])
        s = re.sub(r'//.*$', '', s) if lang != 'sh' else re.sub(r'\s#.*$', '', s)
        depth += s.count('{') - s.count('}')
        if '{' in s:
            seen = True
        if seen and depth <= 0:
            return start, j
        if not seen and j - i0 <= 3 and s.rstrip().endswith(';'):
            return start, j
        if not seen and j - i0 >= 3 and not s.strip():
            return start, j - 1
    return start, min(n - 1, i0 + maxn)

def cmd_show(args):
    if not args:
        print('usage: show NAME [--lines N] [--file PATH] [--since]'); return 2
    since = '--since' in args
    args = [a for a in args if a != '--since']
    maxn = 80
    if '--lines' in args:
        maxn = int(args[args.index('--lines') + 1]);
    want_file = args[args.index('--file') + 1] if '--file' in args else None
    name = args[0]
    rows = [r for r in load_idx() if r.name == name and (not want_file or r.rel.endswith(want_file))] or \
           [r for r in load_idx() if r.name.lower() == name.lower() and (not want_file or r.rel.endswith(want_file))]
    rows.sort(key=lambda r: (RANK.get(r.kind, 4), r.rel, r.line))
    if not rows:
        print('no symbol "%s"; try: find %s' % (name, name[:6])); return 1
    if len(rows) > 1:
        print('%d definitions; showing the first. Others: %s' % (len(rows), ', '.join(fmt_loc(r) for r in rows[1:6])))
    _, kind, rel, ln, end, _sg = rows[0]
    lines = text_of(rel).split('\n')
    if end > ln:
        a, b = ln - 1, end - 1            # exact range stored by the index
    else:
        a, b = body_range(lines, ln - 1, lang_of(rel) or '', maxn)
    seg = lines[a:b + 1]
    shown = seg[:maxn]
    cur = '\n'.join(seg)
    if since:
        rc = show_since(rel, name, a + 1, b + 1, cur); remember_body(rel, name, cur); return rc
    remember_body(rel, name, cur)
    print('%s:%d-%d (%d lines)' % (rel, a + 1, b + 1, len(seg)))
    print('\n'.join(shown))
    if len(seg) > maxn:
        print('... +%d more lines (show %s --lines %d)' % (len(seg) - maxn, name, len(seg)))
    return 0

# ------------------------------------------------------------------ STRUCTURE / map / guide
LISTED = re.compile(r'^- `([^`]+)` — (.*)$', re.M)

def parse_structure():
    return {m.group(1): m.group(2) for m in LISTED.finditer(read('STRUCTURE.md'))}

def first_comment(rel):
    p = os.path.join(ROOT, rel)
    if is_binary(p) or os.path.getsize(p) > 2_000_000:
        return ''
    txt = open(p, encoding='utf-8', errors='replace').read(3000)
    pats = [r'^\s*(?:"""|\'\'\')\s*(.+?)\s*(?:"""|\'\'\'|$)', r'^\s*/\*+\s*[=*-]*\s*\n?\s*\*?\s*(.+?)\s*(?:\*/|$)', r'^\s*(?://|#|--)\s*(?!!)(.{12,})$',
            r'^\s*<!--\s*(.+?)\s*(?:-->|$)', r'^#\s+(.+)$']
    for line in txt.split('\n')[:25]:
        s = line.strip()
        if not s or s.startswith(('#!', '<?', '<!doctype', '<!DOCTYPE', 'import ', 'from ', 'use ', 'package ', '"use strict', "'use strict")):
            continue
        for rx in pats:
            m = re.match(rx, line)
            if m and len(m.group(1).strip(' =*-/#')) >= 8:
                return m.group(1).strip(' =*-/#"\'')[:160]
    m = re.search(r'<title>\s*(.+?)\s*</title>', txt, re.I | re.S)
    return m.group(1).strip()[:160] if m else ''

def guess_purpose(rel):
    d = first_comment(rel)
    if d:
        return d
    base = re.sub(r'^\d+[-_.]', '', os.path.splitext(os.path.basename(rel))[0]).replace('-', ' ').replace('_', ' ')
    return ('%s (describe me)' % base).strip()

def cmd_structure(args):
    c = cfg()
    actual = [f for f in project_files(c) if not any(fnmatch.fnmatch(f, g) for g in c['structure_ignore'])]
    listed = parse_structure()
    missing = [f for f in actual if f not in listed]
    ghost = [p for p in listed if not os.path.exists(os.path.join(ROOT, p)) and not p.endswith('/')]
    if '--draft' in args and missing:
        txt = read('STRUCTURE.md') or '# STRUCTURE.md - every file and what it does\n\n'
        add = ['', '### Added %s (replace every "describe me")' % today()] + ['- `%s` — %s' % (f, guess_purpose(f)) for f in missing]
        write('STRUCTURE.md', txt.rstrip('\n') + '\n' + '\n'.join(add) + '\n')
        print('structure: added %d files to STRUCTURE.md (edit the "describe me" lines)' % len(missing))
        missing = []; listed = parse_structure()
    for f in missing[:40]:
        print('NOT IN STRUCTURE.md:', f)
    if len(missing) > 40:
        print('... and %d more' % (len(missing) - 40))
    for g in ghost[:40]:
        print('IN STRUCTURE.md BUT MISSING ON DISK:', g)
    if missing or ghost:
        print('-> `python3 brain/brain.py structure --draft` adds missing files; delete lines for removed files.')
        return 1
    print('structure: OK (%d files)' % len(listed))
    return 0

def cmd_map(args):
    st = parse_structure()
    if not st and not args:
        print('STRUCTURE.md has no entries yet: run `structure --draft`'); return 1
    if not st:
        print('(STRUCTURE.md has no entries yet: run `structure --draft` for file purposes)')
    if not args:
        cnt = {}
        for p in st:
            k = p.split('/')[0] if '/' in p else '(root)'
            cnt[k] = cnt.get(k, 0) + 1
        print('folders (use: map DIR):')
        for k, v in sorted(cnt.items(), key=lambda kv: -kv[1]):
            print('  %-28s %d files' % (k, v))
        return 0
    d = args[0].strip('/')
    hits = [(p, s) for p, s in st.items() if p.startswith(d + '/') or p == d or d in p.split('/')[-1]]
    for p, s in hits[:150]:
        print('%s - %s' % (p, s[:140]))
    if len(hits) > 150:
        print('... %d more; use a deeper folder' % (len(hits) - 150))
    if not hits:
        print('nothing under "%s"' % d)
    pg = prefix_groups(load_idx(), d)
    if pg:
        print('css families: ' + ', '.join('%s (%d)' % kv for kv in pg))
    return 0

def guide_sections():
    g = read('AI_GUIDE.md')
    parts = re.split(r'^(?=## )', g, flags=re.M)
    return [(p.split('\n', 1)[0].lstrip('# ').strip(), p) for p in parts if p.startswith('## ')]

def cmd_guide(args):
    secs = guide_sections()
    if not secs:
        print('AI_GUIDE.md missing or has no "## " sections'); return 1
    if not args:
        for t, body in secs:
            print('%-70s ~%d tokens' % (t[:70], est(body)))
        print('read one: guide <number or word>   (e.g. guide 0a, guide router)')
        return 0
    q = args[0].lower()
    for t, body in secs:
        if t.lower().startswith(q) or q in t.lower():
            print(body.rstrip()); return 0
    print('no section matching "%s"' % args[0]); return 1

# ------------------------------------------------------------------ retrieval (ctx)
STOP = set('a an the of to in on for and or with is are be do does how what when where why which that this it its at by from as into can should would '
           'i me my we our you your add make fix change update create use using get set new old all any need want please code file files function'.split())

def stem(w):
    for suf in ('ing', 'ed', 'es', 's', 'ly'):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)]
    return w

def toks(s, keep_stop=False):
    out = []
    for m in re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', s.replace('_', ' ').replace('-', ' ')):
        w = m.lower()
        if len(w) < 2 or (w in STOP and not keep_stop):
            continue
        out.append(stem(w))
    return out

def parse_lessons():
    out = []
    for i, ln in enumerate(read('docs/LESSONS.md').split('\n'), 1):
        m = re.match(r'^- \[(\d{4}-\d{2}-\d{2})\]\s*(.*?)(?:\s+—\s+refs:\s*(.*))?$', ln)
        if m:
            txt = m.group(2).strip(); tm = re.search(r'\s+—\s+test:\s*(\S+)', txt)
            out.append({'line': i, 'date': m.group(1), 'text': re.sub(r'\s+—\s+test:\s*\S+', '', txt), 'test': tm.group(1) if tm else '', 'refs': [r.strip() for r in (m.group(3) or '').split(',') if r.strip()]})
    return out

def router_rows():
    rows = []
    for t, body in guide_sections():
        if 'router' in t.lower():
            for ln in body.split('\n'):
                if ln.startswith('|') and not ln.startswith('|---') and 'example:' not in ln.lower():
                    cells = [x.strip() for x in ln.strip('|').split('|')]
                    if len(cells) >= 2 and cells[0].lower() not in ('the request is about', 'user talks about'):
                        rows.append(ln)
    return rows

def tests_for_file(rel):
    stem_ = os.path.splitext(os.path.basename(rel))[0]
    stem_ = re.sub(r'^\d+[-_.]', '', stem_)
    bare = re.sub(r'[-_]', '', stem_).lower()
    syms = [r[0] for r in load_idx() if r[2] == rel and len(r[0]) > 5 and r[1] in ('fn', 'class')][:12]
    out = []
    for f in project_files():
        if not is_test(f) or f == rel:
            continue
        bf = re.sub(r'[-_.]', '', os.path.basename(f).lower())
        score = 0
        if bare and bare in bf:
            score += 3
        t = text_of(f)
        if stem_ and re.search(r'(?<![\w])%s(?![\w])' % re.escape(stem_), t):
            score += 2
        score += sum(1 for s in syms if s in t)
        if score >= 2:
            out.append((score, f))
    return [f for _, f in sorted(out, key=lambda x: (-x[0], x[1]))][:6]

def build_docs():
    st = parse_structure(); idx = load_idx(); docs = {}
    by_file = {}
    for r in idx:
        if r.kind != 'local':
            by_file.setdefault(r.rel, []).append((r.name, r.line))
    for rel in project_files():
        if rel in ('symbols.idx',) or rel.startswith(('brain/', '.claude/')):
            continue
        w = {}
        def add(ts, wt):
            for t in ts:
                w[t] = w.get(t, 0) + wt
        parts = rel.split('/')
        add(toks('/'.join(parts[:-1])), 1.0); add(toks(parts[-1]), 3.0)
        add(toks(st.get(rel, '')), 2.0)
        for n, ln in by_file.get(rel, [])[:300]:
            add(toks(n), 1.5)
        docs[rel] = w
    for row in router_rows():
        rt = toks(row)
        for m in re.findall(r'`([^`]+)`', row):
            for rel in docs:
                if m.endswith(rel.split('/')[-1]) or rel.endswith(m.strip('/')):
                    for t in rt:
                        docs[rel][t] = docs[rel].get(t, 0) + 2.0
    return docs, by_file

def cmd_ctx(args):
    mx = 1500
    if '--max' in args:
        i = args.index('--max'); mx = int(args[i + 1]); args = args[:i] + args[i + 2:]
    task = ' '.join(args).strip()
    if not task:
        print('usage: ctx "what you are about to do"  [--max TOKENS]'); return 2
    q = list(dict.fromkeys(toks(task)))
    if not q:
        print('no usable words in the task'); return 2
    docs, by_file = build_docs()
    N = max(1, len(docs)); df = {}
    for w in docs.values():
        for t in w:
            df[t] = df.get(t, 0) + 1
    st = parse_structure()
    scored = []
    for rel, w in docs.items():
        s, hit = 0.0, 0
        for t in q:
            tf = w.get(t, 0)
            if tf:
                hit += 1
                s += math.log(1 + N / (1 + df.get(t, 0))) * (tf / (tf + 1.5))
        if hit:
            s *= 0.55 + 0.45 * hit / len(q)
            if is_test(rel):
                s *= 0.8
            if re.search(r'(?i)\bgenerated\b|do not (hand-)?edit|never hand-edit', st.get(rel, '')[:200]) or rel.endswith(('.bundle.html', '.min.js')):
                s *= 0.1
            scored.append((s, rel))
    if not scored:      # nothing matched: retry with the little words too (add, make, get...)
        q = list(dict.fromkeys(toks(task, keep_stop=True)))
        for rel, w in docs.items():
            hit = [t for t in q if w.get(t)]
            if hit:
                scored.append((sum(math.log(1 + N / (1 + df.get(t, 0))) for t in hit) / len(q), rel))
    scored.sort(key=lambda x: (-x[0], x[1]))
    global _LAST_RANK
    _LAST_RANK = [r for _, r in scored]
    top = [r for _, r in scored[:8]]
    st = parse_structure()
    out = ['ctx: "%s"   words: %s' % (task[:80], ' '.join(q[:10]))]
    if not top:
        out.append('nothing matched. Try other words, `map` (folders), or `find NAME`.')
    if top:
        out.append('FILES (best first)')
    for i, rel in enumerate(top, 1):
        syms = [(n, ln) for n, ln in by_file.get(rel, []) if set(toks(n)) & set(q)][:4]
        line = '%d. %s' % (i, rel)
        if st.get(rel):
            line += ' - ' + st[rel][:100]
        out.append(line)
        if syms:
            out.append('   symbols: ' + ', '.join('%s:%d' % s for s in syms))
    tests = []
    for rel in top[:4]:
        if not is_test(rel):
            tests += [t for t in tests_for_file(rel) if t not in tests and t not in top]
    if tests:
        out.append('TESTS likely relevant: ' + ', '.join(tests[:5]))
    ls = []
    for ls_ in parse_lessons():
        sc = len(set(toks(ls_['text'])) & set(q)) + sum(2 for r in ls_['refs'] if any(r == t or r.endswith(t) for t in top))
        if sc >= 2:
            ls.append((sc, ls_))
    if ls:
        out.append('LESSONS')
        for _, l in sorted(ls, key=lambda x: -x[0])[:4]:
            out.append('- %s' % l['text'][:200])
    rr = [(len(set(toks(r)) & set(q)), r) for r in router_rows()]
    rr = [r for r in sorted(rr, key=lambda x: -x[0]) if r[0] >= 2][:2]
    if rr:
        out.append('ROUTER')
        out += [r[1][:240] for r in rr]
    out.append('NEXT: outline FILE | show SYMBOL | impact SYMBOL | tests-for FILE')
    text, total = [], 0
    for ln in out:
        t = est(ln) + 1
        if total + t > mx:
            text.append('... (trimmed to ~%d tokens; --max for more)' % mx); break
        text.append(ln); total += t
    print('\n'.join(text))
    return 0

# ------------------------------------------------------------------ impact / tests-for
IMPORT_RX = re.compile(r'^\s*(?:import\b|from\b.+\bimport\b|(?:const|let|var)\s+.*=\s*require\(|#include\b|use\s|using\s|require(?:_relative)?\b|@import)')

def impact_scan(name):
    defs = [r for r in load_idx() if r[0] == name]
    stem_hit = [f for f in project_files() if os.path.splitext(os.path.basename(f))[0] == name]
    rx = re.compile(r'(?<![\w$])%s(?![\w$])' % re.escape(name))
    defset = {(r[2], r[3]) for r in defs}
    per = {}
    for f in project_files():
        if lang_of(f) is None:
            continue
        if f.startswith(('brain/', '.claude/')) or f == 'symbols.idx':
            continue
        for i, ln in enumerate(text_of(f).split('\n'), 1):
            if len(ln) > 600 or not rx.search(ln):
                continue
            if (f, i) in defset:
                continue
            kind = 'import' if IMPORT_RX.match(ln) else ('call' if re.search(r'(?<![\w$])%s\s*\(' % re.escape(name), ln) else 'ref')
            per.setdefault(f, []).append((i, kind))
    return defs, stem_hit, per

def cmd_impact(args):
    if not args:
        print('usage: impact NAME'); return 2
    name = args[0]
    defs, stem_hit, per = impact_scan(name)
    files = sorted(per)
    tests = [f for f in files if is_test(f)]
    srcs = [f for f in files if not is_test(f)]
    calls = sum(1 for f in srcs for _, k in per[f] if k == 'call')
    imps = sorted({f for f in srcs for _, k in per[f] if k == 'import'})
    radius = 'HIGH' if len(srcs) > 12 else ('MEDIUM' if len(srcs) > 3 else 'LOW')
    print('%s: %s' % (name, ('defined ' + ', '.join('%s:%d' % (r[2], r[3]) for r in defs[:3])) if defs else 'no definition in the index (external or a plain word?)'))
    print('blast radius: %s - %d source files (%d call sites, %d import lines), %d test files' % (radius, len(srcs), calls, len(imps), len(tests)))
    if len(name) < 4:
        print('note: short name, matches may include unrelated words')
    for f in srcs[:30]:
        locs = per[f]
        print('  %s  %s' % (f, ' '.join('%d%s' % (n, {'call': '', 'import': 'i', 'ref': 'r'}[k]) for n, k in locs[:8]) + (' +%d' % (len(locs) - 8) if len(locs) > 8 else '')))
    if len(srcs) > 30:
        print('  ... +%d more files' % (len(srcs) - 30))
    if tests:
        print('tests that mention it: ' + ', '.join(tests[:8]))
    if stem_hit:
        who = []
        st_ = os.path.splitext(os.path.basename(stem_hit[0]))[0]
        for f in project_files():
            if f != stem_hit[0] and lang_of(f) and re.search(r'(?:import|from|require|include|use)[^\n]{0,80}[\'"/. ]%s[\'".; /]' % re.escape(st_), text_of(f)):
                who.append(f)
        if who:
            print('files importing module "%s": %s' % (st_, ', '.join(who[:12]) + (' +%d' % (len(who) - 12) if len(who) > 12 else '')))
    print('legend: 12=call 12i=import 12r=mention')
    return 0

def test_cmd_for(c, t):
    tpl = c.get('test_cmd') or ''
    if not tpl:
        if t.endswith('.py'):
            tpl = 'python3 -m pytest -q {test}' if 'pytest' in read('requirements.txt') + read('pyproject.toml') else 'python3 {test}'
        elif t.endswith(('.js', '.mjs', '.cjs')):
            tpl = 'node {test}'
        elif t.endswith('.go'):
            tpl = 'go test ./%s/...' % os.path.dirname(t)
        else:
            tpl = ''
    return tpl.replace('{test}', t) if tpl else ''

def cmd_tests_for(args):
    if not args:
        print('usage: tests-for FILE|SYMBOL'); return 2
    c = cfg(); a = args[0]
    cands = [f for f in project_files() if f == a or f.endswith('/' + a)]
    if cands:
        ts = tests_for_file(cands[0])
    else:
        rx = re.compile(r'(?<![\w$])%s(?![\w$])' % re.escape(a))
        ts = [f for f in project_files() if is_test(f) and rx.search(text_of(f))][:8]
    if not ts:
        print('no test mentions %s. Write one, or run the full suite.' % a); return 0
    for t in ts:
        print('%s    %s' % (t, test_cmd_for(c, t)))
    return 0

# ------------------------------------------------------------------ run (compressed output)
ANSI = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07')
BAD = re.compile(r'(?i)\b(fail(ed|ure|ing)?|error|exception|traceback|panic|fatal|assert(ion)?|denied|cannot|can\'t|not found|undefined|unresolved|timeout|segfault|abort|✗|✖|×)\b|^E\s{2,}|^\s*>\s|FAILED|npm ERR|error\[E\d+\]|error TS\d+|warning:')
SUMMARY = re.compile(r'(?i)(\d+\s+(passed|failed|passing|failing|errors?|warnings?|skipped|tests?)\b|^tests?:|^ran \d+|^=+ .* =+$|^test result|^ok\s+\S+\s+[\d.]+s|^build (succeeded|failed)|^done in|^finished|^real\s)')
PASSY = re.compile(r'(?i)^\s*(ok\b|pass(ed)?\b|✓|✔|\.+\s*$|\[?\s*ok\s*\]?|-+\s*$|running |compiling |downloading |installing |added \d+ packages|up to date)')

def compress(text, rc, maxn=30):
    text = ANSI.sub('', text)
    raw = [l.split('\r')[-1].rstrip() for l in text.replace('\r\n', '\n').split('\n')]
    raw = [l for l in raw if l.strip()]
    n = len(raw)
    keep = set()
    i = 0
    while i < n:
        l = raw[i]
        if l.startswith('Traceback'):
            j = i
            while j + 1 < n and (raw[j + 1].startswith((' ', '\t')) or not re.match(r'^\w*(Error|Exception)\b', raw[j])) and j - i < 40:
                j += 1
                if re.match(r'^[\w.]*(Error|Exception|Exit|Interrupt)\b', raw[j]):
                    break
            keep.update(range(i, min(n, j + 1))); i = j + 1; continue
        if BAD.search(l) and not PASSY.match(l):
            keep.update(range(max(0, i - 1), min(n, i + 3)))
        elif SUMMARY.search(l):
            keep.add(i)
        i += 1
    keep.update(range(max(0, n - 3), n))
    if rc == 0 and not any(BAD.search(raw[k]) and not PASSY.match(raw[k]) for k in range(n)):
        keep = set(range(max(0, n - 3), n)) | {k for k in range(n) if SUMMARY.search(raw[k])}
    out, prev, cnt = [], None, 0
    for k in sorted(keep):
        l = raw[k][:220]
        if l == prev:
            cnt += 1; continue
        if cnt:
            out[-1] += '  (x%d)' % (cnt + 1)
        prev, cnt = l, 0
        out.append(l)
    if cnt:
        out[-1] += '  (x%d)' % (cnt + 1)
    if len(out) > maxn:
        out = out[:maxn - 8] + ['... (%d more kept lines hidden)' % (len(out) - maxn + 2)] + out[-6:]
    return out, n

def cmd_run(args):
    maxn = 30
    if '--max' in args:
        i = args.index('--max'); maxn = int(args[i + 1]); args = args[:i] + args[i + 2:]
    cmd = ' '.join(args).strip()
    if not cmd:
        print('usage: run "command" [--max N]'); return 2
    rc, out, err = sh(cmd)
    full = out + ('\n' + err if err else '')
    os.makedirs(CACHE, exist_ok=True)
    open(os.path.join(CACHE, 'last_run.log'), 'w', encoding='utf-8').write('$ %s\nexit=%d\n%s\n' % (cmd, rc, full))
    _EXTRA.update(run=cmd[:200], err=first_error(full) if rc != 0 else '')
    lines, n = compress(full, rc, maxn)
    print('exit=%d  %d lines -> %d shown  (full: brain/.cache/last_run.log; grep it)' % (rc, n, len(lines)))
    print('\n'.join(lines))
    return rc

# ------------------------------------------------------------------ diff
def cmd_diff(args):
    base = 'HEAD'
    rc, out, _ = sh('git diff --numstat %s' % base)
    if rc != 0:
        print('not a git repo or no commits'); return 1
    st = parse_structure(); rows = []
    for ln in out.split('\n'):
        a = ln.split('\t')
        if len(a) == 3:
            rows.append((a[2], a[0], a[1]))
    _, un, _ = sh('git ls-files --others --exclude-standard')
    for f in un.split('\n'):
        if f and f not in [r[0] for r in rows]:
            rows.append((f, '+new', ''))
    ign = cfg()['structure_ignore']
    hidden = [r for r in rows if any(fnmatch.fnmatch(r[0], g) for g in ign)]
    rows = [r for r in rows if r not in hidden]
    if not rows and not hidden:
        print('no changes vs HEAD'); return 0
    print('%d files changed%s' % (len(rows), (' (+%d brain/generated files hidden)' % len(hidden)) if hidden else ''))
    for f, a, d in rows[:60]:
        print('%-8s %s  %s' % (('+%s -%s' % (a, d)) if d != '' else a, f, ('- ' + st[f][:70]) if f in st else ''))
    if '--hunks' in args:
        rc, hunks, _ = sh('git diff -U0 %s' % base)
        cur = None; shown = 0
        for ln in hunks.split('\n'):
            if ln.startswith('+++ b/'):
                cur = ln[6:]
            elif ln.startswith('@@') and shown < 80:
                print('  %s %s' % (cur, ln[:110])); shown += 1
    new = [f for f, a, d in rows if a == '+new' and f not in st and not any(fnmatch.fnmatch(f, g) for g in cfg()['structure_ignore'])]
    if new:
        print('NOT YET IN STRUCTURE.md: ' + ', '.join(new[:10]))
    return 0

# ------------------------------------------------------------------ lessons / audit
def cmd_learn(args):
    refs = ''
    test, args = pop_flag(args, '--test')
    if '--ref' in args:
        i = args.index('--ref'); refs = args[i + 1]; args = args[:i] + args[i + 2:]
    text = ' '.join(args).strip()
    if not text:
        print('usage: learn "what cost you time and the fix" [--ref path,symbol] [--test path/to/test::name]'); return 2
    p = 'docs/LESSONS.md'
    head = '# LESSONS (each cost time once). One line each; `audit` flags lines whose files or symbols changed or vanished.\nFormat: `- [date] lesson - refs: path, symbol`\n\n'
    cur = read(p) or head
    if text.lower() in cur.lower():
        print('lesson already recorded'); return 0
    line = '- [%s] %s%s%s' % (today(), text, (' — test: ' + test) if test else '', (' — refs: ' + ', '.join(r.strip() for r in refs.split(',') if r.strip())) if refs else '')
    write(p, cur.rstrip('\n') + '\n' + line + '\n')
    print('learned: ' + line[:160])
    return 0

def git_date(rel):
    rc, out, _ = sh('git log -1 --format=%%cs -- "%s"' % rel)
    return out if rc == 0 else ''

def cmd_audit(args):
    quiet = '--quiet' in args
    idx_names = {r[0] for r in load_idx()}; files = set(project_files())
    E, W, I = [], [], []
    ls = parse_lessons()
    for l in ls:
        for r in l['refs']:
            if '/' in r or re.search(r'\.\w{1,5}$', r):
                if r not in files:
                    E.append('lesson (line %d) points to a file that no longer exists: %s' % (l['line'], r))
                else:
                    d = git_date(r)
                    if d and d > l['date']:
                        W.append('lesson (line %d) is older than the last change of %s (%s > %s): re-verify' % (l['line'], r, d, l['date']))
            elif r not in idx_names:
                E.append('lesson (line %d) points to a symbol that is gone: %s' % (l['line'], r))
    neg = re.compile(r'(?i)\b(never|don\'t|do not|avoid|must not|not use)\b'); pos = re.compile(r'(?i)\b(always|must|should|use)\b')
    for i in range(len(ls)):
        for j in range(i + 1, len(ls)):
            a, b = ls[i], ls[j]
            share = set(toks(a['text'])) & set(toks(b['text']))
            if (set(a['refs']) & set(b['refs']) or len(share) >= 4) and bool(neg.search(a['text'])) != bool(neg.search(b['text'])) and len(share) >= 3:
                W.append('lessons on lines %d and %d may contradict each other (share: %s)' % (a['line'], b['line'], ', '.join(sorted(share)[:5])))
    seen = {}
    for l in ls:
        k = re.sub(r'\W+', ' ', l['text'].lower()).strip()
        if k in seen:
            W.append('lessons on lines %d and %d are duplicates' % (seen[k], l['line']))
        seen[k] = l['line']
    g = read('AI_GUIDE.md')
    if not g:
        E.append('AI_GUIDE.md is missing')
    else:
        for m in sorted(set(re.findall(r'`((?:[\w.-]+/)+[\w.-]+\.\w{1,5})`', g))):
            base = m.rsplit('/', 1)[-1]
            if m not in files and base not in {f.rsplit('/', 1)[-1] for f in files} and not any(fnmatch.fnmatch(m, x) for x in cfg()['structure_ignore']) and not m.startswith(('http', 'brain/', 'docs/<')) and '<' not in m and '*' not in m:
                W.append('AI_GUIDE.md mentions a path that does not exist: %s' % m)
        for row in router_rows():
            for m in re.findall(r'`([A-Za-z_$][\w$.]{3,})`', row):
                if '/' not in m and '.' not in m and m not in idx_names and not re.search(r'\.\w{1,4}$', m):
                    W.append('router row mentions an unknown symbol: %s' % m)
        if 'FILL IN' in g or 'Project in 10 lines' in g and re.search(r'Project in 10 lines[^\n]*\n(?:- [^\n]*:\s*\n){3,}', g):
            W.append('AI_GUIDE.md still has unfilled sections (FILL IN / empty bullets): the brain is only as good as these')
        for t, body in guide_sections():
            if t.startswith('7') and len([x for x in body.split('\n') if x.startswith('- ')]) > 30:
                W.append('changelog (section 7) has over 30 lines: merge the old ones')
    for l in ls:
        if l.get('test') and l['test'].split('::')[0] not in files:
            E.append('lesson (line %d) names a test that no longer exists: %s' % (l['line'], l['test']))
    for n, v in load_recipes().items():
        t = (v.get('test') or '').split('::')[0]
        if t and t not in files:
            W.append('recipe "%s" names a test file that no longer exists: %s' % (n, t))
        m = re.search(r'(?:python3?|node|bash|sh)\s+(\S+\.(?:py|js|sh))', v['cmd'])
        if m and not os.path.exists(os.path.join(ROOT, m.group(1))):
            W.append('recipe "%s" runs %s which does not exist' % (n, m.group(1)))
    for q, pth in bench_rows():
        if pth not in files:
            W.append('docs/BENCH.tsv points to a file that no longer exists: %s' % pth)
    st = parse_structure()
    dm = sum(1 for s in st.values() if 'describe me' in s)
    if dm:
        I.append('%d STRUCTURE.md lines still say "describe me"' % dm)
    for f in sorted(files):
        if f in st or is_binary(os.path.join(ROOT, f)):
            continue
    import glob
    for p in glob.glob(os.path.join(ROOT, cfg()['plans_glob'])):
        age = (datetime.datetime.now().timestamp() - os.path.getmtime(p)) / 86400
        t = open(p, encoding='utf-8', errors='replace').read()
        if age > 45 and re.search(r'^\s*- \[ \]', t, re.M) and 'TEMPLATE' not in p:
            W.append('plan %s has open steps but was not touched for %d days' % (os.path.relpath(p, ROOT), age))
    gen = {f for f, d in st.items() if re.search(r'(?i)\bgenerated\b', d[:200])}
    big = sorted(((est(text_of(f)), f) for f in files if not is_test(f) and f not in gen and f != 'symbols.idx' and not f.endswith('.bundle.html')), reverse=True)[:3]
    for t, f in big:
        if t > 15000:
            I.append('%s is ~%dk tokens: use outline/show, never read it whole' % (f, t // 1000))
    if not quiet or E:
        for lab, arr in (('ERROR', E), ('WARN', W), ('INFO', I)):
            for m in arr[:25]:
                print('%s  %s' % (lab, m))
        print('audit: %d errors, %d warnings, %d notes' % (len(E), len(W), len(I)))
    return 1 if E else 0

# ------------------------------------------------------------------ secrets
SECRET_PATTERNS = [('GitHub token', r'gh[pousr]_[A-Za-z0-9]{30,}'), ('GitHub fine-grained token', r'github_pat_[A-Za-z0-9_]{40,}'), ('AWS access key', r'\bAKIA[0-9A-Z]{16}\b'),
                   ('Private key block', r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----'), ('API key (sk-)', r'\bsk-[A-Za-z0-9_-]{20,}'),
                   ('Slack token', r'\bxox[baprs]-[A-Za-z0-9-]{10,}'), ('Google API key', r'\bAIza[0-9A-Za-z_-]{35}\b'), ('Stripe live key', r'\b[sr]k_live_[0-9A-Za-z]{16,}'),
                   ('Razorpay live key', r'\brzp_live_[0-9A-Za-z]{10,}'), ('JWT', r'\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}'),
                   ('Hard-coded secret', r'''(?i)\b(?:secret|passwd|password|api[_-]?key|access[_-]?token|auth[_-]?token)\b['"]?\s*[:=]\s*['"][A-Za-z0-9/+_=.-]{16,}['"]''')]

def cmd_secrets(args):
    scan = []
    if '--all' in args:
        scan = [(f, i, l) for f in project_files() if not f.startswith('brain/') for i, l in enumerate(text_of(f).split('\n'), 1)]
    else:
        rc, d, _ = sh('git diff --cached -U0')
        cur = None; ln = 0
        for l in d.split('\n'):
            if l.startswith('+++ b/'):
                cur = l[6:]
            elif l.startswith('@@'):
                m = re.search(r'\+(\d+)', l); ln = int(m.group(1)) - 1 if m else 0
            elif l.startswith('+') and not l.startswith('+++'):
                ln += 1; scan.append((cur, ln, l[1:]))
    hits = []
    for f, i, l in scan:
        if 'brain:allow-secret' in l or len(l) > 2000:
            continue
        for name, rx in SECRET_PATTERNS:
            m = re.search(rx, l)
            if m:
                v = m.group(0); hits.append((name, f, i, v[:6] + '…' + v[-2:])); break
    for name, f, i, v in hits[:30]:
        print('SECRET? %s  %s:%d  %s' % (name, f, i, v))
    print('secrets: %s' % ('%d suspicious lines (add `brain:allow-secret` on a line to whitelist it)' % len(hits) if hits else 'none found'))
    return 1 if hits else 0

# ------------------------------------------------------------------ handoff / start / brief
def plan_next():
    import glob
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, cfg()['plans_glob']))):
        if 'TEMPLATE' in p:
            continue
        for ln in open(p, encoding='utf-8', errors='replace'):
            if re.match(r'^\s*- \[( |~)\]', ln):
                out.append((os.path.relpath(p, ROOT), ln.strip()[:170])); break
    return out

def git_state(c):
    _, br, _ = sh('git rev-parse --abbrev-ref HEAD'); _, head, _ = sh('git rev-parse --short HEAD')
    sh('git fetch -q origin', timeout=25)
    rc, behind, _ = sh('git rev-list --count HEAD..origin/%s' % c['main_branch'])
    _, st, _ = sh('git status --short')
    return br, head, (behind if rc == 0 else None), len([x for x in st.split('\n') if x])

def cmd_start(quiet=False):
    seen_reset()
    c = cfg(); br, head, behind, nchg = git_state(c)
    out = ['git: %s @ %s | behind origin/%s: %s | working tree: %s' % (br or '?', head or '?', c['main_branch'], behind if behind is not None else 'unknown', ('%d changed files' % nchg) if nchg else 'clean')]
    if behind not in (None, '0', ''):
        out.append('!! BEHIND: git fetch origin %s && git rebase origin/%s  BEFORE you change anything' % (c['main_branch'], c['main_branch']))
    for p, ln in plan_next():
        out.append('plan [%s] next: %s' % (p, ln))
    h = read('docs/HANDOFF.md')
    if h:
        out.append('handoff (docs/HANDOFF.md):')
        keep = []
        for x in h.strip().split('\n'):
            if x.startswith(('Branch:', 'Last commits')):
                break
            keep.append(x)
        out += ['  ' + x for x in keep[:16] if x.strip()]
    if not quiet:
        print('\n'.join(out))
    return out

def cmd_handoff(args):
    c = cfg(); note = ' '.join(args).strip()
    br, head, behind, nchg = git_state(c)
    _, log, _ = sh('git log -5 --format="%h %cs %s"')
    _, st, _ = sh('git status --short')
    old = read('docs/HANDOFF.md')
    notes = re.findall(r'^- \[\d{4}-\d{2}-\d{2} [^\]]*\] .*$', old, re.M)[-6:]
    if note:
        notes.append('- [%s %s] %s' % (today(), datetime.datetime.now().strftime('%H:%M'), note))
    nx = plan_next()
    t = ['# HANDOFF (written %s by `brain.py handoff`; the next chat reads this first)' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), '',
         'Notes (newest last):'] + (notes or ['- (none yet: `brain.py handoff "what is half done, what to verify"`)'])
    if nx:
        t += ['', 'Plan next step:'] + ['- [%s] %s' % x for x in nx]
    t += ['', 'Branch: %s @ %s | behind origin/%s: %s' % (br, head, c['main_branch'], behind if behind is not None else 'unknown'), '',
          'Last commits:'] + ['- ' + x for x in log.split('\n') if x] + ['', 'Uncommitted (%d):' % nchg] + ['- ' + x for x in st.split('\n')[:20] if x]
    write('docs/HANDOFF.md', '\n'.join(t) + '\n')
    print('handoff: docs/HANDOFF.md written (%d tokens)' % est('\n'.join(t)))
    return 0

def stable_prefix():
    c = cfg(); out = [TERSE, '']
    g = read('AI_GUIDE.md'); proj = ''
    for t, body in guide_sections():
        if t.lower().startswith('project in'):
            proj = '\n'.join(x for x in body.split('\n')[1:] if x.strip() and not x.strip().endswith(':') and 'FILL' not in x)[:900]
    out.append('PROJECT: ' + (proj.replace('\n', '\n  ') if proj else '(AI_GUIDE.md "Project in 10 lines" is empty: fill it from the code, it is the most valuable section)'))
    out += ['', 'LOOP: plan in docs/ -> rebase on origin/%s -> research (2 sources) -> own file + test -> `check` -> STRUCTURE.md + changelog + `learn` -> commit, rebase, push -> UI: screenshots, wait for OK.' % c['main_branch'],
            'TOOLS: ctx "task" | find | explain | show [--since] | outline | impact | tests-for | map DIR | guide SEC | run "cmd" | diff | learn | audit | handoff | secrets',
            WHEN_LINE,
            'NEVER read AI_GUIDE.md / STRUCTURE.md / symbols.idx / generated or built files whole.',
            'SELF-IMPROVE: mistake -> `learn "what broke -> fix" --ref F --test T` | same command 3x -> `recipe add` | ctx pointed at the wrong file -> `bench add` | end of task -> `retro`'] + (['RECIPES (`do NAME`): ' + ', '.join(sorted(load_recipes()))] if load_recipes() else []) + ['']
    return '\n'.join(out)

def cmd_brief(args):
    pre = stable_prefix()
    out = ['--- session state (changes every session; everything above is byte-identical between sessions, so it can be cached) ---']
    out += cmd_start(quiet=True)
    for t, body in guide_sections():
        if t.startswith('7'):
            lines = [x for x in body.split('\n') if x.startswith('- ')][-4:]
            if lines:
                out += ['', 'RECENT CHANGES:'] + [x[:170] for x in lines]
    nl = len(parse_lessons())
    if nl:
        out.append('LESSONS: %d recorded (ctx surfaces the relevant ones)' % nl)
    task = ' '.join(args).strip()
    text = pre + '\n\n' + '\n'.join(out)
    print(text)
    print('\n[brief ~%d tokens]' % est(text))
    if task:
        print(); cmd_ctx([task])
    return 0

def cmd_cost():
    g, s = read('AI_GUIDE.md'), read('STRUCTURE.md')
    files = project_files()
    rows = sorted(((est(text_of(f)), f) for f in files), reverse=True)[:8]
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cmd_brief([])
    b = est(buf.getvalue())
    print('reading AI_GUIDE.md whole: ~%d tokens | STRUCTURE.md whole: ~%d | both: ~%d' % (est(g), est(s), est(g) + est(s)))
    print('`brief`: ~%d tokens  -> saves ~%d%% of the cold start' % (b, round(100 - 100 * b / max(1, est(g) + est(s)))))
    print('whole project: %d files, ~%s tokens (never read it; use ctx/show)' % (len(files), format(sum(est(text_of(f)) for f in files), ',')))
    print('most expensive files to read whole:')
    for t, f in rows:
        print('  ~%6d  %s' % (t, f))
    return 0

# ------------------------------------------------------------------ inventory
def cmd_inventory():
    c = cfg()
    files = [f for f in project_files(c) if f != 'docs/ALL_FEATURES.md']
    listed = parse_structure()
    rows = [(f,) + lines_bytes(f) + (listed.get(f, ''),) for f in files]
    tl, tb = sum(r[1] for r in rows), sum(r[2] for r in rows)
    by_area, by_ext = {}, {}
    for r in rows:
        a = by_area.setdefault(area_of(r[0]), [0, 0, 0]); a[0] += 1; a[1] += r[1]; a[2] += r[2]
        e = by_ext.setdefault(os.path.splitext(r[0])[1].lower() or '(none)', [0, 0, 0]); e[0] += 1; e[1] += r[1]; e[2] += r[2]
    W = ['# %s - everything inside (one-file inventory)' % (c['project'] or os.path.basename(ROOT)), '',
         '> Generated %s by `python3 brain/brain.py inventory`. Do not hand-edit. Purposes come from STRUCTURE.md.' % today(), '',
         '- Files: **%d** - Lines: **%s** - Size: **%s**' % (len(rows), format(tl, ','), kb(tb)), '', '## By area', '', '| Area | Files | Lines | Size |', '|---|---:|---:|---:|']
    for a, v in sorted(by_area.items(), key=lambda kv: -kv[1][1]):
        W.append('| `%s` | %d | %s | %s |' % (a, v[0], format(v[1], ','), kb(v[2])))
    W += ['', '## By file type', '', '| Type | Files | Lines | Size |', '|---|---:|---:|---:|']
    for e, v in sorted(by_ext.items(), key=lambda kv: -kv[1][1]):
        W.append('| `%s` | %d | %s | %s |' % (e, v[0], format(v[1], ','), kb(v[2])))
    W += ['', '## Every file', '']
    grp = {}
    for r in rows:
        grp.setdefault(os.path.dirname(r[0]) or '(root)', []).append(r)
    for g, rs in sorted(grp.items()):
        W += ['### `%s/` - %d files, %s lines' % (g, len(rs), format(sum(x[1] for x in rs), ',')), '', '| File | Lines | Size | Purpose |', '|---|---:|---:|---|']
        for r in rs:
            W.append('| `%s` | %s | %s | %s |' % (os.path.basename(r[0]), format(r[1], ','), kb(r[2]), (r[3] or '').replace('|', '\\|')))
        W.append('')
    write('docs/ALL_FEATURES.md', '\n'.join(W))
    print('inventory: docs/ALL_FEATURES.md (%d files, %s lines)' % (len(rows), format(tl, ',')))

# ------------------------------------------------------------------ check / hooks
def changed_files():
    _, a, _ = sh('git diff --name-only HEAD'); _, b, _ = sh('git ls-files --others --exclude-standard')
    return [f for f in (a + '\n' + b).split('\n') if f]

def cmd_check(args):
    c = cfg(); ok = True
    cmd_index(c, quiet=True)
    ok &= cmd_structure([]) == 0
    ok &= cmd_secrets(['--staged']) == 0
    for label, key in (('build', 'build'), ('syntax', 'syntax')):
        if c['commands'].get(key):
            rc, out, err = sh(c['commands'][key]); lines, n = compress(out + '\n' + err, rc, 10)
            print('%s: %s [%s]' % (label, 'ok' if rc == 0 else 'FAILED', c['commands'][key][:60]))
            if rc: print('\n'.join('   ' + x for x in lines)); ok = False
    if '--changed' in args:
        ch = changed_files(); tests = []
        for f in ch:
            if is_test(f):
                tests.append(f)
            elif f in project_files():
                tests += tests_for_file(f)
        tests = sorted(set(tests))
        cmds = [test_cmd_for(c, t) for t in tests if test_cmd_for(c, t)]
        print('changed files: %d -> %d relevant tests' % (len(ch), len(cmds)))
    else:
        cmds = c['commands'].get('tests', [])
    for cmd in cmds:
        rc, out, err = sh(cmd); lines, n = compress(out + '\n' + err, rc, 8)
        print('test: %s [%s]' % ('ok' if rc == 0 else 'FAILED', cmd[:70]))
        if rc: print('\n'.join('   ' + x for x in lines)); ok = False
    ok &= cmd_audit(['--quiet']) == 0
    print('CHECK:', 'ALL GOOD' if ok else 'PROBLEMS ABOVE')
    return 0 if ok else 1

HOOK = '''#!/bin/sh
# AI BRAIN pre-commit: fresh index, no secrets, STRUCTURE.md honest. (Audit warnings are shown but never block.)
cd "$(git rev-parse --show-toplevel)" || exit 0
python3 brain/brain.py index >/dev/null 2>&1 && git add symbols.idx AI_GUIDE.md 2>/dev/null
python3 brain/brain.py secrets --staged || { echo "commit blocked: possible secret (see above)"; exit 1; }
python3 brain/brain.py structure || { echo "commit blocked: update STRUCTURE.md (python3 brain/brain.py structure --draft)"; exit 1; }
python3 brain/brain.py audit --quiet || echo "(audit found broken references; run: python3 brain/brain.py audit)"
exit 0
'''

# ------------------------------------------------------------------ v2.4: explain, seen-cache, show --since, stable prefix, when
SEEN_CMDS = ('show', 'outline', 'explain')

WHEN_LINE = ('WHEN: where is X? `find X` | what is this feature / where do I start? `ctx "words"` | about to read or change X? `explain X` (definition + callers + tests + lessons in ONE call) | '
             'verify my edit? `show X --since` (changed lines only) | what breaks? `impact X` | the tool says "unchanged"? it is already earlier in this conversation (`--again` reprints) | full table: `when`')

WHEN_TABLE = '''WHEN TO USE WHAT  (python3 brain/brain.py <command>)
 start of a session .............. brief "task"        (stable part first, session state after the marker line)
 where is X defined? ............. find X             (--all also lists hidden nested/common helpers)
 what is this feature / where to start? ... ctx "the user's words"
 about to read or change X ....... explain X          definition + body + callers + tests + lessons in ONE call
                                                       (replaces find + show + impact + tests-for: 4 calls -> 1)
 only the code of X .............. show X [--lines N]
 verify my edit of X ............. show X --since     only the lines that changed since you last looked
 all call sites of X ............. impact X           (blast radius LOW/MEDIUM/HIGH)
 which tests cover file F ........ tests-for F
 the same output again ........... the tool replies "unchanged since shown N min ago": it is earlier in this
                                    conversation, do not ask again. Truly lost it (context cleared)? add --again
 run tests / build ............... run "cmd"          (failures only; full log in brain/.cache/last_run.log)
 a command you keep retyping ..... recipe add NAME "cmd", then do NAME
 the tool pointed at the wrong file ... bench add "words" right/file   (and fix the Router row)
 something cost you time ......... learn "what broke -> fix" --ref F --test T
 end of a task ................... check --changed, retro, handoff "state" if unfinished
 building a system prompt ........ put `prefix` first: it is byte-identical between sessions (prompt-cache friendly)'''

def seen_path():
    return os.path.join(CACHE, 'seen.json')

def seen_load():
    ttl = float(cfg().get('seen_ttl_min', 45)) * 60; now = time.time()
    try:
        d = json.load(open(seen_path(), encoding='utf-8'))
    except (OSError, ValueError):
        d = {}
    for k in ('items', 'bodies'):
        d[k] = {a: b for a, b in (d.get(k) or {}).items() if now - b.get('t', 0) <= ttl}
    return d

def seen_save(d):
    try:
        os.makedirs(CACHE, exist_ok=True)
        for k, cap in (('items', 200), ('bodies', 60)):
            if len(d[k]) > cap:
                d[k] = dict(sorted(d[k].items(), key=lambda kv: kv[1].get('t', 0))[-cap:])
        json.dump(d, open(seen_path(), 'w', encoding='utf-8'))
    except OSError:
        pass

def seen_reset():
    """A new session (brief/start) forgets what was shown: the AI's context may be fresh."""
    try:
        os.remove(seen_path())
    except OSError:
        pass

def remember_body(rel, name, text):
    if cfg().get('seen_cache', True):
        d = seen_load(); d['bodies']['%s::%s' % (rel, name)] = {'t': time.time(), 'text': text[:30000]}; seen_save(d)

def recall_body(rel, name):
    b = seen_load()['bodies'].get('%s::%s' % (rel, name))
    return (b['text'], int((time.time() - b['t']) / 60)) if b else None

def run_seen(cmd, args, fn, again):
    """Run a read-only command; if its output is byte-identical to what this session already got, print a one-line stub instead."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn() or 0
    text = buf.getvalue(); key = cmd + ' ' + ' '.join(args)
    h = hashlib.md5(text.encode('utf-8', 'replace')).hexdigest()
    d = seen_load(); it = d['items'].get(key)
    if rc == 0 and not again and it and it.get('h') == h and len(text) >= 160:
        tok = est(text)
        print('[%s: unchanged since shown %d min ago (%d lines, ~%d tokens not re-sent). It is earlier in this conversation; add --again to print it anyway.]' % (key[:60], int((time.time() - it['t']) / 60), text.count('\n'), tok))
        _EXTRA['saved'] = tok
    else:
        sys.stdout.write(text)
        if rc == 0:
            d['items'][key] = {'h': h, 't': time.time()}; seen_save(d)
    return rc

def show_since(rel, name, a1, b1, cur):
    """Only the lines of a symbol that changed since it was last shown (this session), else since git HEAD."""
    old = recall_body(rel, name)
    if old is not None:
        prev, ago = old
        if prev == cur:
            print('%s:%d-%d unchanged since you last saw it (%d min ago)' % (rel, a1, b1, ago)); return 0
        d = [l for l in difflib.unified_diff(prev.split('\n'), cur.split('\n'), lineterm='', n=2) if not l.startswith(('---', '+++'))]
        print('%s:%d-%d changed since you last saw it (%d min ago): +%d -%d' % (rel, a1, b1, ago, sum(1 for l in d if l.startswith('+')), sum(1 for l in d if l.startswith('-'))))
        print('\n'.join(d[:60]))
        if len(d) > 60:
            print('... +%d more diff lines' % (len(d) - 60))
        return 0
    rc, out, _ = sh('git diff -U2 HEAD -- ' + shlex.quote(rel))
    keep = []
    for h in re.split(r'(?m)^(?=@@ )', out if rc == 0 else ''):
        m = re.match(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@', h)
        if m and int(m.group(1)) <= b1 and int(m.group(1)) + max(int(m.group(2) or 1), 1) - 1 >= a1:
            keep.append(h.rstrip('\n'))
    if keep:
        print('%s:%d-%d changed vs git HEAD (no earlier view this session):' % (rel, a1, b1)); print('\n'.join('\n'.join(keep).split('\n')[:60]))
    else:
        print('%s:%d-%d no change vs git HEAD in this range, and no earlier view this session (`show %s` prints the body)' % (rel, a1, b1, name))
    return 0

def cmd_when(args=None):
    print(WHEN_TABLE); return 0

def cmd_prefix(args=None):
    """The stable part of `brief`: byte-identical between sessions (put it first in a cached system prompt)."""
    p = stable_prefix(); print(p)
    sys.stderr.write('[prefix ~%d tokens, identical between sessions]\n' % est(p)); return 0

def cmd_explain(args):
    """Everything needed before touching X, in one call: definition, body, callers, tests, lessons."""
    maxn = 40
    if '--lines' in args:
        i = args.index('--lines'); maxn = int(args[i + 1]); args = args[:i] + args[i + 2:]
    if not args:
        print('usage: explain NAME [--lines N]'); return 2
    name = args[0]
    rows = [r for r in load_idx() if r.name == name] or [r for r in load_idx() if r.name.lower() == name.lower()]
    rows.sort(key=lambda r: (RANK.get(r.kind, 4), r.rel, r.line))
    if not rows:
        print('no symbol "%s". Try: find %s | ctx "words"' % (name, name[:6])); return 1
    r = rows[0]
    print('%s  %s  %s%s' % (r.name, r.kind, fmt_loc(r), ('  ' + r.sig) if r.sig else ''))
    if len(rows) > 1:
        print('also defined: ' + ', '.join(fmt_loc(x) for x in rows[1:5]))
    pur = parse_structure().get(r.rel)
    if pur:
        print('file: ' + pur[:140])
    lines = text_of(r.rel).split('\n')
    a, b = (r.line - 1, r.end - 1) if r.end > r.line else body_range(lines, r.line - 1, lang_of(r.rel) or '', maxn)
    seg = lines[a:b + 1]
    remember_body(r.rel, name, '\n'.join(seg))
    print('--- BODY (%d lines)' % len(seg)); print('\n'.join(seg[:maxn]))
    if len(seg) > maxn:
        print('... +%d more lines (explain %s --lines %d)' % (len(seg) - maxn, name, len(seg)))
    defs, stem_hit, per = impact_scan(name)
    srcs = sorted(f for f in per if not is_test(f)); tests_m = sorted(f for f in per if is_test(f))
    calls = sum(1 for f in srcs for _, k in per[f] if k == 'call')
    print('--- USED BY  blast radius %s: %d source files, %d call sites, %d test files%s' % ('HIGH' if len(srcs) > 12 else ('MEDIUM' if len(srcs) > 3 else 'LOW'), len(srcs), calls, len(tests_m), '  (short name: may include unrelated words)' if len(name) < 4 else ''))
    for f in srcs[:6]:
        print('  %s  %s' % (f, ' '.join('%d%s' % (n, {'call': '', 'import': 'i', 'ref': 'r'}[k]) for n, k in per[f][:6])))
    if len(srcs) > 6:
        print('  ... +%d more files (impact %s)' % (len(srcs) - 6, name))
    print('--- TESTS')
    ts = tests_for_file(r.rel)[:3]
    if ts:
        for t in ts:
            print('  %s%s' % (t, ('   run: ' + test_cmd_for(cfg(), t)) if test_cmd_for(cfg(), t) else ''))
    else:
        print('  none found for %s' % r.rel + ('; tests mentioning the name: ' + ', '.join(tests_m[:3]) if tests_m else ''))
    wx = re.compile(r'(?<![\w$])%s(?![\w$])' % re.escape(name)); ls = [l for l in parse_lessons() if name in l['refs'] or r.rel in l['refs'] or wx.search(l['text'])]
    print('--- LESSONS' + ('' if ls else ': none'))
    for l in ls[:3]:
        print('  - ' + l['text'][:150])
    return 0

# ------------------------------------------------------------------ self-improvement: usage log, retro, recipes, bench
class _Tee:
    def __init__(self, w):
        self.w, self.n = w, 0
    def write(self, x):
        self.n += len(x); return self.w.write(x)
    def flush(self):
        self.w.flush()
    def __getattr__(self, k):
        return getattr(self.w, k)

_EXTRA = {}
_LAST_RANK = []
NOLOG = ('selftest', 'version', 'retro', 'help')

def log_usage(cmd, args, out_chars, rc, ms):
    """One local JSON line per command (brain/.cache/usage.jsonl, git-ignored, never sent anywhere): feeds `retro`."""
    try:
        if not cfg().get('telemetry', True):
            return
        os.makedirs(CACHE, exist_ok=True); p = os.path.join(CACHE, 'usage.jsonl')
        rec = {'t': int(time.time()), 'cmd': cmd, 'a': ' '.join(args)[:100], 'out': out_chars, 'rc': rc, 'ms': ms}
        rec.update(_EXTRA)
        with open(p, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec) + '\n')
        if os.path.getsize(p) > 400000:
            keep = open(p, encoding='utf-8').read().split('\n')[-1500:]
            open(p, 'w', encoding='utf-8').write('\n'.join(keep))
    except Exception:
        pass

def read_usage():
    rows = []
    try:
        for ln in open(os.path.join(CACHE, 'usage.jsonl'), encoding='utf-8'):
            try:
                rows.append(json.loads(ln))
            except ValueError:
                pass
    except OSError:
        pass
    return rows

def first_error(full):
    ls = [l.strip() for l in full.split('\n') if l.strip()]
    exc = [l for l in ls if re.match(r'^[\w.]*(?:Error|Exception|Warning)\b', l)]       # Python: the last line of a traceback is the real error
    if exc:
        return exc[-1][:160]
    for l in ls:
        if re.search(r'(?i)\b(error|failed|failure|exception|assert\w*|not found|cannot|undefined)\b', l) and not l.startswith('Traceback'):
            return l[:160]
    return ls[-1][:160] if ls else ''

HOG_ADVICE = {'ctx': 'pass --max 600', 'show': 'use --lines N', 'outline': 'use `find NAME` instead', 'map': 'map a sub-folder', 'run': 'lower --max, then grep brain/.cache/last_run.log'}

def cmd_retro(args):
    """What to learn from this working window: mistakes to record, commands worth turning into recipes, find misses, token hogs."""
    p = os.path.join(CACHE, 'usage.jsonl')
    if '--clear' in args:
        if os.path.exists(p):
            os.remove(p)
        print('retro: usage log cleared'); return 0
    rows = read_usage()
    if not rows:
        print('retro: nothing recorded yet (it fills as brain.py is used in this checkout)'); return 0
    out = ['retro: %d commands, ~%d tokens of brain output (local log brain/.cache/usage.jsonl, never sent anywhere)' % (len(rows), sum(r.get('out', 0) for r in rows) // 4)]
    flagged = False
    lessons = ' '.join(l['text'].lower() for l in parse_lessons())
    runs = [r for r in rows if r.get('run')]
    by = collections.OrderedDict()
    for r in runs:
        by.setdefault(r['run'], []).append(r)
    fixed, still = [], []
    for cmd, rs in by.items():
        bad = [x for x in rs if x.get('rc', 0) != 0]
        if bad:
            err = bad[-1].get('err', '')
            if err and err.lower()[:40] in lessons:
                continue
            (fixed if rs[-1].get('rc', 0) == 0 else still).append((cmd, err))
    for cmd, err in fixed[:4]:
        out.append('MISTAKE (failed, then passed): %s  ->  %s' % (cmd[:70], err[:90])); flagged = True
    if fixed:
        out.append('  -> record each: python3 brain/brain.py learn "<what broke> -> <the fix>" --ref <file> [--test <test file>]')
    for cmd, err in still[:3]:
        out.append('STILL FAILING: %s  ->  %s' % (cmd[:70], err[:90])); flagged = True
    have = {v.get('cmd') for v in load_recipes().values()}
    for cmd, n in collections.Counter(r['run'] for r in runs).most_common(3):
        if n >= 3 and cmd not in have:
            out.append('REPEATED %dx: %s' % (n, cmd[:80]))
            out.append('  -> one word from now on: python3 brain/brain.py recipe add <name> "%s" --note "<why>" [--test <file>]' % cmd[:60]); flagged = True
    for q, n in collections.Counter(r['miss'] for r in rows if r.get('miss')).most_common(3):
        if n >= 2:
            out.append('find "%s" found nothing %dx  ->  Router row / STRUCTURE.md line for it, or `bench add "%s" <file>`' % (q, n, q)); flagged = True
    per = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        per[r['cmd']][0] += 1; per[r['cmd']][1] += r.get('out', 0)
    top = sorted(per.items(), key=lambda kv: -kv[1][1])[:3]
    out.append('TOKENS by command: ' + ', '.join('%s %dx ~%dt' % (k, v[0], v[1] // 4) for k, v in top))
    sv = [r['saved'] for r in rows if r.get('saved')]
    if sv:
        out.append('SEEN-CACHE: %d repeated reads answered "unchanged" (~%d tokens not re-sent)' % (len(sv), sum(sv)))
    for k, v in top:
        if v[0] >= 2 and v[1] / v[0] / 4 > 1200 and k in HOG_ADVICE:
            out.append('HEAVY: `%s` averages ~%d tokens  ->  %s' % (k, v[1] // v[0] // 4, HOG_ADVICE[k])); flagged = True
    if not flagged:
        out.append('nothing to improve right now')
    out.append('then: audit   |   `retro --clear` starts a fresh window')
    print('\n'.join(out)); return 0

def recipes_path():
    return os.path.join(HERE, 'recipes.json')

def load_recipes():
    try:
        return json.load(open(recipes_path(), encoding='utf-8'))
    except (OSError, ValueError):
        return {}

def pop_flag(args, name):
    if name in args:
        i = args.index(name)
        return args[i + 1] if i + 1 < len(args) else '', args[:i] + args[i + 2:]
    return '', args

def cmd_recipe(args):
    """recipe list | add NAME "cmd" [--note why] [--test file] | rm NAME   (a recipe = a command used again and again, run with `do NAME`)"""
    sub = args[0] if args else 'list'; a = args[1:]; r = load_recipes()
    if sub == 'list':
        if not r:
            print('no recipes yet. When a command repeats 3x, `retro` suggests one.'); return 0
        for n, v in sorted(r.items()):
            print('%-16s %s%s%s   (used %dx)' % (n, v['cmd'], ('  # ' + v['note']) if v.get('note') else '', ('  [test: %s]' % v['test']) if v.get('test') else '', v.get('uses', 0)))
        return 0
    if sub == 'rm':
        if a and a[0] in r:
            del r[a[0]]; json.dump(r, open(recipes_path(), 'w', encoding='utf-8'), indent=2, sort_keys=True); print('removed', a[0]); return 0
        print('no such recipe'); return 1
    if sub == 'add':
        note, a = pop_flag(a, '--note'); test, a = pop_flag(a, '--test')
        if len(a) < 2:
            print('usage: recipe add NAME "command" [--note why] [--test path]'); return 2
        name, cmd = a[0], ' '.join(a[1:])
        if not re.fullmatch(r'[a-z][a-z0-9-]{1,30}', name):
            print('name: lowercase letters, digits, dashes (2-31 chars)'); return 2
        if any(re.search(rx, cmd) for _, rx in SECRET_PATTERNS):
            print('refused: the command contains something that looks like a secret'); return 1
        if test and not os.path.exists(os.path.join(ROOT, test.split('::')[0])):
            print('test file not found: ' + test); return 1
        r[name] = {'cmd': cmd, 'note': note, 'test': test, 'added': today(), 'uses': r.get(name, {}).get('uses', 0)}
        json.dump(r, open(recipes_path(), 'w', encoding='utf-8'), indent=2, sort_keys=True)
        print('recipe saved: `do %s` runs  %s' % (name, cmd)); return 0
    print('usage: recipe list | add NAME "cmd" [--note why] [--test file] | rm NAME'); return 2

def cmd_do(args):
    r = load_recipes()
    if not args or args[0] not in r:
        print('usage: do NAME [args]   (recipes: %s)' % (', '.join(sorted(r)) or 'none yet')); return 2
    v = r[args[0]]; extra = ' '.join(args[1:])
    cmd = v['cmd'].replace('{args}', extra) if '{args}' in v['cmd'] else (v['cmd'] + (' ' + extra if extra else ''))
    v['uses'] = v.get('uses', 0) + 1
    json.dump(r, open(recipes_path(), 'w', encoding='utf-8'), indent=2, sort_keys=True)
    print('do %s: %s' % (args[0], cmd))
    return cmd_run([cmd])

def bench_rows():
    out = []
    for ln in (read('docs/BENCH.tsv') or '').split('\n'):
        if ln.strip() and not ln.startswith('#') and '\t' in ln:
            q, _, p = ln.partition('\t'); out.append((q.strip(), p.strip()))
    return out

def cmd_bench(args):
    """bench add "words you would say" path   |   bench   -> does `ctx` rank the right file in its top 5? (hit@1 / hit@5)"""
    global _LAST_RANK
    if args and args[0] == 'add':
        if len(args) < 3:
            print('usage: bench add "words you would say" path/to/the/right/file'); return 2
        q, pth = args[1], args[2]
        if pth not in project_files():
            print('not a project file: ' + pth); return 1
        cur = read('docs/BENCH.tsv') or '# query<TAB>the file `ctx` must rank in its top 5. `python3 brain/brain.py bench` prints the hit rate. Add a line whenever ctx pointed at the wrong file.\n'
        line = '%s\t%s' % (q, pth)
        if line in cur:
            print('already in bench'); return 0
        write('docs/BENCH.tsv', cur.rstrip('\n') + '\n' + line + '\n'); print('bench: added'); return 0
    rows = bench_rows()
    if not rows:
        print('bench: empty. Add pairs: bench add "words you would say" path/to/the/right/file'); return 0
    h1 = h5 = 0; miss = []
    for q, pth in rows:
        _LAST_RANK = []
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_ctx([q])
        rk = _LAST_RANK; pos = rk.index(pth) + 1 if pth in rk else 0
        h1 += pos == 1; h5 += 1 <= pos <= 5
        if not 1 <= pos <= 5:
            miss.append((q, pth, pos, rk[0] if rk else 'nothing'))
    n = len(rows)
    print('bench: %d queries   hit@1 %d%%   hit@5 %d%%' % (n, 100 * h1 // n, 100 * h5 // n))
    for q, pth, pos, got in miss:
        print('MISS "%s": wanted %s (rank %s), got %s' % (q, pth, pos or 'none', got))
        print('  -> add a Router row  | %s | `%s` | <2-4 symbols> |  to AI_GUIDE.md, or a clearer STRUCTURE.md line for it; then re-run bench' % (q, pth))
    return 1 if miss else 0

def cmd_ready(args=None):
    """Is the brain ready to work with? Lists what is still missing; exit 0 only when READY."""
    c = cfg(); todo = []; note = ''
    g = read('AI_GUIDE.md') or ''
    if not g:
        todo.append('AI_GUIDE.md is missing: run `python3 brain/brain.py init`')
    else:
        if re.search(r'FILL (?:THIS )?IN', g) or re.search(r'Project in 10 lines[^\n]*\n(?:- [^\n]*:\s*\n){3,}', g):
            todo.append('AI_GUIDE.md: fill "Project in 10 lines" (answer every bullet) and the sections marked (FILL IN) from the real code, then delete the markers')
        if g and not router_rows():
            todo.append('AI_GUIDE.md: Router has no rows (one row per feature: user words -> files -> 2-4 symbols)')
    dm = sum(1 for v in parse_structure().values() if 'describe me' in v)
    if dm:
        todo.append('STRUCTURE.md: %d lines still say "describe me" (write what each file DOES, one line)' % dm)
    cm = c.get('commands') or {}
    if not (cm.get('build') or cm.get('syntax') or cm.get('tests') or c.get('commands_checked')):
        todo.append('brain/brain.json: put the real build/syntax/tests commands in "commands" (or set "commands_checked": true if the project has none)')
    rc, _, _ = sh('git rev-parse --is-inside-work-tree')
    if rc == 0:
        _, hp, _ = sh('git config core.hooksPath')
        if hp != '.githooks' or not os.path.exists(os.path.join(ROOT, '.githooks', 'pre-commit')):
            note = 'note: git hook not active (no secret scan on commit): run `python3 brain/brain.py hooks`; if git refuses the setting, run `brain.py secrets` before committing'
    p = os.path.join(ROOT, 'symbols.idx')
    if not os.path.exists(p):
        todo.append('symbols.idx missing: run `python3 brain/brain.py index`')
    rows = load_idx()
    print('files: %d   symbols: %d   (index refreshes itself; hook refreshes it on every commit)' % (len(project_files(c)), len(rows)))
    if todo:
        print('NOT READY (%d):' % len(todo))
        for t in todo:
            print('  - ' + t)
        if note:
            print(note)
        return 1
    print('READY')
    if note:
        print(note)
    return 0

def cmd_hooks():
    write('.githooks/pre-commit', HOOK)
    os.chmod(os.path.join(ROOT, '.githooks', 'pre-commit'), 0o755)
    rc, _, err = sh('git config core.hooksPath .githooks')
    print('hooks: installed .githooks/pre-commit' + ('' if rc == 0 else ' (git config failed: %s)' % err))

# ------------------------------------------------------------------ init / multi-tool pointers
def pointer_text(project):
    return '''# %s - AI instructions (generated by ai-brain-kit; edit docs/AI_START_HERE.md, not this file)

1. FIRST command of every session:  python3 brain/brain.py brief "<your task in a few words>"
2. Do NOT read AI_GUIDE.md, STRUCTURE.md or symbols.idx whole, and never generated/built files. Navigate with:
   ctx "task" | find NAME | explain NAME | show NAME [--since] | outline FILE | impact NAME | tests-for FILE | map DIR | guide SECTION   (all: python3 brain/brain.py <cmd>)
   Right tool at the right time: `python3 brain/brain.py when`.  About to read or change X? `explain X` (definition + callers + tests + lessons in ONE call). After editing X? `show X --since` (only the changed lines).
   A reply "unchanged since shown N min ago" means that text is already earlier in this conversation: do not ask again (`--again` only if your context was cleared).
3. Run tests/builds through:  python3 brain/brain.py run "<command>"   (failures only; full log in brain/.cache/last_run.log)
4. Output rules (terse): no narration ("let me check..."), no recap of what you just did, no permission-seeking for obvious steps, code/diff first.
   Final reply = what changed / what could not be verified / what the owner must decide.
5. Finish: python3 brain/brain.py check --changed ; update STRUCTURE.md for added/moved files ; add a changelog line (AI_GUIDE section 7) ;
   python3 brain/brain.py retro  (then: learn "what broke -> fix" --ref file --test testfile | recipe add NAME "cmd" for a command used 3x | bench add "words" file when ctx missed) ;
   python3 brain/brain.py handoff "state" if the work is unfinished.
6. Before you commit: python3 brain/brain.py secrets --staged . Rebase on the base branch before every push. UI changes: screenshots first, wait for approval.
7. If you build the system prompt yourself: put the output of `python3 brain/brain.py prefix` first (byte-identical between sessions, so provider prompt caching applies), then `brief` for the session state.
''' % project

TOOLS = {  # tool -> [(path, kind)]  kind: plain | mdc | claude
    'claude':   [('CLAUDE.md', 'claude')],
    'agents':   [('AGENTS.md', 'plain')],      # Codex, Jules, Amp, Zed, Warp, Factory, and many others read AGENTS.md
    'cursor':   [('.cursor/rules/brain.mdc', 'mdc'), ('.cursorrules', 'plain')],
    'copilot':  [('.github/copilot-instructions.md', 'plain')],
    'windsurf': [('.windsurf/rules/brain.md', 'plain'), ('.windsurfrules', 'plain')],
    'gemini':   [('GEMINI.md', 'plain')],
    'cline':    [('.clinerules', 'plain')],
    'aider':    [('CONVENTIONS.md', 'plain')],
}
MARK_A, MARK_B = '<!-- BRAIN:START -->', '<!-- BRAIN:END -->'

def write_pointer(path, kind, body):
    cur = read(path)
    block = '%s\n%s\n%s' % (MARK_A, body.strip(), MARK_B)
    if cur and MARK_A in cur:
        new = re.sub(re.escape(MARK_A) + '.*?' + re.escape(MARK_B), lambda m: block, cur, flags=re.S); action = 'updated'
    elif cur:
        new = cur.rstrip('\n') + '\n\n' + block + '\n'; action = 'appended to existing'
    else:
        head = '---\ndescription: Project brain - how to navigate and work in this codebase\nalwaysApply: true\n---\n' if kind == 'mdc' else ''
        new = head + block + '\n'; action = 'wrote'
    write(path, new)
    print('init: %s %s' % (action, path))

def install_pointers(tools, project):
    names = list(TOOLS) if 'all' in tools else tools
    for t in names:
        if t not in TOOLS:
            print('init: unknown tool "%s" (known: %s, all)' % (t, ', '.join(TOOLS))); continue
        for path, kind in TOOLS[t]:
            write_pointer(path, kind, pointer_text(project))

def detect(files):
    names = {os.path.basename(f) for f in files}
    cmds, tcmd = {"build": "", "syntax": "", "tests": []}, ''
    if 'package.json' in names:
        try:
            sc = json.load(open(os.path.join(ROOT, 'package.json'))).get('scripts', {})
        except Exception:
            sc = {}
        cmds['build'] = 'npm run build' if 'build' in sc else ''
        cmds['syntax'] = 'npm run lint' if 'lint' in sc else ''
        cmds['tests'] = ['npm test'] if 'test' in sc else []
    elif names & {'pyproject.toml', 'setup.py', 'requirements.txt'}:
        cmds['syntax'] = 'python3 -m compileall -q .'
        if any(f.startswith('tests/') or os.path.basename(f).startswith('test_') for f in files):
            cmds['tests'] = ['python3 -m pytest -q']; tcmd = 'python3 -m pytest -q {test}'
    elif 'go.mod' in names:
        cmds['build'] = 'go build ./...'; cmds['tests'] = ['go test ./...']
    elif 'Cargo.toml' in names:
        cmds['build'] = 'cargo build'; cmds['tests'] = ['cargo test']
    elif 'Makefile' in names:
        cmds['build'] = 'make'
    return cmds, tcmd

def cmd_init(args):
    c = cfg(); files = project_files(c)
    tools = ['claude', 'agents']
    if '--tool' in args:
        tools = [t.strip() for t in args[args.index('--tool') + 1].split(',') if t.strip()]
    p = os.path.join(HERE, CFG_NAME)
    if not os.path.exists(p):
        cmds, tcmd = detect(files)
        c['project'] = os.path.basename(ROOT); c['commands'] = cmds; c['test_cmd'] = tcmd
        json.dump(c, open(p, 'w', encoding='utf-8'), indent=2); print('init: wrote brain/brain.json (project=%s)' % c['project'])
    tpl = os.path.join(HERE, 'templates'); proj = c['project'] or os.path.basename(ROOT)
    exts = {}
    for f in files:
        e = os.path.splitext(f)[1].lower(); exts[e] = exts.get(e, 0) + 1
    topt = ', '.join('%s x%d' % (e or 'none', n) for e, n in sorted(exts.items(), key=lambda kv: -kv[1])[:6])
    for name, dst in (('AI_GUIDE.md', 'AI_GUIDE.md'), ('PLAN_TEMPLATE.md', 'docs/PLAN_TEMPLATE.md'), ('AI_START_HERE.md', 'docs/AI_START_HERE.md'), ('LESSONS.md', 'docs/LESSONS.md')):
        s = os.path.join(tpl, name)
        if not os.path.exists(os.path.join(ROOT, dst)) and os.path.exists(s):
            write(dst, open(s, encoding='utf-8').read().replace('{{PROJECT}}', proj).replace('{{TOP_TYPES}}', topt)); print('init: wrote', dst)
        elif os.path.exists(os.path.join(ROOT, dst)):
            print('init: kept existing', dst)
    install_pointers(tools, proj)
    gi = read('.gitignore')
    if 'brain/.cache' not in gi:
        write('.gitignore', (gi.rstrip('\n') + '\n' if gi else '') + 'brain/.cache/\n__pycache__/\n')
    if not read('STRUCTURE.md'):
        write('STRUCTURE.md', '# STRUCTURE.md - every file and what it does\n\nOne line per file: ``- `path` — what it does``. `python3 brain/brain.py structure` fails if a file is missing here.\n'
                             'Rule: add/rename/move/delete a file => update this file in the same change. Do not read it whole: `brain.py map DIR`.\n')
    global _FILES
    _FILES = None
    cmd_structure(['--draft']); cmd_index(c)
    if '--no-hooks' not in args:
        cmd_hooks()
    print('\ninit done. Next (ask an AI with the codebase-brain skill): fill AI_GUIDE.md sections "Project in 10 lines", Architecture, Router; replace every "describe me" in STRUCTURE.md.\nThen: python3 brain/brain.py brief')

def main():
    a = sys.argv[1:]
    cmd = a[0] if a else 'help'; r = a[1:]
    table = {'init': lambda: cmd_init(r), 'index': lambda: cmd_index(), 'find': lambda: cmd_find(r), 'outline': lambda: cmd_outline(r), 'show': lambda: cmd_show(r),
             'structure': lambda: cmd_structure(r), 'map': lambda: cmd_map(r), 'guide': lambda: cmd_guide(r), 'ctx': lambda: cmd_ctx(r), 'impact': lambda: cmd_impact(r),
             'tests-for': lambda: cmd_tests_for(r), 'run': lambda: cmd_run(r), 'diff': lambda: cmd_diff(r), 'learn': lambda: cmd_learn(r), 'audit': lambda: cmd_audit(r),
             'secrets': lambda: cmd_secrets(r), 'handoff': lambda: cmd_handoff(r), 'brief': lambda: cmd_brief(r), 'cost': lambda: cmd_cost(), 'ready': lambda: cmd_ready(), 'retro': lambda: cmd_retro(r), 'explain': lambda: cmd_explain(r), 'when': lambda: cmd_when(r), 'prefix': lambda: cmd_prefix(r), 'recipe': lambda: cmd_recipe(r), 'do': lambda: cmd_do(r), 'bench': lambda: cmd_bench(r), 'inventory': lambda: cmd_inventory(),
             'start': lambda: (cmd_start(), 0)[1], 'check': lambda: cmd_check(r), 'hooks': lambda: cmd_hooks(), 'version': lambda: print('ai-brain', VERSION)}
    if cmd == 'selftest':
        import runpy
        return runpy.run_path(os.path.join(HERE, 'selftest.py'), run_name='__main__').get('RESULT', 0)
    if cmd in table:
        t0 = time.time(); tee = _Tee(sys.stdout); sys.stdout = tee; rc = 1
        try:
            if cmd in SEEN_CMDS and cfg().get('seen_cache', True):
                again = '--again' in r; r[:] = [a for a in r if a != '--again']
                rc = run_seen(cmd, r, table[cmd], again)
            else:
                rc = table[cmd]() or 0
            return rc
        finally:
            sys.stdout = tee.w
            if cmd not in NOLOG:
                log_usage(cmd, r, tee.n, rc, int((time.time() - t0) * 1000))
    print(__doc__); return 0

if __name__ == '__main__':
    try:
        sys.exit(main() or 0)
    except BrokenPipeError:
        sys.exit(0)
