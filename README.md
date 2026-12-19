# SatyaChain

### A Tamper-Proof Digital Credential Generation and Instant QR Verification Platform

SatyaChain is a web-based digital credential management platform designed to simplify the creation, distribution, and verification of digital certificates.

The platform helps educational institutions, event organizers, and other authorized organizations generate digital certificates and verify their authenticity using unique certificate IDs, cryptographic verification hashes, and QR codes.

SatyaChain aims to reduce manual certificate-processing work and help prevent certificate forgery and unauthorized modification.
## Problem Statement

Many educational institutions, student clubs, and event committees currently create and distribute certificates manually using graphic design tools and static PDF files.

This traditional process can be time-consuming, difficult to manage, and vulnerable to errors, unauthorized modifications, and certificate forgery. Verifying the authenticity of a certificate may also require manual communication with the issuing organization.

SatyaChain addresses these challenges by providing a centralized digital credential platform that automates certificate generation and enables instant verification using QR codes and cryptographic verification hashes.

## Project Objectives

The main objectives of SatyaChain are:

1. To automate the generation of digital certificates.
2. To provide a centralized platform for managing digital credentials.
3. To enable instant certificate verification using QR codes.
4. To protect certificates against unauthorized modifications using cryptographic verification hashes.
5. To provide role-based access for Super Admins, Event Organizers, and Public Verifiers.
6. To support bulk certificate generation through Excel file uploads.
7. To reduce manual work and improve the efficiency of certificate management.
8. To prevent duplicate certificate issuance for the same participant and event.

## Key Features

### 1. Role-Based Access Control
Provides separate dashboards and permissions for Super Admins, Event Organizers, and Public Verifiers.

### 2. Event Management
Allows authorized Event Organizers to create and manage events.

### 3. Digital Certificate Generation
Generates individual digital certificates for participants using saved certificate designs.

### 4. Certificate Design Studio
Allows Event Organizers to customize certificate designs using backgrounds, logos, text styles, and QR code positioning.

### 5. Bulk Certificate Generation
Supports Excel (.xlsx) uploads to process multiple participant records and generate individual certificates in bulk.

### 6. Excel Data Validation
Checks uploaded participant records for missing names, missing email addresses, invalid email formats, and duplicate email addresses.

### 7. PDF Certificate Download
Generates downloadable PDF certificates with unique certificate IDs and QR codes.

### 8. QR Code Verification
Allows users to scan a certificate's QR code and open its online verification page.

### 9. Cryptographic Integrity Verification
Uses SHA-256 verification hashes to detect unauthorized changes to certificate information.

### 10. Duplicate Certificate Prevention
Prevents issuing another certificate for the same participant email and event.

### 11. Bulk Download and Generation Report
Packages generated PDF certificates into a ZIP file and includes a CSV report containing generation results.

## User Roles

SatyaChain follows a three-role access and governance model.

### 1. Super Admin
- Manages the overall platform.
- Reviews and approves Event Organizer registrations.
- Controls organizer access to the platform.
- Oversees the digital credential management process.

### 2. Event Organizer
- Creates and manages events.
- Designs digital certificates using the Certificate Design Studio.
- Issues individual certificates to participants.
- Uploads Excel files for bulk certificate generation.
- Downloads generated certificates as PDF files or ZIP archives.
- Manages certificate generation activities.

### 3. Public Verifier
- Accesses certificate verification functionality.
- Scans certificate QR codes.
- Checks certificate authenticity and integrity.
- Views the verification result without needing to manage or issue certificates.

## Technology Stack

SatyaChain is developed using the following technologies:

| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| Django | Backend web framework |
| Django REST Framework | API development |
| MySQL | Relational database management |
| HTML5 | Web page structure |
| CSS3 | Web page styling |
| JavaScript | Frontend interactivity |
| React.js | Frontend library |
| Bootstrap / Custom CSS | User interface styling |
| ReportLab | PDF certificate generation |
| OpenPyXL | Excel file processing |
| QR Code | Certificate verification |
| SHA-256 | Cryptographic integrity verification |
| Git and GitHub | Version control and source code management |
| Visual Studio Code | Development environment |

### Development Environment

- Operating System: Windows
- Backend: Django
- Database: MySQL 8.0
- Python: Python 3.14
- Node.js: Node.js 24


