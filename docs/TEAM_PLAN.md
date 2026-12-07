# خطة Engineering Quality — مشروع تخرُّج (5 طلاب)

## 0) الصورة الكبيرة
الكود كله في `app.py` (Flask + SQLite). قسمناه **5 أجزاء وظيفية**، كل طالب ياخد:
1. جزء كود يشرحه (Q1 + Q2: "ليه مصمم كده؟")
2. ملف test خاص بيه (Q3: "إيه الـ test وبيتشيك على إيه؟")
3. سيناريو/اتنين Gherkin
4. مسؤولية واحدة من بنود الـ Engineering Quality (CI / Docker / Gherkin / Branch protection / Release)

| # | الجزء في الكود | ملف الـ test | Gherkin | مسؤولية الـ Engineering |
|---|---|---|---|---|
| 1 | الدخول والصلاحيات: `login`, `logout`, `login_required`, `home_redirect` | `tests/test_auth.py` | سيناريوهين (login ناجح / ID غلط) | **CI pipeline** (`.github/workflows/ci.yml` + lint + coverage gate) |
| 2 | إنشاء المشروع وتكوين الفريق: `student_create_project`, `student_project`, `team_of` | `tests/test_projects.py` | طلب إشراف | **Docker + deployment** (`Dockerfile`, `docker-compose.yml`) |
| 3 | قرار الدكتور: `doctor_decide`, `PLAN`, dashboards | `tests/test_doctor_requests.py` | قبول الطلب | **Gherkin setup** (`features/` + `test_features.py`) |
| 4 | المراحل والتسليم والملفات: `student_submit`, `doctor_review`, `progress_of`, `get_file` | `tests/test_milestones.py` | اعتماد مرحلة | **Branch protection + PR reviews** (template + إعدادات GitHub) |
| 5 | الدرجات والشات والإشعارات: `doctor_grade`, `grade_label`, `can_chat`, `dm_channel`, `chat_api` | `tests/test_grading_chat.py` | قفل الدرجة | **Release v1.0** (CHANGELOG + tag + GitHub Release) |

---

## 1) شرح كل طالب لجزئه (جاهز للمناقشة)

### طالب 1 — الدخول والصلاحيات
**الكود:** `login_required(role=None)` في `app.py`.
**ليه مصمم كده؟**
- Decorator factory: بدل ما كل route يكرر "هل المستخدم داخل؟ هل دوره صح؟"، السطر الواحد `@login_required("doctor")` بيعمل الاتنين. تغيير قاعدة الأمان بيتم في مكان واحد.
- الـ session بتخزن `uid` بس، والمستخدم بيتحمّل من الداتابيز في كل request، فأي تغيير في الحساب بيظهر فورًا.
- الـ ID بيتعمله `strip().upper()` فـ `d01` و ` D01 ` بيشتغلوا.
**الـ test:** `test_protected_pages_redirect_anonymous_to_login` (parametrized على 5 صفحات: أي زائر غير مسجّل لازم يتحول لـ /login) و `test_student_cannot_open_doctor_area_and_vice_versa` (الطالب مايدخلش صفحات الدكتور والعكس).

### طالب 2 — إنشاء المشروع والفريق
**الكود:** `student_create_project`.
**ليه مصمم كده؟**
- الـ validation الأول (عنوان + مشرف فعلاً دكتور) قبل أي INSERT، فمفيش مشروع نص-مكتمل في الداتابيز.
- فحص "الطالب مشغول؟" بيستثني المشروع اللي لسه متعمل (`p.id != pid`) وبيتجاهل المشاريع المرفوضة، فالفريق المرفوض يقدر يقدّم تاني.
- كل الاستعلامات parameterized (`?`) = حماية من SQL injection.
**الـ test:** `test_student_already_in_a_team_is_not_added_to_another` (طالب في فريق مبيتضافش لفريق تاني) و `test_more_than_five_members_is_rejected`.
**⚠ Bug لقيناه بالـ tests:** لو القائد كتب الـ ID بتاعه (أو ID مكرر) في `members` بيتسجّل مرتين. الـ test `test_leader_listed_as_mate_is_not_duplicated` معلّم `xfail(strict=True)`. **مهمتك:** تصلّح `app.py` في PR (مثلاً `mates = list(dict.fromkeys(m for m in mates if m != g.user["id"]))`) وتشيل علامة `xfail` — لازم تشيلها لأن `strict=True` هيكسر الـ CI لو اتصلّح من غير ما تشيلها. ده مثال ممتاز لـ "bug اتلقى بـ test واتصلّح بـ PR متراجع".

