"""이미 쓰는 디자인 시스템의 토큰에서 브랜드 색과 둥글기를 읽는다(#50) — palette_pick.py --tokens 가 쓴다.

python3 import_tokens.py <파일>   → {"brand": "#RRGGBB", "brand_from": "--primary", "radius": [r_s, r_m, r_l], "radius_from": "--radius", "mono": false}

읽는 파일:
- CSS(.css·.scss·.less) — CSS 변수. shadcn/ui `globals.css`(v3 `--primary: 222 47% 11%`, v4 `--primary: oklch(…)`), Tailwind v4 `@theme`, 직접 만든 `:root` 토큰.
  `.dark`·다크 모드 블록은 뺀다(라이트 기본값만). `var(--x)`는 따라간다.
- JSON(.json) — W3C 디자인 토큰(`$value`)·Style Dictionary·Tokens Studio(`value`), 평범한 중첩 객체. `{color.primary.500}` 참조는 따라간다.
- JS·TS(.js·.mjs·.cjs·.ts·.jsx·.tsx) — MUI `createTheme({palette: {primary: {main}}, shape: {borderRadius}})`, Tailwind v3 `theme.colors`.
색 표기: #hex · rgb() · hsl() · shadcn v3의 괄호 없는 HSL · oklch().

브랜드 색: 이름에 `brand`(먼저)나 `primary`가 든 토큰 — 단계가 없거나 main·DEFAULT·base인 것, 그다음 500에 가까운 단계.
글자·선·바탕·눌림처럼 브랜드 위에 얹는 값(foreground·text·hover…)이나 부품 토큰(button-primary)은 뺀다.
둥글기(derive.py의 r_s 배지 · r_m 버튼·입력 · r_l 카드·블록): shadcn `--radius`는 그 규칙대로(버튼 radius-2px, 카드 radius+4px),
radius 토큰이 sm·md·lg로 나뉘어 있으면 md → r_m, lg → r_l, 하나뿐이면(MUI borderRadius) 버튼·카드 모두 그 값. r_s는 r_m의 절반.
나머지 색(바탕·글자·오류·의미색)은 하네스가 브랜드에서 계산한다 — 대비(WCAG AA)를 맞추는 일은 derive.py가 한다.
"""
import colorsys, json, math, pathlib, re, sys

class TokenError(Exception): pass

# ---------- 색 표기 → (r, g, b) 0~1 ----------
NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)"
def _num(x, scale=1.0):
    x = x.strip(); return float(x[:-1]) / 100 * scale if x.endswith("%") else float(x)
def _args(s): return [p for p in re.split(r"[\s,/]+", s.strip()) if p]
def _hue(x):
    x = x.strip().lower()
    for u, k in (("deg", 1), ("grad", .9), ("rad", 180 / math.pi), ("turn", 360)):
        if x.endswith(u): return float(x[:-len(u)]) * k
    return float(x)
def _oklch_rgb(L, C, h):
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l, m, s = ((L + p * a + q * b) ** 3 for p, q in ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.2914855480)))
    lin = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    enc = lambda v: 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
    return tuple(max(0.0, min(1.0, enc(max(0.0, v)))) for v in lin)

def parse_color(v):
    """색 표기 하나를 (r, g, b)로. 색이 아니면 None."""
    s = str(v).strip().lower().rstrip(";").strip()
    m = re.fullmatch(r"#([0-9a-f]{3,8})", s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4): h = "".join(c * 2 for c in h[:3])
        elif len(h) in (6, 8): h = h[:6]
        else: return None
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    m = re.fullmatch(r"(rgba?|hsla?|oklch)\((.*)\)", s)
    fn, body = (m.group(1), m.group(2)) if m else ("hsl", s)        # 괄호 없는 값은 shadcn v3 HSL("222.2 47.4% 11.2%")만 받는다
    p = _args(body)
    try:
        if fn.startswith("rgb") and len(p) >= 3: return tuple(_num(x, 255) / 255 for x in p[:3])
        if fn.startswith("hsl") and len(p) >= 3 and (m or (p[1].endswith("%") and p[2].endswith("%"))):
            return colorsys.hls_to_rgb(_hue(p[0]) % 360 / 360, _num(p[2], 1) if p[2].endswith("%") else float(p[2]) / 100,
                                       _num(p[1], 1) if p[1].endswith("%") else float(p[1]) / 100)
        if fn == "oklch" and len(p) >= 3:
            return _oklch_rgb(_num(p[0], 1), _num(p[1], 0.4), 0.0 if p[2] == "none" else _hue(p[2]))
    except ValueError: return None
    return None

