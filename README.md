<div align="center">
  <img src="accounts/static/assets/images/naapsetu-readme-lockup.svg" alt="NaapSetu — scissors emblem and title" width="360">
  <p><strong>Custom stitching. Made simple.</strong></p>
  <p>Save your measurements, request a quote and follow your garments from fabric pickup to delivery.</p>
  <p><strong>Python · Django · MySQL · HTML · CSS · JavaScript</strong></p>
</div>

---

## About the project

**NaapSetu** connects customers with tailors for made-to-measure clothing. A customer can request up to ten outfits at once, choose different measurements and styles for each one, and review the full price before accepting. Tailors manage their shop capacity, agree on a delivery date and keep customers informed as work progresses.

## Key features

| Customer | Tailor | Administrator |
| --- | --- | --- |
| Save measurement profiles in centimetres or inches | Set a shop location and active order limit | Review recent registrations and platform totals |
| Save upper garment and trouser preferences | Offer men's tailoring, women's tailoring or both | Search customers, tailors and services |
| Find shops by city, service and fit rating | Review permitted measurements and private images | Filter accounts by access status |
| Choose which shops can see each profile | Price each outfit and add one pickup fee | Check last sign-in and tailor order activity |
| Accept, decline or request a revised quote | Dispatch pickup and confirm fabric receipt | Review outstanding requests and orders |
| Follow milestones and request adjustments | Track overdue orders and manage alterations | Activate or deactivate accounts with a reason |
| Rate the fit after delivery | Review recent feedback and unread activity | Review who changed access, when and why |

## How it works

|  | Step | What happens |
| :---: | --- | --- |
| <img src="docs/icons/store.svg" width="36" alt=""> | **Choose a Tailor** | Search by shop, city or service and check availability. |
| <img src="docs/icons/ruler.svg" width="36" alt=""> | **Share Your Requirements** | Choose measurements and an optional style for each outfit. Add pickup details, an optional reference image and permission to share measurements. |
| <img src="docs/icons/quotation.svg" width="36" alt=""> | **Review the Quotation** | Check stitching prices, pickup fee and delivery date. Accept to create the order, request a revision or decline. |
| <img src="docs/icons/scissors.svg" width="36" alt=""> | **Fabric Pickup & Stitching** | The tailor dispatches pickup and records receipt of the customer's fabric before cutting. |
| <img src="docs/icons/package.svg" width="36" alt=""> | **Track Your Order** | Follow the timeline and open updates from the sidebar. |
| <img src="docs/icons/feedback.svg" width="36" alt=""> | **Alterations & Feedback** | Request an adjustment before the garment is ready. Rate the fit after delivery. |

**Order milestones**

Confirmed → Fabric pickup → Cutting → Stitching → Ready → Delivered

Pickup and receipt are recorded while the order is confirmed. The tailor can deliver a ready order before the agreed date. Updating the Measurement Passport preserves versions attached to earlier outfits and orders. Sharing stays active while an unfinished order needs the profile.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | Django templates, HTML5, CSS3 and JavaScript |
| Backend | Python 3.12 and Django 6.0 |
| Database | MySQL 8.0 with mysqlclient |
| Authentication | Django sessions, CSRF protection and bcrypt compatibility |
| Reference images | Pillow and private filesystem storage |
| Development environment | Ubuntu 24.04 and Django's development server |
| Version control | Git and GitHub |

## Project structure

```text
NaapSetu-Django/
├── accounts/
│   ├── static/assets/       # Styles, scripts, branding and images
│   ├── templates/           # Public pages and role workspaces
│   ├── templatetags/        # Display helpers
│   ├── fixtures/            # Notification view for isolated tests
│   └── *.py                 # Authentication, workflows and tests
├── config/                  # Settings, routes and server entry points
├── database/schema.sql      # Empty MySQL application schema
├── docs/icons/              # Workflow illustrations
├── legacy/                  # Django models for existing MySQL tables
├── storage/request-images/  # Local private files, excluded from Git
├── manage.py
└── requirements.txt
```

