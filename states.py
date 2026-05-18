# states.py
from enum import IntEnum
from typing import Dict

class UserState(IntEnum):
    MAIN_MENU = 0
    ORDER_FORM = 1
    ORDER_PROJECT_NAME = 2
    ORDER_SERVICES = 3
    ORDER_CONFIRMATION = 4

    # Add task wizard (admin)
    ADD_TASK_SELECT_EMPLOYEE = 5
    ADD_TASK_TITLE = 6
    ADD_TASK_DESCRIPTION = 7
    ADD_TASK_DEADLINE = 8

# In-memory storage
user_data: Dict[int, dict] = {}

# Services from Google Sheets:
# services_data[id_str] = { "name": str, "price_physical": int|float, "price_legal": int|float }
services_data: Dict[str, dict] = {}