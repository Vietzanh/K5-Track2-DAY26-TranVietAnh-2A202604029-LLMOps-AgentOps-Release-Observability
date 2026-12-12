"""Test B1 tự viết: canary phải giữ nguyên bundle theo session (sticky)."""

from lab.canary import StickyRouter

SESSIONS = [f"TICKET-{i:04d}" for i in range(400)]


def test_ramp_up_never_moves_open_sessions():
    """Tăng 5% -> 25% -> 50%: session đang mở không được đổi cohort.

    Nếu `assign` bốc thăm lại theo tỉ lệ hiện tại ở mỗi lượt, các session có bucket trong [5, 50)
    đang là "stable" sẽ nhảy sang "canary" -> test này fail.
    """
    r = StickyRouter()
    r.set_percent(5)
    first = {s: r.assign(s) for s in SESSIONS}
    assert 0 < sum(c == "canary" for c in first.values()) < len(SESSIONS)  # có cả hai cohort
    for pct in (25, 50):
        r.set_percent(pct)
        for s in SESSIONS:                       # lượt hội thoại tiếp theo của cùng ticket
            assert r.assign(s) == first[s]


def test_new_sessions_follow_current_percent_and_old_ones_stay():
    r = StickyRouter()
    r.set_percent(0)
    assert all(r.assign(s) == "stable" for s in SESSIONS[:100])
    r.set_percent(100)
    assert all(r.assign(s) == "stable" for s in SESSIONS[:100])   # session cũ vẫn stable
    assert all(r.assign(s) == "canary" for s in SESSIONS[100:200])  # session mới theo 100%


def test_abort_drains_canary_and_routes_new_sessions_to_stable():
    r = StickyRouter()
    r.set_percent(50)
    before = {s: r.assign(s) for s in SESSIONS[:200]}
    canary = sorted(s for s, c in before.items() if c == "canary")
    assert canary

    drained = r.abort()
    assert drained == canary                       # đúng danh sách, sắp xếp tăng dần
    assert r.canary_percent == 0 and r.aborted
    for s in SESSIONS[:200]:                       # session đang mở giữ cohort cũ để drain có kiểm soát
        assert r.assign(s) == before[s]
    assert all(r.assign(s) == "stable" for s in SESSIONS[200:])  # session mới về stable
    r.set_percent(50)                              # kể cả khi ai đó lỡ tăng lại tỉ lệ sau abort
    assert r.assign("NEW-AFTER-ABORT") == "stable"


def test_end_session_releases_assignment():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("S1") == "canary"
    r.end_session("S1")
    r.set_percent(0)
    assert r.assign("S1") == "stable"              # ticket mới cùng id được gán lại từ đầu