## Local installation

### 1. Get the project and configure the database

On Ubuntu 24.04, install Python, MySQL and the build dependencies for mysqlclient.

```bash
sudo apt update
sudo apt install git python3.12-venv python3-dev build-essential pkg-config default-libmysqlclient-dev mysql-server
git clone https://github.com/sana-saqib/NaapSetu-Django.git
cd NaapSetu-Django
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Use a dedicated local database and a MySQL account with privileges limited to it. For a fresh installation, create an empty database with a MySQL administrator.

```sql
CREATE DATABASE naapsetu_django_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

The application account needs access to read and write records, create the notification view and apply Django migrations. Use your own database username and password.

For a new checkout, generate a local signing key once. Keep an existing key if you already have one.

```bash
umask 077
python -c 'import secrets; print("DJANGO_SECRET_KEY=" + secrets.token_urlsafe(64))' >> .env
```

Add these settings to the project-root `.env`. Fill in the two empty values locally. Keep debug mode limited to local development.

```dotenv
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DB_NAME=naapsetu_django_dev
DB_USER=
DB_PASSWORD=
DB_HOST=127.0.0.1
DB_PORT=3306
```

### 2. Initialize a fresh database

**Only for an empty database**, load the application tables and notification view. Replace `YOUR_DB_USER` with the username configured above. The MySQL client prompts for the password.

```bash
mysql -h 127.0.0.1 -P 3306 -u YOUR_DB_USER -p naapsetu_django_dev < database/schema.sql
```

**For an existing development copy**, skip that import. The app expects the tables and columns in [the schema](database/schema.sql), including the `activity_notifications` view. Django maps these tables with `managed = False`.

For either setup, apply Django's migrations for framework tables and check the configuration.

```bash
python manage.py migrate
python manage.py check --database default
```

### 3. Reference image storage

The application creates `storage/request-images/` on the first upload. Give the Django process write access to the project’s storage directory and keep it outside public static file serving. An image can be a JPEG, PNG or WebP up to 5 MB and 5,000 × 5,000 pixels. Only the requesting customer and assigned tailor can open it.

### 4. Run the application

```bash
python manage.py runserver
```

Open [NaapSetu](http://127.0.0.1:8000/). Register as a customer or tailor. To create an administrator, run `python manage.py createsuperuser` and follow the prompts. Sign in through the [login page](http://127.0.0.1:8000/accounts/login/) to reach the [admin workspace](http://127.0.0.1:8000/admin/).

### 5. Optional local test data

The automated suite creates temporary accounts, shops and orders in an in-memory SQLite database. Run it with the virtual environment active.

```bash
python manage.py test --settings=config.test_settings
```

For an interactive demonstration, use separate browser sessions for a customer and a tailor. Create the shop profile and select at least one specialization before searching for the shop.

## Suggested demonstration

1. Save a customer measurement profile and a preferred style.
2. Choose a shop, add two outfits, enter pickup details and confirm sharing.
3. As the tailor, quote each outfit and enter one pickup fee and a delivery date.
4. Request a revision as the customer, then accept the updated quotation.
5. Dispatch pickup, confirm receipt and advance the order to cutting.
6. Request an alteration and follow its progress as the tailor completes it.
7. Mark the order ready and delivered, then submit fit feedback.
8. Review the shop's activity and account access history as an administrator.

## Design and usability

The **Midnight & Brass** theme pairs navy and ivory with gold accents and the Scissors Emblem. The pages share visible keyboard focus, required-field markers, status badges and order timelines. Opening a record clears its unread indicator while keeping any pending action available.

## Scope and future enhancements

Payments are handled offline. Notifications appear inside the application. Future enhancements could include Urdu localization, fitting appointments, online payments and optional email or SMS updates.

---

<div align="center">
  <img src="accounts/static/assets/images/naapsetu-emblem.svg" alt="" width="32" height="32">
  <br>
  <strong>NaapSetu</strong><br>
  <sub>Made-to-measure stitching, thoughtfully managed.</sub>
</div>
