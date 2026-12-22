@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m streamlit run streamlit_app.py --server.address=127.0.0.1 --server.port=8509 --server.headless=false --browser.serverAddress=127.0.0.1 --browser.gatherUsageStats=false
if errorlevel 1 pause
