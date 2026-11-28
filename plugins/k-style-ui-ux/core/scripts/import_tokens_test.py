#!/usr/bin/env python3
"""import_tokens.py · palette_pick.py --tokens 테스트(#50) — 표준 라이브러리만, 네트워크 없음.

python3 import_tokens_test.py
하나라도 실패하면 종료코드 1. 확인: shadcn v4(oklch·@theme·.dark)·v3(괄호 없는 HSL) / W3C 토큰 JSON(참조·단계) /
MUI 테마(TS) / Tailwind v3 설정 / 브랜드 위에 얹는 값(foreground·sidebar-primary·button-primary)은 고르지 않음 /
못 읽는 파일 → TokenError / palette_pick --tokens: 기본값 mine·대안 2벌·tokens-mine.css 둥글기, 못 읽으면 라이브러리로 + tokens.error
"""
import json, pathlib, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); from import_tokens import read_tokens, parse_color, to_hex, TokenError   # noqa: E402

FILES = {
    "shadcn-v4.css": """@import "tailwindcss";
@custom-variant dark (&:is(.dark *));
@theme inline {
  --color-primary: var(--primary);
  --color-primary-foreground: var(--primary-foreground);
  --radius-lg: var(--radius);
}
:root {
  --radius: 0.625rem;
  --primary: oklch(0.546 0.245 262.881); /* Tailwind blue-600 */
  --primary-foreground: oklch(0.985 0 0);
  --sidebar-primary: oklch(0.577 0.245 27.325);
}
.dark { --primary: oklch(0.922 0 0); }
""",
    "shadcn-v3.css": """@layer base {
  :root { --background: 0 0% 100%; --primary: 222.2 47.4% 11.2%; --primary-foreground: 210 40% 98%; --radius: 0.5rem; }
  .dark { --primary: 210 40% 98%; }
}
@media (prefers-color-scheme: dark) { :root { --primary: 0 0% 98%; } }
""",
    "tokens.json": json.dumps({
        "color": {"blue": {"500": {"$value": "#3366FF", "$type": "color"}},
                  "brand": {"100": {"$value": "#EEF2FF"}, "600": {"$value": "{color.blue.500}"}, "on": {"$value": "#FFFFFF"}}},
        "button": {"primary": {"$value": "#FF0000"}},
        "border": {"radius": {"sm": {"$value": "4px"}, "md": {"$value": "0.5rem"}, "lg": {"$value": "16px"}, "full": {"$value": "9999px"}}}}),
    "theme.ts": """import { createTheme } from '@mui/material/styles';
// https://mui.com/material-ui/customization/palette/
export const theme = createTheme({
  palette: { primary: { main: '#1976d2', contrastText: "#fff" }, secondary: { main: '#9c27b0' } },
  shape: { borderRadius: 4 },
});
""",
    "tailwind.config.js": "module.exports = { theme: { extend: { colors: { primary: { DEFAULT: 'rgb(255 102 0)', 50: '#fff7ed' } } } } }\n",
    "plain.css": ".btn { color: red; }\n",
    "no-brand.json": json.dumps({"color": {"gray": {"500": "#888888"}}}),
}

checks = []
def check(name, ok, got=""):
    checks.append(bool(ok)); print(("✓ " if ok else "✗ ") + name + ("" if ok else f" — {got}"))

def main():
    check("색 표기: #rgb", to_hex(parse_color("#f60")) == "#FF6600")
    check("색 표기: rgb() 공백·쉼표", to_hex(parse_color("rgb(25, 118, 210)")) == to_hex(parse_color("rgb(25 118 210 / 50%)")) == "#1976D2")
    check("색 표기: hsl()", to_hex(parse_color("hsl(0 100% 50%)")) == "#FF0000")
    check("색 표기: oklch 흰색", to_hex(parse_color("oklch(1 0 0)")) == "#FFFFFF")
    check("색이 아닌 값은 None", parse_color("0.5rem") is None and parse_color("var(--x)") is None)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for n, t in FILES.items(): (td / n).write_text(t, encoding="utf-8")
        r = read_tokens(td / "shadcn-v4.css")
        check("shadcn v4: oklch --primary(라이트), sidebar·.dark 무시", r["brand"] == "#155DFC" and r["brand_from"] == "--primary", r)
        check("shadcn v4: --radius 10px → 버튼 8 · 카드 14 · 배지 4", r["radius"] == [4, 8, 14] and r["radius_from"] == "--radius", r)
        r = read_tokens(td / "shadcn-v3.css")
        check("shadcn v3: 괄호 없는 HSL, 다크 모드 미디어 무시", r["brand"] == "#0F172A" and r["radius"] == [3, 6, 12], r)
        r = read_tokens(td / "tokens.json")
        check("토큰 JSON: 브랜드 단계 중 500에 가까운 것·참조 따라감·on/button 무시", r["brand"] == "#3366FF" and r["brand_from"] == "color.brand.600", r)
        check("토큰 JSON: radius md(rem)·lg, full 무시", r["radius"] == [4, 8, 16], r)
        r = read_tokens(td / "theme.ts")
        check("MUI: palette.primary.main · shape.borderRadius", r["brand"] == "#1976D2" and r["radius"] == [2, 4, 4], r)
        r = read_tokens(td / "tailwind.config.js")
        check("Tailwind v3: colors.primary.DEFAULT, 둥글기 없음", r["brand"] == "#FF6600" and r["radius"] is None, r)
        for n in ("plain.css", "no-brand.json", "missing.css"):
            try: read_tokens(td / n); check(f"{n}: TokenError", False, "예외 없음")
            except TokenError: check(f"{n}: TokenError", True)

        out = td / "out"
        p = subprocess.run([sys.executable, str(HERE / "palette_pick.py"), str(out), "--domain", "여행", "--tags", "따뜻함,신뢰", "--tokens", str(td / "shadcn-v4.css")], capture_output=True, text=True)
        info = json.loads((out / "palettes.json").read_text(encoding="utf-8")) if p.returncode == 0 else {}
        opts = [o["slug"] for o in info.get("options", [])]
        check("palette_pick --tokens: 기본값 mine + 대안 2벌", info.get("default") == "mine" and len(opts) == 3 and opts[0] == "mine", p.stderr or info)
        css = (out / "tokens.css").read_text(encoding="utf-8") if (out / "tokens.css").exists() else ""
        check("palette_pick --tokens: tokens.css가 사용자 브랜드·둥글기", "--brand #155DFC" in css and "--r-m: 8px;" in css and (out / "tokens-mine.css").exists(), css[:200])
        check("palette_pick --tokens: palettes.json에 근거", info.get("tokens", {}).get("brand_from") == "--primary")
        out2 = td / "out2"
        p = subprocess.run([sys.executable, str(HERE / "palette_pick.py"), str(out2), "--domain", "여행", "--tokens", str(td / "plain.css")], capture_output=True, text=True)
        info = json.loads((out2 / "palettes.json").read_text(encoding="utf-8")) if p.returncode == 0 else {}
        check("palette_pick --tokens(못 읽음): 라이브러리 기본값 + tokens.error", info.get("default") not in (None, "mine") and info.get("tokens", {}).get("error"), p.stderr or info)
    print(f"{sum(checks)}/{len(checks)} 통과")
    sys.exit(0 if all(checks) else 1)

if __name__ == "__main__":
    main()
