@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0..\.."
set "FIX=%CD%\format-research"
if not exist "%FIX%\upstream\source" set "FIX=%CD%\..\format-research"
if not exist "%FIX%\upstream\source" (
  echo HATA: format-research klasoru bulunamadi.
  echo Klasoru ZapSnap proje klasorune veya bir ust klasore koyun.
  pause
  exit /b 1
)
where py >nul 2>&1
if not errorlevel 1 (
 py -3 -m scripts.regression.zapsnap_real_fixture_regression --root "%FIX%"
) else (
 python -m scripts.regression.zapsnap_real_fixture_regression --root "%FIX%"
)
set "RESULT=%ERRORLEVEL%"
if %RESULT% neq 0 (echo CIHAZ REGRESYON TESTI BASARISIZ.) else (echo 21 ORNEK DOGRU, YAZMA YAPILMADI.)
pause
exit /b %RESULT%
