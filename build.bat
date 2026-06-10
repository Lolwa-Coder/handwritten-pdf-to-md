@echo off
REM Build pdf_to_md.exe using PyInstaller
REM Run this from the project root: build.bat

echo Installing / upgrading dependencies...
pip install -r requirements.txt --quiet

echo.
echo Building exe...
pyinstaller pdf_to_md.spec --clean --noconfirm

echo.
if exist dist\pdf_to_md.exe (
    echo Build successful!
    echo Output: dist\pdf_to_md.exe
) else (
    echo Build may have failed — check output above.
)
pause
