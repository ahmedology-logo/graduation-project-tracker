"""طالب 2 — إنشاء المشروع وتكوين الفريق: student_create_project / student_project / team_of."""
import pytest


def test_create_project_makes_leader_member_and_notifies_supervisor(make_project, sql):
    pid = make_project(leader="S1001", sup="D02", title="نظام حجز")
    assert sql("SELECT status, supervisor_id FROM projects WHERE id=?", pid) == [
        {"status": "pending", "supervisor_id": "D02"}]
    assert sql("SELECT student_id, is_leader FROM members WHERE project_id=?", pid) == [
        {"student_id": "S1001", "is_leader": 1}]
    assert len(sql("SELECT * FROM notifications WHERE user_id='D02'")) == 1


def test_teammates_are_added_and_notified(make_project, sql):
    pid = make_project(mates=["S1002", "S1003"])
    ids = {m["student_id"] for m in sql("SELECT student_id FROM members WHERE project_id=?", pid)}
    assert ids == {"S1001", "S1002", "S1003"}
    assert len(sql("SELECT * FROM notifications WHERE user_id='S1002'")) == 1


def test_missing_title_or_invalid_supervisor_creates_nothing(login, sql):
    c = login("S1001")
    c.post("/student/project", data={"title": "", "supervisor_id": "D01"})
    c.post("/student/project", data={"title": "ok", "supervisor_id": "S1002"})  # طالب مش دكتور
    assert sql("SELECT * FROM projects") == []


def test_cannot_create_second_project_while_one_is_active(make_project, login, sql):
    make_project()
    login("S1001").post("/student/project", data={"title": "تاني", "supervisor_id": "D01"})
    assert len(sql("SELECT * FROM projects")) == 1


def test_student_already_in_a_team_is_not_added_to_another(make_project, sql):
    make_project(leader="S1001", mates=["S1002"])
    pid2 = make_project(leader="S1003", mates=["S1002"])  # S1002 مشغول
    ids = {m["student_id"] for m in sql("SELECT student_id FROM members WHERE project_id=?", pid2)}
    assert ids == {"S1003"}


def test_more_than_five_members_is_rejected(login, sql):
    login("S1001").post("/student/project", data={
        "title": "كبير", "supervisor_id": "D01", "members": ["S1002", "S1003", "S1004", "S1005", "S1006"]})
    assert sql("SELECT * FROM projects") == []


def test_team_form_lists_only_free_students(make_project, login):
    make_project(leader="S1001", mates=["S1002"])
    page = login("S1003").get("/student/team").data.decode()
    assert "S1004" in page and "S1002" not in page


def test_rejected_project_frees_the_team(make_project, login, sql):
    pid = make_project(mates=["S1002"])
    login("D01").post(f"/doctor/request/{pid}", data={"decision": "reject", "reason": "الفكرة مكررة"})
    page = login("S1001").get("/student").data.decode()
    assert "الفكرة مكررة" in page
    assert login("S1001").get("/student/team").status_code == 200  # يقدر يقدّم من جديد


@pytest.mark.xfail(strict=True, reason="BUG: لو القائد كتب ID بتاعه في members بيتسجّل مرتين (بيتصلّح في PR)")
def test_leader_listed_as_mate_is_not_duplicated(make_project, sql):
    pid = make_project(leader="S1001", mates=["S1001", "S1002", "S1002"])
    rows = sql("SELECT student_id FROM members WHERE project_id=?", pid)
    assert len(rows) == len({r["student_id"] for r in rows})
