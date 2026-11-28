@echo off
chcp 65001 >nul
set "SRC=%~dp0WIC_2026_Launcher.exe"
set "GR=C:\Games\Rise of Nations"
set "DSK=%USERPROFILE%\Desktop\WIC_2026_Launcher.exe"

echo ============================================
echo   WIC Launcher EXE guncelleme - v2026.21
echo ============================================
echo.

if not exist "%SRC%" (
  echo HATA: WIC_2026_Launcher.exe bu klasorde bulunamadi.
  echo Once ZIP icindekileri bir klasore cikarin.
  pause
  exit /b 1
)

if not exist "%GR%\rise.exe" (
  echo HATA: Oyun klasoru bulunamadi: %GR%
  echo Lutfen rise.exe'nin oldugu klasoru kontrol edin.
  pause
  exit /b 1
)

tasklist /FI "IMAGENAME eq WIC_2026_Launcher.exe" | find /I "WIC_2026_Launcher.exe" >nul
if %errorlevel%==0 (
  echo WIC launcher hala acik. Lutfen once kapatin.
  echo Kapattiktan sonra devam etmek icin bir tusa basin...
  pause
)

copy /Y "%SRC%" "%GR%\WIC_2026_Launcher.exe" >nul
if errorlevel 1 (
  echo HATA: Oyun klasorune kopyalanamadi.
  pause
  exit /b 1
)
echo OK: %GR%\WIC_2026_Launcher.exe

if exist "%DSK%" (
  copy /Y "%SRC%" "%DSK%" >nul
  if errorlevel 1 (
    echo UYARI: Masaustu EXE kopyalanamadi, oyun klasoru guncellendi.
  ) else (
    echo OK: %DSK%
  )
)

echo.
echo Tamamlandi. Launcher'i acip kontrol edebilirsiniz.
echo Surum notlari: kaldirilmis operasyon listesi, 4 fotograflik
echo siralik gecis, %%%%90 UI olcegi ve sinematik intro.
pause