### طالب 3 — قرار الدكتور
**الكود:** `doctor_decide` + الثابت `PLAN`.
**ليه مصمم كده؟**
- أول query فيها `supervisor_id=? AND status='pending'` — ده **authorization + state guard في استعلام واحد**: دكتور تاني أو طلب اتقرر عليه قبل كده بيرجّع 404.
- المراحل مش مكتوبة جوه الـ function، دي قايمة `PLAN` (عنوان + أيام)، فتغيير الخطة = تعديل قايمة مش منطق. تواريخ التسليم بتتحسب من يوم القبول.
- كل أعضاء الفريق بيوصلهم إشعار (الـ loop على `team_of`).
**الـ test:** `test_doctor_cannot_decide_on_another_doctors_request` و `test_request_cannot_be_decided_twice` (يثبتوا الـ guard) + `test_accept_creates_approved_project_and_full_milestone_plan`.

### طالب 4 — المراحل والتسليم
**الكود:** `student_submit` + `doctor_review`.
**ليه مصمم كده؟**
- الملف بيتخزن باسم `uuid4().hex + امتداد` مش باسمه الأصلي: بيمنع تعارض الأسماء و path traversal (`../../x`)، والاسم الأصلي بيتخزن لوحده في `file_label` للعرض.
- State machine واضحة: `todo → submitted → approved | revise → submitted…` و`round` بيزيد كل تسليم. مينفعش تسلّم وانت `submitted` أو `approved`.
- طلب التعديل بيرفض لو الدكتور ماكتبش سبب (feedback إجباري).
- `get_file` بتتأكد إن الطالب عضو أو الدكتور مشرف قبل التحميل.
**الـ test:** `test_submit_saves_file_with_random_name_and_marks_submitted` (يرفع `../../evil.pdf` ويتأكد إن الاسم الفعلي آمن) و `test_file_download_allowed_for_team_and_supervisor_only` و `test_progress_of_rounding` (parametrized).

### طالب 5 — الدرجات والشات
**الكود:** `can_chat` + `dm_channel` (وبعدها `doctor_grade`).
**ليه مصمم كده؟**
- اسم القناة نفسه بيشفّر الصلاحية: `team:<project_id>` و `dm:<id1>:<id2>`. الـ IDs بتتعمل لها `sorted` فالطالب والدكتور بيوصلوا لنفس القناة من الجهتين.
- دالة واحدة `can_chat` بتستخدمها صفحة الشات وكمان الـ API، فمفيش طريق جانبي يتخطى الفحص. القاعدة: نقاش الفريق للطلاب بس (حتى المشرف مايشوفوش) و DM لازم بين طالب ودكتور.
- في `doctor_grade`: الدرجة بتتقص بين 0–100 (`max(0, min(100, …))`) والـ lock بيمنع التعديل بعد الاعتماد.
**الـ test:** `test_can_chat_rules` (كل حالات المسموح/الممنوع في test واحد) و `test_team_chat_is_private_to_students` و `test_locking_grade_notifies_team_and_prevents_changes`.

---

## 2) إزاي نشتغل على Git (عشان مفيش conflicts)
- كل طالب بيشتغل في فرع: `feature/<اسمك>-<الموضوع>` وبيفتح PR على `main`. **ممنوع push مباشر على main** (بعد تفعيل الحماية).
- كل واحد بيعدّل ملف test بتاعه بس، فمفيش conflicts. الملفات المشتركة وصاحبها:
  - `tests/conftest.py` → طالب 1 (الباقي بيستخدموا الـ fixtures: `client`, `login`, `sql`, `make_project`, `approved_project`)
  - `tests/features/graduation.feature` و `test_features.py` → طالب 3 (الباقي بيضيفوا سيناريوهاتهم في الجزء المعلّم باسمهم)
  - `app.py` → للـ bug fixes بس، وكل fix بـ PR فيه test.
