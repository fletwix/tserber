# Telegram Bot Integration for Cerberus

This directory contains the Telegram Bot integration for the Cerberus Chrome Extension security system.

## Overview

The integration allows users to create **Organizations** (groups) via a Telegram Bot. Each organization has a unique **Invite Code**. Users of the Chrome Extension can enter this code to link their extension to the organization.

When the extension detects a threat (e.g., an RKN-blocked site or phishing), it automatically reports the incident to the Organization Owner via the Telegram Bot.

## Features

1.  **Organization Management**:
    *   Create a new group/organization via Telegram.
    *   Get a unique invite code.
    *   View statistics (number of connected users).
    *   Remove users from the group.
2.  **Extension Integration**:
    *   "Organization" card in the extension popup.
    *   Input field to enter the invite code.
    *   Visual indication of connection status.
3.  **Reporting**:
    *   Automatic reporting of "danger" events (RKN, Phishing) to the organization owner.
    *   Reports include the URL and the reason for the alert.

## Technical Details

-   **Backend**: FastAPI (Python). Handles API requests for join validation and reporting.
-   **Bot**: aiogram 3.x (Python). Handles Telegram interactions.
-   **Database**: PostgreSQL (shared between Backend and Bot).
-   **Frontend**: HTML/JS (Chrome Extension). Communicates with Backend API.

## Setup

1.  **Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```
2.  **Configuration**:
    *   Edit `config.py` to set your `BOT_TOKEN` and `DATABASE_URL`.
3.  **Run**:
    *   Backend: `python ../backend/main.py`
    *   Bot: `python bot.py`
