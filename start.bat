@echo off

setlocal

set "SCRIPT=%~dp0usage_pill.py"

for %%P in (pythonw.exe python.exe) do (

  where %%P >nul 2>&1 && (

    start "" "%%P" "%SCRIPT%"

    exit /b 0

  )

)

for %%D in ("%LOCALAPPDATA%\Programs\Python\Python313" "%LOCALAPPDATA%\Programs\Python\Python312" "%LOCALAPPDATA%\Programs\Python\Python311") do (

  if exist "%%~D\pythonw.exe" (

    start "" "%%~D\pythonw.exe" "%SCRIPT%"

    exit /b 0

  )

)

echo Python not found. Install Python 3.11+ with tcl/tk.

pause

