@echo off
start "Academic Service (5001)" cmd /k "venv\Scripts\activate && python academic_app/app.py"
start "LMS Service (5002)" cmd /k "venv\Scripts\activate && python lms_app/app.py"
echo Da khoi dong Academic (5001) va LMS (5002).