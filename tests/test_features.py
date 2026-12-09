"""ربط سيناريوهات Gherkin (graduation.feature) بالكود. تشغيل: pytest tests/test_features.py"""
import io

from pytest_bdd import given, parsers, scenarios, then, when

import app as appmod

scenarios("features/graduation.feature")


@given("I am not logged in", target_fixture="ctx")
def _anon(client):
    return {"c": client, "resp": None}


@given(parsers.parse('I am logged in as "{uid}"'), target_fixture="ctx")
def _logged(login, uid):
    return {"c": login(uid), "resp": None}


@given(parsers.parse('a pending project with "{a}" and "{b}" supervised by "{doc}"'), target_fixture="ctx")
def _pending(make_project, login, a, b, doc):
    return {"pid": make_project(leader=a, sup=doc, mates=[b]), "login": login}


@given(parsers.parse('an approved project with "{a}" and "{b}" supervised by "{doc}"'), target_fixture="ctx")
def _approved(make_project, login, a, b, doc):
    pid = make_project(leader=a, sup=doc, mates=[b])
    login(doc).post(f"/doctor/request/{pid}", data={"decision": "accept"})
    return {"pid": pid, "login": login}


# ---------------------------------------------------------------- When
@when(parsers.parse('I log in as "{uid}"'))
def _do_login(ctx, uid):
    ctx["resp"] = ctx["c"].post("/login", data={"identify": uid}, follow_redirects=True)


@when(parsers.parse('I request supervision from "{doc}" with teammate "{mate}" for project "{title}"'))
def _request(ctx, doc, mate, title):
    ctx["c"].post("/student/project", data={"title": title, "supervisor_id": doc, "members": [mate]})


@when(parsers.parse('"{doc}" accepts the request'))
def _accept(ctx, doc):
    ctx["login"](doc).post(f"/doctor/request/{ctx['pid']}", data={"decision": "accept"})


@when(parsers.parse('"{sid}" submits the first milestone'))
def _submit(ctx, sid, sql):
    mid = sql("SELECT id FROM milestones WHERE project_id=? ORDER BY idx", ctx["pid"])[0]["id"]
    ctx["mid"] = mid
    ctx["login"](sid).post(f"/student/milestone/{mid}/submit", content_type="multipart/form-data",
                           data={"file": (io.BytesIO(b"x"), "a.pdf")})


@when(parsers.parse('"{doc}" approves the first milestone'))
def _approve(ctx, doc):
    ctx["login"](doc).post(f"/doctor/milestone/{ctx['mid']}/review", data={"decision": "approve"})


@when(parsers.parse('"{doc}" grades the project {n:d} and locks it'))
def _grade(ctx, doc, n):
    ctx["login"](doc).post(f"/doctor/project/{ctx['pid']}/grade", data={"grade": str(n), "lock": "1"})


# ---------------------------------------------------------------- Then
@then("I land on the student dashboard")
def _dash(ctx):
    assert ctx["resp"].request.path == "/student"


@then("I see a login error")
def _err(ctx):
    assert "not registered".encode() in ctx["resp"].data


@then(parsers.parse('the project "{title}" is pending'))
def _is_pending(sql, title):
    assert sql("SELECT status FROM projects WHERE title=?", title)[0]["status"] == "pending"


@then(parsers.parse('"{uid}" has a new notification'))
def _has_notif(sql, uid):
    assert sql("SELECT * FROM notifications WHERE user_id=?", uid)


@then("the project is approved")
def _approved_then(ctx, sql):
    assert sql("SELECT status FROM projects WHERE id=?", ctx["pid"])[0]["status"] == "approved"


@then(parsers.parse("it has {n:d} milestones"))
def _n_ms(ctx, sql, n):
    assert len(sql("SELECT * FROM milestones WHERE project_id=?", ctx["pid"])) == n


@then(parsers.parse("the project progress is {n:d} percent"))
def _progress(ctx, app, n):
    with app.app_context():
        assert appmod.progress_of(ctx["pid"]) == n


@then(parsers.parse("the project grade is {n:d} and locked"))
def _graded(ctx, sql, n):
    assert sql("SELECT grade, grade_locked FROM projects WHERE id=?", ctx["pid"])[0] == {"grade": n, "grade_locked": 1}


@then(parsers.parse('"{uid}" has a notification mentioning "{text}"'))
def _notif_text(sql, uid, text):
    assert any(text in n["text"] for n in sql("SELECT text FROM notifications WHERE user_id=?", uid))
