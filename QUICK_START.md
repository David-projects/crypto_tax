# Quick Start Guide

## 🚀 Get Started in 3 Steps

### 1. Install Dependencies
```bash
pip install Flask Flask-SQLAlchemy pandas requests python-dateutil
```

### 2. Start the Application
**Option A: Using the batch file (Windows)**
```bash
start.bat
```

**Option B: Direct Python command**
```bash
python app.py
```

### 3. Access the Web Interface
Open your browser and go to: **http://localhost:5000**

## 📁 File Structure
Your project should look like this:
```
crypto_tax/
├── app.py                    # Main application
├── start.bat                 # Windows startup script
├── requirements.txt          # Dependencies
├── imports/
│   ├── bitrue/              # Place Bitrue CSV files here
│   │   ├── 1754085521-48450.csv
│   │   └── ...
│   └── crypto.com/          # Place Crypto.com CSV files here
│       ├── crypto_transactions_record_20250801_201600.csv
│       └── ...
└── templates/
    └── index.html           # Web interface
```

## 🎯 How to Use

1. **Import Data**: Click "Import Data" button to process your CSV files
2. **View Summary**: See total transactions and GBP values by tax year
3. **Filter Data**: Use the filters to view specific years, sources, or coins
4. **Review Transactions**: Browse individual transactions with GBP prices

## 📊 What You'll See

- **Total Transactions**: Number of processed transactions
- **Total GBP Value**: Sum of all GBP amounts
- **Tax Year Breakdown**: Transactions organized by UK tax year
- **Coin Summary**: Breakdown by cryptocurrency
- **Detailed Table**: Individual transactions with dates, amounts, and GBP values

## 🔧 Troubleshooting

**If the app won't start:**
- Make sure Python is installed: `python --version`
- Install dependencies: `pip install Flask Flask-SQLAlchemy pandas requests python-dateutil`

**If import fails:**
- Check CSV files are in correct folders
- Verify CSV column headers match expected format
- Look for error messages in the web interface

**If no GBP prices appear:**
- Some cryptocurrencies may not have historical price data
- The app will still work, just without GBP conversions

## 📞 Support

- Check the main README.md for detailed documentation
- The web interface shows helpful error messages
- All data is stored locally in `crypto_tax.db` 