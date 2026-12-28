# Setup Next.js 14 with App Router
Write-Host "Cleaning old frontend files..." -ForegroundColor Cyan
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\src" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\components" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\pages" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\public" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\package-lock.json" -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\package.json" -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\tsconfig.json" -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\next.config.js" -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\tailwind.config.js" -Force -ErrorAction SilentlyContinue
Remove-Item -Path "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend\vite.config.js" -Force -ErrorAction SilentlyContinue

Write-Host "Creating new Next.js 14 project with App Router..." -ForegroundColor Cyan
cd "C:\Users\ParthGupta\OneDrive\Desktop\Dark-Web\frontend"
npm create next@latest . --yes --typescript --tailwind --app --eslint

Write-Host "Next.js setup complete!" -ForegroundColor Green