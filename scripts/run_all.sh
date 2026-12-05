#!/usr/bin/env bash
python academic_app/app.py &
python lms_app/app.py &
wait