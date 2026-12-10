@echo off
rem LC3X installer for Windows: copies the LC3X folder next to this file into
rem Ableton Live's User Library. Double-click it.
setlocal
set "SRC=%~dp0LC3X"
set "DEST_DIR=%USERPROFILE%\Documents\Ableton\User Library\Remote Scripts"
if not exist "%SRC%\core.py" (
  echo The LC3X folder was not found next to this installer.
  pause
  exit /b 1
)
if not exist "%DEST_DIR%" mkdir "%DEST_DIR%"
if exist "%DEST_DIR%\LC3X" rmdir /s /q "%DEST_DIR%\LC3X"
xcopy "%SRC%" "%DEST_DIR%\LC3X\" /e /i /q /y >nul
echo LC3X installed to: %DEST_DIR%\LC3X
echo Restart Live, then: Options ^> Preferences ^> Link, Tempo ^& MIDI ^> Control Surface = LC3X,
echo Input and Output = "LC3 1 MIDI (Port 2)" (the DAW port, not "LC3 1 MIDI").
echo If Live added the stock Launch_Control_3 surface in another slot, set that slot to None.
pause
