#!/usr/bin/env python3
"""selfcheck.py 날짜 검사 테스트(#47) — 표준 라이브러리만, 네트워크 없음.

python3 selfcheck_test.py
작은 out/ 폴더를 만들어 selfcheck.py를 돌리고, 화면마다 날짜 검사 줄만 본다(최소 폴더라 다른 실패 줄은 무시한다).
하나라도 실패하면 종료코드 1. 확인: 날짜를 칩·세그먼트(칸 안 <span>)·상단 탭으로 고르면 실패 / 기간을 걸러 보는 칩('이번 주'·'3일 뒤'·'월 3회'·'4.5 이상')·
개수 칩('오늘 4'·'내일 2')·날짜 같은 칩 하나는 통과 / 날짜 줄·달력 버튼은 href 없이도 '갈 곳 없는 버튼'이 아니다 / 날짜 줄 15칸은 실패 /
화면 <style>의 7칸 격자에 이어진 날짜 숫자를 그리거나(손으로 그린 달력·날짜 줄) .cal을 다시 그리면 실패, 요일별 막대그래프·달력 부품 옆의 7칸 그래프는 통과
"""
import json, pathlib, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent

def page(body, style=""):
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>t</title>'
            '<link id="tokens" rel="stylesheet" href="../tokens.css"><script src="../palette.js"></script>'
            f'{f"<style>{style}</style>" if style else ""}</head><body><main class="page"><h1 class="title">제목</h1>{body}</main></body></html>')

def chips(*labels):
    return '<div class="chips">' + "".join(f'<button class="chip">{x}</button>' for x in labels) + "</div>"

DATES7 = ('<div class="dates" role="radiogroup" aria-label="날짜">'
          + "".join(f'<button class="date{" is-selected" if d == 4 else ""}" role="radio" aria-checked="{"true" if d == 4 else "false"}">'
                    f'<span class="date-label">{w}</span><span class="date-num">{d}</span></button>' for w, d in zip("월화수목금토일", range(2, 9)))
          + "</div>")
CAL = ('<div class="cal" role="group" aria-label="2026년 11월">' + "".join(f'<span class="cal-dow">{w}</span>' for w in "일월화수목금토")
       + "".join(f'<button class="cal-day{" is-selected" if d == 21 else ""}" aria-pressed="{"true" if d == 21 else "false"}">{d}</button>' for d in range(1, 31))
       + "</div>")

