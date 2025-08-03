@echo off
echo Starting Crypto Tax Calculator...
echo.
echo Make sure you have placed your CSV files in the imports folder:
echo - imports/bitrue/ (for Bitrue CSV files)
echo - imports/crypto.com/ (for Crypto.com CSV files)
echo.
echo The web interface will be available at: http://localhost:5000
echo.
echo Press Ctrl+C to stop the application
echo.
python app.py
pause 