## System Workflow

SatyaChain follows a structured workflow for digital certificate generation and verification.

### Step 1: User Registration and Login
Users register and log in to the platform according to their assigned roles.

### Step 2: Organizer Approval
The Super Admin reviews Event Organizer registrations and approves or rejects their access.

### Step 3: Event Creation
Approved Event Organizers create events by entering event details such as event name, date, description, and venue.

### Step 4: Certificate Design
Event Organizers use the Certificate Design Studio to configure certificate backgrounds, logos, text styles, and QR code positions.

### Step 5: Participant Data Entry
Organizers can issue certificates individually or upload an Excel file containing multiple participant records.

### Step 6: Data Validation
For bulk uploads, the system checks participant names, email addresses, invalid formats, and duplicate records before generation.

### Step 7: Certificate Generation
SatyaChain generates individual PDF certificates with unique certificate IDs, SHA-256 verification hashes, and QR codes.

### Step 8: Certificate Download
Organizers can download individual certificates or download bulk-generated certificates together in a ZIP archive with a CSV generation report.

### Step 9: Certificate Verification
A recipient or verifier scans the QR code to open the online certificate verification page.

### Step 10: Integrity Checking
The system checks the certificate information against its stored verification hash and displays the verification result.

This workflow helps simplify certificate management and makes digital credential verification faster and more reliable.



## Installation and Setup

Follow these steps to run SatyaChain on your local computer.

### Prerequisites

Install the following software:

- Python 3.14
- MySQL Server 8.0
- Visual Studio Code
- Git
- Node.js 24 (for the separate React frontend)

### 1. Clone the Repository

```bash
git clone https://github.com/habinharis369-spec/SatyaChain.git
cd SatyaChain
```

### 2. Create a Python Virtual Environment

```powershell
py -3.14 -m venv venv
```

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install Python Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the example environment file:

```powershell
Copy-Item config\.env.example config\.env
```

Open `config/.env` and configure:

- `DJANGO_SECRET_KEY`
- `SATYACHAIN_DB_PASSWORD`
- `SATYACHAIN_BASE_URL`
- `SATYACHAIN_ALLOWED_HOSTS`

Use your own secure secret key and MySQL database password.

**Important:** Never upload your private `config/.env` file to GitHub.

### 5. Configure MySQL Database

Create the database and application user if they do not already exist:

```sql
CREATE DATABASE satyachain_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

CREATE USER 'satya_app'@'localhost'
IDENTIFIED BY 'your-strong-password';

GRANT ALL PRIVILEGES ON satyachain_db.*
TO 'satya_app'@'localhost';

FLUSH PRIVILEGES;
```

Ensure the database password in `config/.env` matches the password configured for the MySQL user.

### 6. Apply Database Migrations

```powershell
python manage.py migrate
```

### 7. Run Django System Check

```powershell
python manage.py check
```

### 8. Start the Development Server

```powershell
python manage.py runserver
```

Open the application in your browser:

```text
http://127.0.0.1:8000/
```

### 9. Run the Separate React Frontend (Optional)

Open another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

The React frontend is currently a separate Vite application and is not integrated into the Django template-based page flow.



## Project Structure

```text
SatyaChain/
│
├── accounts/
│   ├── migrations/
│   ├── templates/
│   │   └── accounts/
│   ├── admin.py
│   ├── dashboard_views.py
│   ├── models.py
│   ├── urls.py
│   └── views.py
│
├── config/
│   ├── templates/
│   ├── .env.example
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── frontend/
│   ├── public/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── requirements.txt
├── manage.py
└── README.md
```

## Future Enhancements

The following improvements may be considered for future versions of SatyaChain:

1. Email delivery of generated certificates.
2. Advanced certificate analytics and reporting.
3. Improved certificate template customization.
4. Cloud deployment and online hosting.
5. Enhanced administrative monitoring and audit logs.
6. Integration with institutional student information systems.
7. Additional security and access-control improvements.

## Project Status

SatyaChain is under active development as an MCA academic project.

The current implementation includes role-based dashboards, event management, individual and bulk certificate generation, PDF downloads, QR-based verification, and cryptographic integrity checking.

## Author

**Developed as an MCA Academic Project**

Mahatma Gandhi University

