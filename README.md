# ROVEXA – Road Issue Reporting and Monitoring System

### See It. Report It. Fix It.

ROVEXA is a web-based road issue reporting and monitoring platform designed to help citizens report potholes, road cracks and damaged road surfaces. It connects citizens and administrators through a common platform for complaint submission, tracking, monitoring and repair verification.

## About the Project

Damaged roads create safety risks and inconvenience for the public. Reporting these problems and tracking their resolution can be difficult.

ROVEXA aims to simplify this process by providing an accessible digital platform where citizens can report road issues with photographs and location details, while administrators can manage complaints and monitor their progress.

## Key Features

- **Citizen Registration & Login:** Secure user authentication.
- **Road Issue Reporting:** Submit complaints with images, descriptions and location details.
- **GPS & Map Integration:** Identify road issue locations using maps and GPS.
- **AI-Assisted Detection:** YOLO-based road damage detection integration for identifying possible potholes and cracks.
- **Category & Severity Suggestions:** Preliminary suggestions with options for users to confirm or correct them.
- **Duplicate Complaint Detection:** Identify potentially similar complaints based on location and issue category.
- **Community Support:** Citizens can support existing complaints.
- **Complaint Tracking:** Track complaint progress through different statuses.
- **Admin Dashboard:** Manage complaints, users and repair updates.
- **Repair Verification:** Citizens can confirm repairs or report unresolved issues.
- **Analytics & Reports:** Visualize complaint information and export reports.
- **Notifications:** Receive in-app updates about complaint progress.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | SQLite, SQLAlchemy |
| AI / Object Detection | YOLO, Ultralytics |
| Image Processing | Pillow |
| Maps | Leaflet, OpenStreetMap |
| Data Visualization | Chart.js |
| Version Control | Git, GitHub |

## System Workflow

1. Citizens register and log in.
2. They submit road issues with photographs and location details.
3. The system validates and stores the complaint.
4. AI-assisted analysis can suggest possible damage categories when a suitable trained model is configured.
5. Administrators review complaints and update their status.
6. Citizens track progress and verify completed repairs.
7. Administrators monitor complaints through dashboards and analytics.

## Installation and Setup

### Prerequisites
- Python 3.10–3.12
- Visual Studio Code
- Git

### Steps

**1. Clone the repository**

```bash
git clone https://github.com/YOUR_USERNAME/ROVEXA.git
```

**2. Open the project folder**

```bash
cd ROVEXA
```

**3. Create a virtual environment**

```bash
python -m venv venv
```

**4. Activate the environment**

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

**5. Install dependencies**

```bash
python -m pip install --upgrade
