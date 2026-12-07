"""إعداد مشترك للاختبارات: داتابيز مؤقتة جديدة لكل اختبار + helpers للدخول."""
import os
import tempfile

# لازم يتحدد قبل ما نعمل import لـ app (لأن app بيقرأ المسارات وقت الاستيراد)
_TMP = tempfile.mkdtemp(prefix="takharruj-test-")
os.environ["TAKHARRUJ_DB"] = os.path.join(_TMP, "test.db")
os.environ["TAKHARRUJ_UPLOADS"] = os.path.join(_TMP, "uploads")
os.makedirs(os.environ["TAKHARRUJ_UPLOADS"], exist_ok=True)

import pytest  # noqa: E402

import app as appmod  # noqa: E402


@pytest.fixture()
def app():
    """تطبيق بداتابيز فاضية (فيها الحسابات الافتراضية بس) لكل اختبار."""
    if os.path.exists(appmod.DB_PATH):
        os.remove(appmod.DB_PATH)
    appmod.init_db()
    appmod.app.config.update(TESTING=True)
    return appmod.app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def login(app):
    """login(uid) -> client مسجّل دخول بالـ ID ده."""
    def _login(uid):
        c = app.test_client()
        c.post("/login", data={"identify": uid})
        return c
    return _login


@pytest.fixture()
def sql(app):
    """تنفيذ استعلام مباشر على الداتابيز للتحقق من الحالة."""
    def _sql(query, *args):
        with app.app_context():
            return [dict(r) for r in appmod.q(query, *args)]
    return _sql


@pytest.fixture()
def make_project(app, login):
    """ينشئ مشروع (pending) من طالب لدكتور، ويرجّع id المشروع."""
    def _make(leader="S1001", sup="D01", mates=(), title="مشروع تجريبي"):
        login(leader).post("/student/project", data={
            "title": title, "description": "وصف", "supervisor_id": sup, "members": list(mates)})
        with app.app_context():
            return appmod.q("SELECT id FROM projects ORDER BY id DESC LIMIT 1", one=True)["id"]
    return _make


@pytest.fixture()
def approved_project(make_project, login):
    """مشروع S1001+S1002 مع D01 اتقبل وليه 5 مراحل."""
    pid = make_project(mates=["S1002"])
    login("D01").post(f"/doctor/request/{pid}", data={"decision": "accept"})
    return pid
