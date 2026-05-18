# 🏢 OTDEL: Telegram-based HRM & Task Manager

[![Platform: Telegram](https://img.shields.io/badge/Platform-Telegram-blue.svg)]()
[![Backend: Python](https://img.shields.io/badge/Backend-Python_aiogram-3776AB.svg)]()
[![Database: Google Sheets | PostgreSQL](https://img.shields.io/badge/Database-Google_Sheets_%7C_PostgreSQL-34A853.svg)]()

> **OTDEL HRM** is a specialized Human Resource and Task Management system designed for content agencies, fully integrated into Telegram.

---

## 📑 Table of Contents
1. [💡 The Concept](#-the-concept)
2. [🎯 Target Audience & Goal](#-target-audience--goal)
3. [📊 Marketing Strategy (4 P's)](#-marketing-strategy-4-ps)
4. [⚔️ Competitor Analysis](#️-competitor-analysis)
5. [🛠 Technical Stack](#-technical-stack)

---

## 💡 1. The main idea / the concept
The project is a lightweight, accessible HRM and task distribution system built entirely as a Telegram bot. Instead of forcing employees to learn heavy corporate software, the system meets them where they already communicate. 

It automates the creation of client orders (differentiating between individual and corporate pricing), assigns production tasks to specific staff members (e.g., video editing, scriptwriting), tracks task deadlines, and automatically calculates transparent employee earnings and taxes.

## 🎯 2. Target audience and the goal
**Target Audience:**
* Small to medium content agencies, media production teams, and marketing departments.
* Agency owners and managers who need to oversee distributed teams (managers and creative staff).

**The Goal:**
To eliminate operational chaos in task tracking and salary calculation. The system provides transparency for both management (seeing project progress and generating order templates) and employees (seeing their clear net earnings and active tasks) without leaving their primary messenger.

## 📊 3. 4 P’s of marketing
* **Product:** A Telegram-based SaaS tool providing automated task boards, dynamic financial templates, and HR management features linked to a centralized database.
* **Place:** B2B distribution via Telegram, direct sales to digital agencies, and professional media communities.
* **Price:** Subscription-based SaaS model for external agencies (B2B). (Initially developed as an internal proprietary tool to cut operational costs and save management time).
* **Promotion:** B2B networking and content marketing focused on agency management optimization. Publishing case studies demonstrating time saved on task distribution and automated financial reporting.

## ⚔️ 4. Competitors
| Competitor | Pros | Cons | OTDEL Advantage |
| :--- | :--- | :--- | :--- |
| **Trello / Asana** | Visual boards, huge ecosystem. | Requires installing separate apps, easy for employees to ignore notifications. | **Zero friction.** Everything happens in Telegram, ensuring instant reaction times and seamless onboarding. |
| **WEEEK / Notion** | Powerful and highly customizable. | Steep learning curve; mobile apps can be clunky for fast task updates. | **Dead simple UI.** Employees only see their specific tasks and earnings via intuitive inline bot buttons. |

## 🛠 5. Technical passport of the project
* **Platform:** Telegram Messenger (Bot API).
* **Language & Frameworks:** Python, `aiogram` (for asynchronous bot logic).
* **Databases & Storage:** Google Sheets API (used as an accessible, real-time admin dashboard for logs, tasks, and earnings) with planned architecture for **PostgreSQL** to scale relational data.
* **Environment & Deployment:** Bash scripting for automated log rotation, Git for version control.