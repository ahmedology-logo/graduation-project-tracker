"""طالب 4 — المراحل والتسليم والملفات: student_submit / doctor_review / progress_of / get_file."""
import io

import pytest

import app as appmod


def _first_ms(sql, pid):
    return sql("SELECT id FROM milestones WHERE project_id=? ORDER BY idx", pid)[0]["id"]


def _submit(client, mid, name="report.pdf", note="تسليم"):
    return client.post(f"/student/milestone/{mid}/submit", content_type="multipart/form-data",
                       data={"file": (io.BytesIO(b"%PDF-demo"), name), "note": note})


def test_submit_saves_file_with_random_name_and_marks_submitted(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    _submit(login("S1001"), mid, name="../../evil.pdf")
    ms = sql("SELECT * FROM milestones WHERE id=?", mid)[0]
    assert ms["status"] == "submitted" and ms["round"] == 1
    assert ms["file_label"] == "../../evil.pdf"          # الاسم الأصلي للعرض بس
    assert ".." not in ms["file_name"] and "/" not in ms["file_name"]  # الاسم الفعلي uuid آمن


def test_submit_without_file_is_refused(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    login("S1001").post(f"/student/milestone/{mid}/submit", data={"note": "x"})
    assert sql("SELECT status FROM milestones WHERE id=?", mid)[0]["status"] == "todo"


def test_submit_notifies_supervisor_and_blocks_resubmission_while_pending(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    s = login("S1001")
    _submit(s, mid)
    assert any("New submission" in n["text"] for n in sql("SELECT text FROM notifications WHERE user_id='D01'"))
    _submit(s, mid)
    assert sql("SELECT round FROM milestones WHERE id=?", mid)[0]["round"] == 1


def test_non_member_cannot_submit(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    assert _submit(login("S1003"), mid).status_code == 403


def test_unknown_milestone_is_404(login):
    assert _submit(login("S1001"), 9999).status_code == 404


def test_approve_updates_status_progress_and_notifies_team(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    _submit(login("S1001"), mid)
    login("D01").post(f"/doctor/milestone/{mid}/review", data={"decision": "approve", "feedback": "Excellent"})
    assert sql("SELECT status, feedback FROM milestones WHERE id=?", mid)[0] == {"status": "approved", "feedback": "Excellent"}
    with appmod.app.app_context():
        assert appmod.progress_of(approved_project) == 20          # 1 من 5
    assert any("approved" in n["text"] for n in sql("SELECT text FROM notifications WHERE user_id='S1002'"))


def test_revise_requires_feedback_then_allows_resubmit(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    s, d = login("S1001"), login("D01")
    _submit(s, mid)
    d.post(f"/doctor/milestone/{mid}/review", data={"decision": "revise", "feedback": ""})
    assert sql("SELECT status FROM milestones WHERE id=?", mid)[0]["status"] == "submitted"  # لسه
    d.post(f"/doctor/milestone/{mid}/review", data={"decision": "revise", "feedback": "عدّل الـ ERD"})
    assert sql("SELECT status FROM milestones WHERE id=?", mid)[0]["status"] == "revise"
    _submit(s, mid)
    assert sql("SELECT status, round FROM milestones WHERE id=?", mid)[0] == {"status": "submitted", "round": 2}


def test_other_doctor_cannot_review(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    _submit(login("S1001"), mid)
    assert login("D02").post(f"/doctor/milestone/{mid}/review", data={"decision": "approve"}).status_code == 403


@pytest.mark.parametrize("approved,total,expected", [(0, 0, 0), (0, 5, 0), (1, 3, 33), (2, 3, 67), (5, 5, 100)])
def test_progress_of_rounding(app, sql, approved, total, expected):
    with app.app_context():
        for i in range(total):
            appmod.ex("INSERT INTO milestones(project_id,idx,title,status) VALUES(77,?,?,?)",
                      i, "m", "approved" if i < approved else "todo")
        assert appmod.progress_of(77) == expected


def test_file_download_allowed_for_team_and_supervisor_only(approved_project, login, sql):
    mid = _first_ms(sql, approved_project)
    _submit(login("S1001"), mid)
    name = sql("SELECT file_name FROM milestones WHERE id=?", mid)[0]["file_name"]
    assert login("S1002").get(f"/files/{name}").status_code == 200
    assert login("D01").get(f"/files/{name}").status_code == 200
    assert login("S1003").get(f"/files/{name}").status_code == 403
    assert login("D02").get(f"/files/{name}").status_code == 403
    assert login("S1001").get("/files/nope.pdf").status_code == 404
