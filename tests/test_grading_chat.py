"""طالب 5 — الدرجات والشات والإشعارات: grade_label / doctor_grade / can_chat / chat_api / notifications."""
import pytest

import app as appmod


# ---------------------------------------------------------------- الدرجات
@pytest.mark.parametrize("n,label", [(None, "-"), (95, "Excellent"), (90, "Excellent"), (89, "Very good"), (80, "Very good"),
                                     (75, "Good"), (60, "Pass"), (59, "Fail"), (0, "Fail")])
def test_grade_label_boundaries(n, label):
    assert appmod.grade_label(n) == label


def test_grade_is_clamped_to_0_100(approved_project, login, sql):
    d = login("D01")
    d.post(f"/doctor/project/{approved_project}/grade", data={"grade": "250"})
    assert sql("SELECT grade FROM projects WHERE id=?", approved_project)[0]["grade"] == 100
    d.post(f"/doctor/project/{approved_project}/grade", data={"grade": "-5"})
    assert sql("SELECT grade FROM projects WHERE id=?", approved_project)[0]["grade"] == 0


def test_invalid_grade_is_refused(approved_project, login, sql):
    login("D01").post(f"/doctor/project/{approved_project}/grade", data={"grade": "abc"})
    assert sql("SELECT grade FROM projects WHERE id=?", approved_project)[0]["grade"] is None


def test_locking_grade_notifies_team_and_prevents_changes(approved_project, login, sql):
    d = login("D01")
    d.post(f"/doctor/project/{approved_project}/grade", data={"grade": "92", "note": "عمل رائع", "lock": "1"})
    row = sql("SELECT grade, grade_locked, grade_note FROM projects WHERE id=?", approved_project)[0]
    assert row == {"grade": 92, "grade_locked": 1, "grade_note": "عمل رائع"}
    assert any("92/100" in n["text"] for n in sql("SELECT text FROM notifications WHERE user_id='S1001'"))
    d.post(f"/doctor/project/{approved_project}/grade", data={"grade": "10"})
    assert sql("SELECT grade FROM projects WHERE id=?", approved_project)[0]["grade"] == 92


def test_saving_grade_without_lock_does_not_notify(approved_project, login, sql):
    login("D01").post(f"/doctor/project/{approved_project}/grade", data={"grade": "70"})
    assert not any("grade" in n["text"] for n in sql("SELECT text FROM notifications WHERE user_id='S1001'"))


def test_other_doctor_cannot_grade(approved_project, login):
    assert login("D02").post(f"/doctor/project/{approved_project}/grade", data={"grade": "50"}).status_code == 404


# ---------------------------------------------------------------- الشات
def test_can_chat_rules(approved_project, app):
    with app.app_context():
        u = lambda i: appmod.q("SELECT * FROM users WHERE id=?", i, one=True)  # noqa: E731
        ch = f"team:{approved_project}"
        assert appmod.can_chat(u("S1001"), ch) is True
        assert appmod.can_chat(u("S1003"), ch) is False        # مش عضو
        assert appmod.can_chat(u("D01"), ch) is False          # المشرف مبيشوفش نقاش الطلاب
        assert appmod.can_chat(u("S1001"), appmod.dm_channel("S1001", "D01")) is True
        assert appmod.can_chat(u("S1001"), appmod.dm_channel("S1001", "S1002")) is False  # طالب-طالب مش DM
        assert appmod.can_chat(u("S1003"), appmod.dm_channel("S1001", "D01")) is False     # مش طرف
        assert appmod.can_chat(u("S1001"), "whatever:1") is False


def test_dm_channel_is_symmetric():
    assert appmod.dm_channel("S1001", "D01") == appmod.dm_channel("D01", "S1001") == "dm:D01:S1001"


def test_dm_send_receive_and_unread_notification(login, sql):
    ch = appmod.dm_channel("S1001", "D01")
    s, d = login("S1001"), login("D01")
    s.post(f"/api/chat/{ch}", json={"body": "  السلام عليكم  "})
    msgs = d.get(f"/api/chat/{ch}").get_json()
    assert len(msgs) == 1 and msgs[0]["body"] == "السلام عليكم" and msgs[0]["mine"] is False
    assert any("New message" in n["text"] for n in sql("SELECT text FROM notifications WHERE user_id='D01'"))
    assert d.get(f"/api/chat/{ch}?after={msgs[0]['id']}").get_json() == []


def test_empty_message_is_ignored_and_long_message_truncated(login):
    ch = appmod.dm_channel("S1001", "D01")
    s = login("S1001")
    s.post(f"/api/chat/{ch}", json={"body": "   "})
    s.post(f"/api/chat/{ch}", json={"body": "x" * 5000})
    msgs = s.get(f"/api/chat/{ch}").get_json()
    assert len(msgs) == 1 and len(msgs[0]["body"]) == 2000


def test_team_chat_is_private_to_students(approved_project, login):
    ch = f"team:{approved_project}"
    login("S1001").post(f"/api/chat/{ch}", json={"body": "سر الفريق"})
    assert login("S1002").get(f"/api/chat/{ch}").get_json()[0]["body"] == "سر الفريق"
    assert login("D01").get(f"/api/chat/{ch}").status_code == 403
    assert login("S1003").get(f"/api/chat/{ch}").status_code == 403


def test_discussion_page_access(approved_project, login):
    assert login("S1001").get("/discussion").status_code == 200
    assert login("D01").get("/discussion").status_code == 200
    assert login("S1001").get("/discussion?c=dm:D01:S1002").status_code == 403


# ---------------------------------------------------------------- الإشعارات
def test_notifications_page_marks_all_read_and_live_counter(approved_project, login):
    s = login("S1001")
    assert s.get("/api/live").get_json()["unread"] >= 1
    assert s.get("/notifications").status_code == 200
    assert s.get("/api/live").get_json()["unread"] == 0
