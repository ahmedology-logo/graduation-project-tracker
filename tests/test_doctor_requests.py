"""طالب 3 — قرار الدكتور على طلب الإشراف: doctor_decide / PLAN / dashboard."""
from app import PLAN


def test_accept_creates_approved_project_and_full_milestone_plan(make_project, login, sql):
    pid = make_project(mates=["s1001"])
    r = login("D01").post(f"/doctor/request/{pid}", data={"decision": "accept"})
    assert r.status_code == 302
    assert sql("SELECT status FROM projects WHERE id=?", pid)[0]["status"] == "approved"
    ms = sql("SELECT idx, title, status FROM milestones WHERE project_id=? ORDER BY idx", pid)
    assert [m["title"] for m in ms] == [t for t, _ in PLAN]
    assert {m["status"] for m in ms} == {"todo"}


def test_accept_notifies_every_team_member(make_project, login, sql):
    pid = make_project(mates=["S1002", "S1003"])
    login("D01").post(f"/doctor/request/{pid}", data={"decision": "accept"})
    for sid in ("S1001", "S1002", "S1003"):
        assert any("will supervise" in n["text"] for n in sql("SELECT text FROM notifications WHERE user_id=?", sid))


def test_reject_stores_reason_and_creates_no_milestones(make_project, login, sql):
    pid = make_project()
    login("D01").post(f"/doctor/request/{pid}", data={"decision": "reject", "reason": "خارج التخصص"})
    row = sql("SELECT status, reject_reason FROM projects WHERE id=?", pid)[0]
    assert row == {"status": "rejected", "reject_reason": "خارج التخصص"}
    assert sql("SELECT * FROM milestones") == []


def test_doctor_cannot_decide_on_another_doctors_request(make_project, login, sql):
    pid = make_project(sup="D01")
    assert login("D02").post(f"/doctor/request/{pid}", data={"decision": "accept"}).status_code == 404
    assert sql("SELECT status FROM projects WHERE id=?", pid)[0]["status"] == "pending"


def test_request_cannot_be_decided_twice(make_project, login, sql):
    pid = make_project()
    d = login("D01")
    d.post(f"/doctor/request/{pid}", data={"decision": "accept"})
    assert d.post(f"/doctor/request/{pid}", data={"decision": "reject"}).status_code == 404
    assert len(sql("SELECT * FROM milestones")) == len(PLAN)


def test_student_cannot_call_doctor_endpoint(make_project, login):
    pid = make_project()
    r = login("S1001").post(f"/doctor/request/{pid}", data={"decision": "accept"})
    assert r.status_code == 302 and "/doctor/request" not in r.headers["Location"]


def test_dashboard_and_requests_pages_show_pending_project(make_project, login):
    make_project(title="مشروع معلّق")
    d = login("D01")
    assert "مشروع معلّق" in d.get("/doctor/requests").data.decode()
    assert "مشروع معلّق" in d.get("/doctor").data.decode()
    assert "مشروع معلّق" not in login("D02").get("/doctor/requests").data.decode()


def test_student_dashboard_shows_project_after_accept(approved_project, login):
    page = login("S1002").get("/student")
    assert page.status_code == 200 and "مشروع تجريبي" in page.data.decode()
