# SACCO Learning

SACCO Learning is an Odoo 15 add-on for staff training. It provides a public learning home, a learner portal, and a separate operations workspace for Learning Officers and Department Learning Managers.

## What it includes

- Course and lesson creation, publishing, and enrolment
- Individual and department training assignments with optional deadlines
- Learner lesson progress and course completion tracking
- Assessments, question and answer management, attempts, grading, and results
- Certificate eligibility, issue, print, and revocation workflows
- Administrator reports for course progress, department performance, overdue enrolments, and assessment pass rates
- A Tailwind-based learner website and a separate administrator workspace

## Requirements

- Odoo 15.0 with its standard Python dependencies installed
- PostgreSQL, configured for the Odoo instance
- The Odoo `base`, `mail`, `hr`, `website`, and `portal` modules
- Node.js and npm only if you plan to rebuild the Tailwind stylesheet

The add-on's technical name is `learning_app`. Its manifest is `__manifest__.py`.

## Installation

### 1. Place the add-on in an Odoo add-ons directory

For the project layout used during development, the add-on is located at:

```text
/home/small/odoo/learning/learning_app
```

If you use another location, copy or clone the `learning_app` directory into that location. Add its parent directory to the `addons_path` setting in your Odoo configuration file. For example:

```ini
addons_path = /home/small/odoo/odoo/addons,/home/small/odoo/learning
```

Keep any existing add-ons directories in `addons_path` when adding the custom path.

### 2. Install the module in a database

The commands below match the development environment. Replace the database name or paths if yours differ.

```bash
cd /home/small/odoo
source env/bin/activate
python odoo/odoo-bin -c /home/small/.odoorc -d odoo_db -i learning_app --stop-after-init
```

After installation completes, start Odoo normally using your usual service or development command. Open the configured Odoo URL and sign in as an administrator.

### 3. Grant learning access

In Odoo, open the relevant user record and assign the appropriate SACCO Learning group:

- **Learning User** — learner portal access
- **Department Learning Manager** — learning management access scoped by the configured department rules
- **Learning Officer** — organization-wide learning management access

Learners who need enrolment-based features must also have a linked employee record. Assign a user to the Learning User group in addition to an administrator group when that user needs both learner and administrator access; the Officer group implies learner access.

### 4. Rebuild frontend styles when changing Tailwind source

The generated stylesheet `static/src/css/portal.css` is loaded by the module and should be deployed with the add-on. If you edit `static/src/css/tailwind.input.css` or introduce new Tailwind classes, rebuild it from the add-on directory:

```bash
cd /home/small/odoo/learning/learning_app
npm ci
npm run build:css
```

Include the generated `static/src/css/portal.css` when copying updated files to the Odoo add-ons directory.

### 5. Upgrade after deploying changes

After copying updated module files, upgrade the installed module and restart Odoo:

```bash
cd /home/small/odoo
source env/bin/activate
python odoo/odoo-bin -c /home/small/.odoorc -d odoo_db -u learning_app --stop-after-init
```

`-i` installs the module in a database for the first time; `-u` upgrades an already installed module. `--stop-after-init` exits after the operation, so restart your Odoo service afterward.

## Website and workspace URLs

These paths assume the Odoo site is served from the domain root. Use your actual host and port in place of `http://localhost:8080`.

| Page | URL | Access |
| --- | --- | --- |
| Learning home | `/` | Public; signed-in learning users and administrators are redirected to their workspace |
| Course catalogue | `/my/learning/courses` | Signed-in learner |
| My Learning | `/my/learning` | Signed-in learner |
| Course details | `/my/learning/course/<course_id>` | Signed-in learner; enrolment is required for lessons and assessments |
| Lesson viewer | `/my/learning/lesson/<lesson_id>` | Enrolled learner |
| My certificates | `/my/learning/certificates` | Signed-in learner |
| Learner sign-in | `/web/login` | Public |
| Administrator sign-in | `/admin/login` | Public sign-in page; administrator role required after login |
| Administrator command center | `/learning/admin` | Learning Officer or Department Learning Manager |
| Courses and lessons | `/learning/admin/courses` | Learning administrator |
| Training assignments | `/learning/admin/assignments` | Learning administrator |
| Learners and enrolments | `/learning/admin/enrolments` | Learning administrator |
| Assessments | `/learning/admin/assessments` | Learning administrator |
| Question bank | `/learning/admin/questions` | Learning administrator |
| Attempts and results | `/learning/admin/attempts` | Learning administrator |
| Certificates | `/learning/admin/certificates` | Learning administrator |
| Reports and insights | `/learning/admin/reports` | Learning administrator |

Course and lesson routes that contain record IDs are generated by the application; use links in the catalogue and portal rather than guessing IDs.

## Project layout

```text
controllers/       Learner portal and administrator HTTP routes
models/            Courses, lessons, enrolments, assignments, assessments, results
security/          Access groups, model permissions, and record rules
views/             Odoo forms, menus, website pages, and administrator workspace
reports/           Certificate PDF report
data/              Sequences and scheduled actions
static/src/css/    Tailwind source and generated frontend stylesheet
static/src/js/     Dashboard interactions
tests/             Add-on test modules
```

## Notes

- Database and record access is controlled by Odoo groups and record rules. Do not grant administrator groups to learners unless they require those capabilities.
- Keep local configuration, credentials, virtual environments, runtime logs, and generated caches out of version control; the included `.gitignore` covers these files.
- The Odoo test suite is not run as part of installation. Run it separately against a disposable test database when you are ready to validate changes.
