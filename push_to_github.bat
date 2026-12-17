@echo off
setlocal enabledelayedexpansion

REM ============================================================================
REM Push latest Hospitality ERP & Website changes to GitHub (triggers GitHub Pages)
REM ============================================================================

set "REPO_URL=https://github.com/maxecoenergytech/hotelserenityvilla.git"

git remote get-url origin >nul 2>&1
if errorlevel 1 (
    echo Adding origin remote: %REPO_URL%
    git remote add origin "%REPO_URL%"
)

echo Staging changes...
git add -A

git diff --cached --quiet
if %errorlevel% equ 0 (
    echo No new local changes to commit.
) else (
    for /f "tokens=1-3 delims=/:. " %%a in ("%DATE% %TIME%") do set "STAMP=%DATE% %TIME%"
    git commit -m "Update Hotel Serenity Villa site and ERP (!STAMP!)"
    if errorlevel 1 (
        echo Commit failed. Check git user.name and user.email config.
        pause
        exit /b 1
    )
)

echo Pushing to GitHub main branch...
git branch -M main
git push -u origin main
if errorlevel 1 (
    echo Push failed. Sign in to GitHub if prompted or check repository permissions.
    pause
    exit /b 1
)

echo.
echo Done! GitHub Actions will now build and deploy your website to GitHub Pages.
pause
