# Mishg — ምሽግ

**Private Records. Informed Choices. Access to Support.**

Mishg is a proposed survivor-centred digital platform designed to help university women in Ethiopia access information about gender-based violence (GBV), privately document incidents, preserve evidence, and connect with appropriate support services.

The platform aims to provide a safer first step for women who may face barriers to reporting harassment or violence through traditional institutional channels.

## The Problem

Women experiencing harassment and gender-based violence may face challenges such as:
- Fear of retaliation or exposure when reporting.
- Limited access to reliable support information.
- Having to repeatedly explain their experiences.
- Difficulty preserving records and evidence.
- Limited visibility into the progress of support referrals.

## Our Solution

Mishg aims to provide an independent, accessible, and privacy-conscious platform where users can:

- Access information about harassment, violence, and available support.
- Privately document incidents and preserve evidence.
- Choose whether and when to share their records.
- Receive general guidance through a multilingual AI assistant.
- Find relevant support services and emergency contact information.
- Request confidential contact with trained support personnel.
- Follow the progress of referrals where the service is available.

## Core Features

### 1. AI-Powered Information Assistant
Provides general information and guidance using approved knowledge sources, with a focus on Amharic and English.

### 2. Private Incident Documentation
Allows users to create private records and preserve information for their own reference.

### 3. User-Controlled Disclosure
Users choose whether to move from private documentation to confidential support or a formal complaint process.

### 4. Support Resource Directory
Organizes information about relevant support organizations and services.

### 5. Emergency Information
Provides access to emergency contact information and relevant support resources.

### 6. Privacy and Security
The proposed architecture includes data minimization, encryption, role-based access control, and audit logging.

## Technology Stack

The final technology stack will be documented as implementation is completed.

Current development areas include:

- **Backend:** Python, FastAPI
- **AI:** Retrieval-Augmented Generation (RAG), knowledge retrieval, language handling, AI safety
- **Data:** Structured JSON and CSV resources, validation, triage configuration
- **Frontend:** To be confirmed from the implemented frontend
- **Testing:** Pytest

## Project Structure

```text
mishg/
├── frontend/
├── backend/
├── ai/
├── data/
├── scripts/
├── tests/
├── docs/
├── .env.example
├── .gitignore
└── README.md
```

This is the intended project organization and may evolve during integration.

## Project Goals

- Improve access to reliable support information.
- Give users greater control over their documentation and disclosure choices.
- Reduce unnecessary repetition when accessing support.
- Promote privacy-conscious and accessible digital support.
- Explore responsible AI applications for social impact.

## Development Status

Mishg is under development as a demonstration project. Some features are proposed, mocked up, or planned for later implementation.

## Important Safety and Privacy Notice

Mishg is not an emergency response service, a replacement for professional counselling, legal advice, police services, or the justice system.

The current development and demonstration should use fictional data only. Proposed security and privacy controls must be implemented, independently reviewed, and tested before any real personal information is collected.

Emergency contacts and service-directory entries must be verified before publication.

## Team Contributions

The project is developed collaboratively across frontend development, backend engineering, AI engineering, data management, and cybersecurity.

## License

To be determined by the project team.

---

**Mishg — Protecting privacy, supporting informed choices, and improving access to help.**
