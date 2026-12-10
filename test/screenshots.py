#!/usr/bin/env python3
"""
시제품 스크린샷 생성 — eclass-ai-prototype/screenshots/
  · 01-briefing-calendar.png   탭1 (오늘의 브리핑 + e-Class 캘린더)  데스크톱
  · 02-attendance-participation.png 탭2 (출결 위험·예상 감점 + 참여 예상 가산점 요약) 데스크톱
  · 03-participation.png       탭3 (참여 기록·예상 가산점) 데스크톱
  · 04-verify.png              탭4 (TC 검증) 데스크톱
  · 05-mobile-briefing.png     탭1 모바일(390px)
  · 06-mobile-attendance.png   탭2 모바일(390px)

전체 페이지 캡처 시 position:sticky 요소가 중간에 다시 그려지는 아티팩트를 피하려고
캡처 직전에만 sticky를 static으로 바꿉니다(스크롤 최상단 상태와 동일한 배치).
"""
import pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parent.parent
URL = (ROOT / "index.html").as_uri()
OUT = ROOT / "screenshots"
ENV = {"LD_LIBRARY_PATH": "/workspace/.cache/sysroot/usr/lib/x86_64-linux-gnu"}

UNSTICK = "document.querySelectorAll('.sticky').forEach(e=>e.style.position='static')"


def shoot(page, name, full=True):
    page.evaluate(UNSTICK)
    page.wait_for_timeout(200)
    page.screenshot(path=str(OUT / name), full_page=full)
    page.reload()
    page.wait_for_timeout(350)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(env=ENV, args=["--no-sandbox"])

        ctx = b.new_context(viewport={"width": 1440, "height": 960}, device_scale_factor=2)
        pg = ctx.new_page()
        pg.goto(URL)
        pg.wait_for_timeout(400)
        shoot(pg, "01-briefing-calendar.png")

        pg.click("#tab-attendance")
        pg.wait_for_timeout(250)
        shoot(pg, "02-attendance-participation.png")

        pg.click("#tab-participation")
        pg.wait_for_timeout(250)
        shoot(pg, "03-participation.png")

        pg.click("#tab-verify")
        pg.wait_for_timeout(250)
        shoot(pg, "04-verify.png")
        ctx.close()

        mctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True)
        mp = mctx.new_page()
        mp.goto(URL)
        mp.wait_for_timeout(400)
        mp.screenshot(path=str(OUT / "05-mobile-briefing.png"), full_page=True)
        mp.click("#tab-attendance")
        mp.wait_for_timeout(250)
        mp.evaluate(UNSTICK)
        mp.wait_for_timeout(150)
        mp.screenshot(path=str(OUT / "06-mobile-attendance.png"), full_page=True)
        mctx.close()

        b.close()
    print("saved to", OUT)


if __name__ == "__main__":
    main()
