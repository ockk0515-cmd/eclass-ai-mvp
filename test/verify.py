#!/usr/bin/env python3
"""
e-Class AI 학습·출결·참여 통합 관리 시제품 — 자동 검증 스크립트
실행: python3 eclass-ai-prototype/test/verify.py

검증 항목
  1) 콘솔 에러 0건 / 외부 네트워크 요청 0건(완전 오프라인)
  2) 탭 전환·과목 선택·캘린더(월간/주간, 날짜 선택, 정보 없음)
  3) 탭1 브리핑: 실제 수업 / 계획서 예정 라벨, 출처, 자료 없음 처리
  4) 탭2 출결: 실시간 재계산, F 기준 경고, 공결 확인 필요, 규정 모호 보류, 중복 방지
  5) localStorage 자동 저장 및 새로고침 유지, 샘플 데이터 복원
  6) 탭3 참여: 가산점 계산, 상한 적용, 대화형 입력, 미확정/공식 분리, 기준 없음
  7) 탭4 검증: TC-01~TC-10 전부 통과
  8) 모바일(390x844) 가로 스크롤 없음
"""
import pathlib
import sys
from playwright.sync_api import sync_playwright, expect

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parent.parent          # eclass-ai-prototype/
URL = (ROOT / "index.html").as_uri()
ENV = {"LD_LIBRARY_PATH": "/workspace/.cache/sysroot/usr/lib/x86_64-linux-gnu"}

results = []
def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS  " if cond else "FAIL  ") + name + (("  — " + str(detail)) if detail else ""))

