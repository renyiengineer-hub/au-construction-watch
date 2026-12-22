@echo off
cd /d "%~dp0"
py -3 scripts\watch.py --area "National model" --download
echo Check report.csv, archive.csv and review.csv in %USERPROFILE%\.au-construction-watch
pause
