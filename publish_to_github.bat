@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
where git >nul 2>nul
if errorlevel 1 (
  echo Git is not installed. Install Git for Windows first: https://git-scm.com/download/win
  pause
  exit /b 1
)
set /p REPO_URL=Paste your empty GitHub repository URL (HTTPS or SSH): 
if "%REPO_URL%"=="" (
  echo Repository URL is required.
  pause
  exit /b 1
)
if not exist .git git init
 git branch -M main
 git add .
 git commit -m "Release Windows Super Control Center v3"
if errorlevel 1 (
  echo Commit failed. Check Git user.name and user.email, then retry.
  pause
  exit /b 1
)
git remote get-url origin >nul 2>nul
if errorlevel 1 (
  git remote add origin "%REPO_URL%"
) else (
  git remote set-url origin "%REPO_URL%"
)
git push -u origin main
if errorlevel 1 (
  echo Push failed. Check repository URL and sign in to GitHub through Git Credential Manager.
  pause
  exit /b 1
)
echo Published successfully.
pause