SCREENS = {   # id: (HTML, selfcheck가 이 화면에 낼 날짜 줄에 들어 있어야 할 말 — None이면 날짜 줄이 없어야 한다)
    "weekday-chips": (page(chips("월 2", "화 3", "수 4", "목 5", "일 8 휴무")), "날짜를 칩으로"),
    "day-first-chips": (page(chips("12 월", "13 화", "14 수")), "날짜를 칩으로"),
    "trip-day-chips": (page('<div class="chips" role="tablist"><a class="chip" role="tab" href="trip-day-chips.html">‹ 1일차</a>'
                            '<a class="chip is-selected" role="tab" aria-selected="true" href="trip-day-chips.html">2일차</a></div>'), "날짜를 칩으로"),
    "md-chips": (page(chips("1/14 목", "1/15 금", "11.21(금)")), "날짜를 칩으로"),
    "weekday-seg": (page('<div class="seg" role="radiogroup">' + "".join(f'<button class="seg-item" role="radio" aria-checked="false"><span>{w}</span><span>{d}</span></button>'
                                                                    for w, d in (("월", 9), ("화", 10), ("수", 11))) + "</div>"), "날짜를 세그먼트로"),
    "trip-day-tabs": (page('<nav class="tabs" role="tablist">' + "".join(f'<a class="tabs-item" role="tab" href="trip-day-tabs.html">{n}일차</a>' for n in (1, 2, 3)) + "</nav>"),
                      "날짜를 상단 탭으로"),
    "period-chips": (page(chips("전체 58", "오늘", "이번 주", "주말", "오전 2", "3일 뒤", "월 3회", "4.5 이상", "1.5km", "10월")), None),
    "one-date-chip": (page(chips("전체", "오늘 4", "강사별")), None),
    "count-chips": (page(chips("전체 12", "오늘 4", "내일 2", "이번 주 9")), None),
    "dates-strip": (page(DATES7), None),
    "dates-15": (page('<div class="dates">' + "".join(f'<button class="date"><span class="date-label">-</span><span class="date-num">{d}</span></button>' for d in range(1, 16)) + "</div>"),
                 "날짜 줄 15칸"),
    "calendar": (page(f'<section class="block">{CAL}</section>'), None),
    "bare-date-buttons": (page('<div class="dates"><button class="date"><span class="date-label">월</span><span class="date-num">2</span></button>'
                               '<button class="date"><span class="date-label">화</span><span class="date-num">3</span></button></div>'
                               '<div class="cal"><button class="cal-day">1</button><button class="cal-day">2</button></div>'), None),
    "hand-calendar": (page('<div class="month">' + "".join(f'<div class="month-day">{d}{"<span>모임</span>" if d == 21 else ""}</div>' for d in range(1, 31)) + "</div>",
                           ".month { display: grid; grid-template-columns: repeat(7, 1fr); }"), "7칸 달력"),
    "hand-week": (page('<div class="week">' + "".join(f'<button class="day" data-stay="골랐어요"><b>{w}</b><span>{d}</span></button>' for w, d in zip("일월화수목금토", (29, 30, 31, 1, 2, 3, 4))) + "</div>",
                       ".week { display: grid; grid-template-columns: repeat( 7, 1fr ); }"), "7칸 달력"),   # 달이 바뀌는 주(29~4일)도
    "restyled-cal": (page(f'<section class="block">{CAL}</section>', ".cal { display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; }"), "7칸 달력"),   # v18·v19가 이렇게 그렸다
    "week-chart": (page('<div class="bars">' + "".join(f'<div class="bar"><b>{v}</b><span>{w}</span></div>' for w, v in zip("월화수목금토일", (2, 5, 3, 8, 4, 10, 6))) + "</div>",
                        ".bars { display: grid; grid-template-columns: repeat(7, 1fr); }"), None),
    "cal-and-chart": (page(f'<section class="block">{CAL}</section><div class="bars">' + "".join(f'<div class="bar"><b>{v}회</b><span>{w}</span></div>' for w, v in zip("월화수목금토일", (2, 5, 3, 8, 4, 10, 6))) + "</div>",
                           ".bars { display: grid; grid-template-columns: repeat(7, 1fr); }"), None),
}
DATE_MSG = ("날짜를 ", "날짜 줄 ", "7칸 달력", "누른 뒤 갈 곳 없는")   # 날짜 줄·달력 버튼이 갈 곳 없는 버튼으로 잡히면 안 된다

checks = []
def check(name, ok, got=""):
    checks.append(bool(ok)); print(("✓ " if ok else "✗ ") + name + ("" if ok else f" — {got}"))

def main():
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp)
        (out / "screens").mkdir()
        for sid, (html, _) in SCREENS.items():
            (out / "screens" / f"{sid}.html").write_text(html, encoding="utf-8")
        (out / "screens.json").write_text(json.dumps({"screens": [{"id": sid, "file": f"screens/{sid}.html"} for sid in SCREENS]}, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(HERE / "selfcheck.py"), str(out)], capture_output=True, text=True, encoding="utf-8")
    if "Traceback" in r.stderr:
        check("selfcheck.py가 끝까지 돈다", False, r.stderr.strip().splitlines()[-1]); return
    lines = r.stdout.splitlines()
    for sid, (_, want) in SCREENS.items():
        got = [l for l in lines if l.startswith(f"{sid}.html:") and any(k in l for k in DATE_MSG)]
        if want is None: check(f"{sid}: 날짜 검사 통과", not got, got)
        else: check(f"{sid}: '{want}'", len(got) == 1 and want in got[0], got)

if __name__ == "__main__":
    main()
    print(f"\n{sum(checks)}/{len(checks)}")
    sys.exit(0 if checks and all(checks) else 1)