- **ترتيب البداية:**
  1. طالب 1 يعمل repo ويرفع الـ kit ده على `main` (commit أول) → الـ CI يشتغل أول مرة.
  2. طالب 4 يفعّل Branch protection (الخطوات تحت).
  3. كل واحد يفتح PR بـ test بتاعه + أي bug fix، والتاني يراجعه (راجع بالدور: 1→2→3→4→5→1).

## 3) خطوات كل مسؤولية

### CI (طالب 1) — `.github/workflows/ci.yml`
3 jobs: `lint` (ruff) → `test` (pytest + `--cov`، بيفشل لو التغطية أقل من 80% عن طريق `fail_under = 80` في `pyproject.toml`) → `docker` (build + smoke test). شغّله محليًا قبل الـ push:
```
pip install -r requirements-dev.txt
ruff check .
pytest --cov
```
في الـ demo: وريهم الـ badge الأخضر وجرّب تكسر test عشان يشوفوا الـ pipeline بيحمّر.

### Docker (طالب 2)
```
docker compose up --build        # http://localhost:8000
```
- Gunicorn بدل `app.run(debug=True)` (الـ debug مش آمن على سيرفر).
- الداتابيز والملفات في volume `/data` عشان ماتضيعش لما الـ container يتعمله restart.
- **Deployment:** ارفعه على Render / Railway / أي VPS كـ Docker service، وحط `SECRET_KEY` كـ environment variable. اكتب الرابط في README. (⚠ SQLite محتاج persistent disk على الخدمة اللي تختاروها.)

### Gherkin (طالب 3)
فيه 6 سيناريوهات جاهزة في `tests/features/graduation.feature` (المطلوب 5+). بتتشغل مع `pytest` العادي عن طريق `pytest-bdd` فهي جزء من الـ CI والـ coverage.

### Branch protection (طالب 4)
GitHub → Settings → Branches → Add rule على `main`:
- ✅ Require a pull request before merging → Required approvals = **1**
- ✅ Require status checks to pass → اختار `lint` و `test` و `docker` (بيظهروا بعد أول تشغيل للـ CI)
- ✅ Require branches to be up to date
- ✅ Do not allow bypassing the above settings
خد screenshot للإعدادات وscreenshot لـ PR فيه review و approve — هتحتاجهم في التقييم.

### Release v1.0 (طالب 5)
بعد ما كل الـ PRs تتدمج و CI أخضر على main:
```
git checkout main && git pull
git tag -a v1.0 -m "Takharruj v1.0"
git push origin v1.0
```
وبعدها GitHub → Releases → Draft a new release → اختار tag `v1.0` → Generate release notes.

## 4) تعديلات اتعملت على `app.py` (علشان يتختبر ويتنشر)
1. `DB_PATH` و`UPLOADS` بقوا بيتقروا من متغيرات بيئة `TAKHARRUJ_DB` / `TAKHARRUJ_UPLOADS` (الافتراضي نفس القديم) → الـ tests بتستخدم داتابيز مؤقتة، والـ Docker بيستخدم volume.
2. `debug=True` بقى `FLASK_DEBUG=1` بس (كان دايمًا شغال مع `host=0.0.0.0`).
3. اتشال سطر ميت `last = q(...)` كان بيكسر الـ lint (بيعمل query ومحدش بيستخدم نتيجتها).

## 5) ملاحظات إضافية للمناقشة (مش مطلوب تصلّحوها)
- `doctor_grade` مبتتأكدش إن المشروع `approved` (ممكن تدّي درجة لمشروع لسه pending).
- الدخول بالـ ID بس وبدون CSRF token — مقبول كـ demo لكن اذكروه كـ "known limitation".
- `SECRET_KEY` الافتراضي ثابت؛ في الإنتاج لازم يتحط من environment.