def to_hex(c): return "#" + "".join(f"{round(x * 255):02X}" for x in c)

def parse_px(v):
    """둥글기 값 → px. rem·em은 16px 기준. 알약(9999px·50%)이나 계산식은 None."""
    m = re.fullmatch(rf"\s*({NUM})\s*(px|rem|em)?\s*", str(v).lower())
    if not m: return None
    px = float(m.group(1)) * (16 if m.group(2) in ("rem", "em") else 1)
    return round(px) if 0 <= px < 100 else None

# ---------- 파일 → {이름: 값} ----------
def read_css(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"@media[^{]*prefers-color-scheme\s*:\s*dark[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", text)   # 다크 모드 블록
    flat = {}
    for sel, body in re.findall(r"([^{};]*)\{([^{}]*)\}", text):
        if re.search(r"dark", sel, re.I): continue
        for name, val in re.findall(r"--([\w-]+)\s*:\s*([^;]+)", body):
            flat.setdefault(name.strip(), re.sub(r"\s*!important\s*$", "", val.strip()))   # 처음 나온 값 — 라이트 기본값이 먼저 온다
    return flat

def read_json(text):
    flat = {}
    def walk(node, path):
        if isinstance(node, dict):
            for k in ("$value", "value"):
                if k in node and not isinstance(node[k], (dict, list)): flat[".".join(path)] = node[k]; return
                if k in node and isinstance(node[k], dict) and node[k].get("hex"): flat[".".join(path)] = node[k]["hex"]; return   # DTCG 색 객체
            for k, v in node.items():
                if not str(k).startswith("$"): walk(v, path + [str(k)])
        elif isinstance(node, (str, int, float)) and not isinstance(node, bool) and path: flat[".".join(path)] = node
    try: walk(json.loads(text), [])
    except json.JSONDecodeError as e: raise TokenError(f"JSON을 읽지 못함: {e}")
    return flat

JS_EXT = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".jsx", ".tsx")
JS_TOKEN = re.compile(r"""(?P<kv>(?P<k>[A-Za-z_$][\w$]*|'[^']*'|"[^"]*"|\d+)\s*:\s*(?P<v>\{|'[^']*'|"[^"]*"|`[^`$]*`|-?\d+(?:\.\d+)?))|(?P<open>\{)|(?P<close>\})""")
def read_js(text):
    """테마·설정 파일의 객체 리터럴을 이름 경로로 편다(→ palette.primary.main). 코드는 실행하지 않는다."""
    text = re.sub(r"/\*.*?\*/|(?<![:\w])//[^\n]*", "", text, flags=re.S)
    flat, stack = {}, []
    for m in JS_TOKEN.finditer(text):
        if m.group("open"): stack.append(None)
        elif m.group("close"):
            if stack: stack.pop()
        else:
            k, v = m.group("k").strip("'\""), m.group("v")
            if v == "{": stack.append(k)
            else: flat[".".join([x for x in stack if x] + [k])] = v.strip("'\"`")
    return flat

def read_flat(path):
    p = pathlib.Path(path)
    try: text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e: raise TokenError(f"파일을 읽지 못함: {e}")
    ext = p.suffix.lower()
    if ext == ".json": return read_json(text)
    if ext in JS_EXT: return read_js(text)
    return read_css(text)

# ---------- 이름에서 역할 찾기 ----------
def resolve(flat, v, depth=0):
    """var(--x, 대체값)·{a.b.c} 참조를 따라간다."""
    s = str(v).strip()
    m = re.fullmatch(r"var\(\s*--([\w-]+)\s*(?:,\s*(.+))?\)", s)
    if m and depth < 8: return resolve(flat, flat[m.group(1)], depth + 1) if m.group(1) in flat else (resolve(flat, m.group(2), depth + 1) if m.group(2) else s)
    m = re.fullmatch(r"\{([\w.-]+)\}", s)
    if m and depth < 8:
        return resolve(flat, flat[m.group(1)], depth + 1) if m.group(1) in flat else s
    return s

