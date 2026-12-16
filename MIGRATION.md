# NaapSetu migration checklist

The Django workspace uses the existing unmanaged tables and the MySQL notification view. No production schema migration is needed for the inspected development copy. The Python dependencies include Django 6.0.11 in the local environment and Pillow for image validation.

| Phase | Status | Implemented scope |
| --- | --- | --- |
| Foundation | Verified | PHP and Django source review, unmanaged mappings, Django 6.0 and MySQL 8.0 compatibility, Karachi local time |
| 1 | Implemented | Landing page, signup, PHP bcrypt login, sessions, disabled accounts and role routing |
| 2 | Implemented | Customer and tailor dashboards, order progress, overdue orders, feedback and unread badges |
| 3 | Implemented | Versioned Measurement Passport, style profiles and sharing permissions |
| 4 | Implemented | Browse Tailors, search and filters, delivered fit ratings and capacity checks |
| 5 | Implemented | Up to ten outfits, consent, private images, pickup details, quotes, revisions, declines and locked acceptance |
| 6 | Implemented | Pickup dispatch, fabric receipt, tracking, order history, saved measurements and delivery |
| 7 | Implemented | Alteration requests and transitions, fit feedback, read receipts and dismissal |
| 7b | Implemented | Shop profile, capacity and tailoring specializations with historical services retained |
| 8 | Implemented | Custom admin overview, directories, service list, account activity, access changes and history |
| 9 | Passed for tested scenarios | Automated tests, development copy reads, isolated MySQL writes, Firefox workflow and visual comparison |

## Running the local checks

Install the packages in requirements.txt in the existing virtual environment. Run these commands from the project root.

```sh
.venv/bin/python manage.py check
.venv/bin/python manage.py test --settings=config.test_settings
```

The test command defaults to config.test_settings unless an environment or command-line override is provided. Its runner creates an in-memory SQLite schema for the legacy tables and loads the notification view definition from accounts/fixtures/activity.sql. That file contains the view only. Keep it aligned with the MySQL view if notification events change.

## Verification on 15 December 2026

- All 18 automated tests passed. They cover authentication and role boundaries, measurements and sharing, preserved versions, private upload access, multi-outfit validation, quotation responses, order transitions, legacy fabric, alterations, feedback, read receipts, shops and admin access.
- A read-only audit of naapsetu_django_dev compared mapped column names, checked the database clock and rendered 43 page and account combinations. Notification writes were suppressed for this audit.
- A separate temporary MySQL 8.0.46 instance ran synthetic requests, revisions, acceptance, delivery, feedback, shop changes and admin changes. Two simultaneous acceptances competed for one remaining slot. Only one order was created. The fixture used the PHP schema plus the users.must_change_password and quotations.tailor_decline_dismissed_at columns present in development. The base PHP schema alone omits those columns.
- Firefox exercised the authenticated Django workflow on an isolated test server, from first-time shop setup through customer feedback and admin deactivation. The forms used real CSRF tokens.
- Firefox compared the visible portions of home, login and registration at window widths of 1280 and 420 pixels against the local PHP site. A separate comparison used matching synthetic data and temporary copies of the original PHP pages for 23 authenticated full-page captures at 1280 pixels. The compared screens matched after correcting time labels and the tailor order filter. These were one-off checks, separate from the automated suite. They do not cover every viewport, browser or record state.

## Operational notes

- New private references go under storage/request-images, outside public static assets. Authorized customers and assigned tailors use /reference-image/ with a request ID. Existing PHP paths are a read-only fallback if the Django process has filesystem access. The development audit found no matching legacy image references, so only synthetic images were tested.
- Revocation checks every outfit in unfinished orders, including secondary profiles. The original PHP check only covered the primary profile.
- The activity_notifications view supplies user_id, section, record_id, event_type and event_id. notification_reads persists individual receipts. Dismissing notices uses the existing quotation and fit-feedback timestamps. Opening a record does not change its workflow status.
- The custom workspace is available at /admin/ and /admin/dashboard/. The former generic Django admin route now opens NaapSetu administration.
- Keep credentials, database backups and private uploads outside Git.

## Submission checks on 17 December 2026

- Django checks and 19 isolated tests passed, including administrator creation and login.
- A new, socket-only MySQL instance loaded database/schema.sql, applied Django migrations and served the admin overview after a successful sign-in. The schema contains application definitions only.
- Read-only checks on the development copy verified the model columns, 43 role-page renders, 19 linked paths and 30 referenced static assets.
- The README uses the original brand artwork and workflow icons. Local signing keys and database settings belong in the ignored .env file.