def main():
    errors, requests = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(env=ENV, args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 950})
        page = ctx.new_page()
        page.on("console", lambda m: errors.append((m.type, m.text)) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(("pageerror", str(e))))
        page.on("request", lambda r: requests.append(r.url))
        page.goto(URL)
        page.wait_for_timeout(400)

        # 1. 기본
        check("페이지 제목", "e-Class AI 학습" in page.title(), page.title())
        banner = page.inner_text(".principle__txt")
        check("고정 원칙 배지 문구", banner == "AI가 계산한 점수는 예상치이며, 교수자가 확정한 공식 점수가 아닙니다.", banner)
        check("고정 배지 sticky", page.evaluate("getComputedStyle(document.querySelector('.sticky')).position") == "sticky")
        check("개인정보 미포함(학번)", page.evaluate("document.body.innerText").find("202201583") == -1)
        check("실제 수강과목명 미포함", not any(n in page.evaluate("document.body.innerText")
              for n in ["인적자원관리", "다국적기업론", "현대헌가리정치", "초급헌가리어"]))

        # 2. 탭 전환
        page.click("#tab-attendance")
        check("탭2 전환", page.is_visible("#panel-attendance") and not page.is_visible("#panel-briefing"))
        check("탭 aria-selected", page.get_attribute("#tab-attendance", "aria-selected") == "true")
        page.click("#tab-briefing")

        # 3. 탭1 브리핑
        txt = page.inner_text("#briefingCard")
        check("브리핑: 실제 수업 라벨", "실제 수업" in txt)
        check("브리핑: 계획서 예정 라벨", "계획서 예정" in txt)
        check("브리핑: 출처(자료명·업로드일)", "12주차 강의자료_글로벌시장진입.pdf" in txt and "2026-12-07" in txt)
        check("브리핑: 발표 일정", "3조 조별 발표" in txt)
        page.select_option("#courseSelect", "soc1102")
        txt = page.inner_text("#briefingCard")
        check("브리핑: 자료 없음 시 요약 미생성", "지난 차시 자료 없음" in txt, txt[:60].replace("\n", " "))
        check("브리핑: 오늘 수업 있음", "오늘 수업" in txt)
        page.select_option("#courseSelect", "sta2103")
        check("브리핑: 오늘 수업 없는 과목 안내", "수업 요일이 아닙니다" in page.inner_text("#briefingCard"))
        page.select_option("#courseSelect", "bus2101")

        # 4. 캘린더
        page.click('[data-action="cal-select"][data-date="2026-12-15"]')
        day = page.inner_text("#dayDetail")
        check("캘린더: 과제 마감·제출상태", "사례분석 리포트" in day and "제출 완료" in day and "2026-12-15 23:59" in day, day[:80].replace("\n", " "))
        check("캘린더: 강의자료 + 업로드일", "13주차 수업 사례 카드.pdf" in day and "업로드 2026-12-14" in day)
        check("캘린더: 수업일 라벨", "수업일" in day)
        page.click('[data-action="cal-select"][data-date="2026-12-11"]')
        check("캘린더: 정보 없음 안내", "정보 없음" in page.inner_text("#dayDetail"))
        page.click('[data-action="cal-view"][data-view="week"]')
        check("캘린더: 주간 보기 7열", page.locator(".cw-col").count() == 7)
        page.click('[data-action="cal-select"][data-date="2026-12-09"]')
        check("캘린더: 주간에서 날짜 선택", "12월 9일(수)" in page.inner_text("#dayDetail"))
        page.click('[data-action="cal-view"][data-view="month"]')

        # 5. 출결
        page.click("#tab-attendance")
        stats = page.inner_text("#attStats")
        check("출결: 예상 감점 6.0", "−6.0" in stats, stats.replace("\n", " ")[:90])
        res_card = page.inner_text("#attResultCard")
        check("출결: F 기준 경고", "한 번 더 결석하면 F 기준 도달" in res_card)
        check("출결: 데이터 기준 시점", "데이터 기준 시점" in res_card and "2026-12-10" in res_card)
        basis = page.inner_text("#attBasisCard")
        check("출결: 계산 근거 단계", "지각 환산" in basis and "환산 결석 수" in basis and "0.33" in basis)

        # 기록 추가 → 즉시 재계산
        page.fill("#attDate", "2026-12-15")
        page.select_option("#attType", "absent")
        page.click("#attSubmit")
        page.wait_for_timeout(150)
        stats = page.inner_text("#attStats")
        check("출결: 기록 추가 시 실시간 재계산(−8.0)", "−8.0" in stats, stats.replace("\n", " ")[:90])
        check("출결: F 기준 도달 표시", "F 기준 도달" in page.inner_text("#attResultCard"))

        # 중복 날짜 방지
        page.fill("#attDate", "2026-12-15")
        page.select_option("#attType", "present")
        page.click("#attSubmit")
        check("출결: 같은 날짜 중복 방지", "이미 출결 기록이 있습니다" in page.inner_text("#attErr"))

        # localStorage 유지
        page.reload()
        page.wait_for_timeout(400)
        page.click("#tab-attendance")
        check("저장: 새로고침 후 유지", "−8.0" in page.inner_text("#attStats"))

        # 삭제 → 원복
        row = page.locator("#attRecordsCard tr", has_text="2026-12-15").first
        row.locator('[data-action="att-del"]').click()
        page.wait_for_timeout(150)
        check("출결: 삭제 시 재계산(−6.0)", "−6.0" in page.inner_text("#attStats"))

        # 공결 미확정 과목
        page.select_option("#courseSelect", "cul2205")
        page.wait_for_timeout(150)
        res_card = page.inner_text("#attResultCard")
        check("출결: 공결 심사 중 '확인 필요'", "공결 처리 여부 확인 필요" in res_card)
        check("출결: 두 경우 병기", page.locator("#attResultCard .scen__card").count() == 2)

        # 규정 모호 과목
        page.select_option("#courseSelect", "soc1102")
        page.wait_for_timeout(150)
        check("출결: 규정 모호 계산 보류", "계산 보류 — 규정 모호" in page.inner_text("#attResultCard"))
        check("출결: 모호 시 숫자 미생성", "−" not in page.inner_text("#attStats").split("참여")[0])
        allrows = page.inner_text("#attAllCard")
        check("전체 과목 요약 존재", "전체 과목 요약" in allrows and "규정 모호" in allrows)

        # 6. 참여
        page.select_option("#courseSelect", "bus2101")
        page.click("#tab-participation")
        check("참여: 예상 가산점 1.5", "+1.5" in page.inner_text("#partStats"))
        check("참여: 미확정 배지", page.locator('#partStats [data-badge="pending"]').count() >= 1)
        page.click('[data-action="quick"][data-kind="question"]')
        page.wait_for_timeout(120)
        page.click('[data-action="quick"][data-kind="question"]')
        page.wait_for_timeout(120)
        score = page.inner_text("#partScoreCard")
        check("참여: 상한 적용 2.0", "+2.0" in score and "상한 적용" in score, score.replace("\n", " ")[:100])

        page.fill("#chatInput", "어제 발표 했어")
        page.press("#chatInput", "Enter")
        page.wait_for_timeout(150)
        chat = page.inner_text("#partQuickCard")
        check("참여: 대화형 입력 저장", "12월 9일" in chat and "발표 1회를 자기 입력 기록으로 저장" in chat, chat[-120:].replace("\n", " "))

        # 기준 없는 과목
        page.select_option("#courseSelect", "soc1102")
        page.wait_for_timeout(150)
        score = page.inner_text("#partScoreCard")
        check("참여: 기준 없음 계산 보류", "예상 가산점을 계산하지 않았습니다" in score)
        check("참여: 자기 입력 기록 유지", "1" in page.inner_text("#partStats"))

        # 공식 인정 기록 분리(읽기 전용)
        page.select_option("#courseSelect", "cul2205")
        page.wait_for_timeout(150)
        off = page.inner_text("#partOfficialCard")
        check("참여: 공식 인정 기록 표시", "조별 발표" in off and "공식" in off)
        check("참여: 공식 기록 읽기 전용(버튼 없음)", page.locator("#partOfficialCard button").count() == 0)
        self_tbl = page.inner_text("#partSelfCard")
        check("참여: 자기 입력은 미확정", "미확정" in self_tbl)

        # 7. 검증 탭
        page.click("#tab-verify")
        page.wait_for_timeout(120)
        tc = page.evaluate("window.__TC_RESULTS__")
        check("TC 10건 실행", len(tc) == 10, [t["id"] for t in tc])
        check("TC 전부 통과", all(t["pass"] for t in tc), [t["id"] for t in tc if not t["pass"]])
        check("TC 표 판정 10개 통과", page.locator("#verifyTestCard .pass").count() == 10)
        check("TC 요약 배지", "전부 통과" in page.inner_text("#testPill"))

        # 8. 콘솔/네트워크
        check("콘솔 에러 0건", len(errors) == 0, errors[:3])
        ext = [u for u in requests if not u.startswith("file://")]
        check("외부 요청 0건(오프라인)", len(ext) == 0, ext[:3])

        # 9. 샘플 복원
        page.on("dialog", lambda d: d.accept())
        page.click("#resetBtn")
        page.wait_for_timeout(300)
        page.click("#tab-attendance")
        check("샘플 복원", "−6.0" in page.inner_text("#attStats"))

        # 10. 모바일
        mob = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True,
                                  device_scale_factor=2)
        mp = mob.new_page()
        mp.goto(URL)
        mp.wait_for_timeout(400)
        sw, iw = mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        check("모바일: 가로 스크롤 없음", sw <= iw + 1, f"scrollWidth={sw}, innerWidth={iw}")
        mp.click("#tab-attendance")
        mp.wait_for_timeout(150)
        check("모바일: 탭2 표시", mp.is_visible("#panel-attendance"))
        msw, miw = mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        check("모바일: 탭2 가로 스크롤 없음", msw <= miw + 1, f"{msw}/{miw}")
        mp.click("#tab-participation")
        mp.wait_for_timeout(150)
        check("모바일: 탭3 표시", mp.is_visible("#panel-participation"))
        m3 = mp.evaluate("document.documentElement.scrollWidth")
        check("모바일: 탭3 가로 스크롤 없음", m3 <= 390 + 1, m3)
        mp.click("#tab-verify")
        mp.wait_for_timeout(150)
        m4 = mp.evaluate("document.documentElement.scrollWidth")
        check("모바일: 탭4 가로 스크롤 없음", m4 <= 390 + 1, m4)
        mp.screenshot(path=str(pathlib.Path("/workspace/.cache/mobile-check.png")), full_page=False)

        browser.close()

    ok = sum(1 for _, c, _ in results if c)
    print("\n=== 결과: %d/%d 통과 ===" % (ok, len(results)))
    fails = [n for n, c, _ in results if not c]
    if fails:
        print("실패:", fails)
    return 0 if ok == len(results) else 1

if __name__ == "__main__":
    sys.exit(main())