def parts(name): return [x for x in re.split(r"[-_.]+", re.sub(r"([a-z])([A-Z])", r"\1-\2", name).lower()) if x]
COLOR_NS = {"color", "colors", "palette", "theme", "extend", "tokens", "sys", "ref", "semantic", "global", "base", "core", "tw", "md", "mui", "light", "default"}
NOT_FILL = {"foreground", "fg", "on", "text", "content", "contrast", "contrasttext", "border", "outline", "ring", "bg", "background", "surface",
            "hover", "pressed", "active", "focus", "disabled", "subtle", "muted", "soft", "tint", "dark", "darker", "light", "lighter",
            "alpha", "shadow", "inverse", "container"}
MAIN = {"", "default", "main", "base", "value"}

def pick_brand(flat):
    best = None
    for name, raw in flat.items():
        ps = parts(name)
        for rank, kw in enumerate(("brand", "primary")):
            if kw not in ps: continue
            i = ps.index(kw); pre, suf = ps[:i], ps[i + 1:]
            if any(x not in COLOR_NS for x in pre) or any(x in NOT_FILL for x in suf) or len(suf) > 1: continue
            c = parse_color(resolve(flat, raw))
            if c is None: continue
            s = suf[0] if suf else ""
            step = 0 if s in MAIN else (1 + abs(int(s) - 500) / 1000 if s.isdigit() else 3)
            key = (rank, step, len(pre))
            if best is None or key < best[0]: best = (key, name, c)
            break
    if not best: raise TokenError("브랜드 색 토큰(brand·primary)을 찾지 못함")
    return best[1], best[2]

def pick_radius(flat, css=True):
    """(r_s, r_m, r_l)과 근거 토큰 이름들. 없으면 (None, [])."""
    if css and "radius" in flat and (r := parse_px(resolve(flat, flat["radius"]))) is not None:   # shadcn: sm=-4 · md=-2 · lg=r · xl=+4, 버튼 md·카드 xl
        rm = max(r - 2, 0); return (round(rm / 2), rm, r + 4), ["radius"]
    named = {}
    for name, raw in flat.items():
        ps = parts(name)
        if not any(x in ("radius", "rounded", "radii") for x in ps): continue
        px = parse_px(resolve(flat, raw))
        if px is None: continue
        suf = ps[-1] if ps[-1] not in ("radius", "rounded", "radii") else ""
        named.setdefault(suf, (px, name))
    if not named: return None, []
    rm = next((named[k] for k in ("md", "m", "medium", "", "default", "base", "sm", "s") if k in named), None) or next(iter(named.values()))
    rl = next((named[k] for k in ("lg", "l", "large", "xl") if k in named), rm)
    return (round(rm[0] / 2), rm[0], rl[0]), list(dict.fromkeys(n for _, n in (rm, rl)))

def read_tokens(path):
    flat = read_flat(path)
    if not flat: raise TokenError("토큰을 하나도 찾지 못함(CSS 변수·JSON 토큰·테마 객체)")
    name, c = pick_brand(flat)
    css = pathlib.Path(path).suffix.lower() not in (".json",) + JS_EXT
    radius, rnames = pick_radius(flat, css)
    label = lambda n: "--" + n if css else n
    h, l, s = colorsys.rgb_to_hls(*c)
    return {"brand": to_hex(c), "brand_from": label(name), "radius": list(radius) if radius else None,
            "radius_from": " · ".join(label(n) for n in rnames), "mono": s < .12 or l < .08 or l > .95}

if __name__ == "__main__":
    if len(sys.argv) != 2: print(__doc__.strip().splitlines()[2]); sys.exit(2)
    try: print(json.dumps(read_tokens(sys.argv[1]), ensure_ascii=False))
    except TokenError as e: print(f"토큰 읽기 실패: {e}"); sys.exit(1)
