# Crypto Tax Calculator

A web-based cryptocurrency tax calculation tool designed for UK tax purposes. This application helps you calculate your cryptocurrency tax obligations by importing transaction data from Bitrue and Crypto.com exchanges.

## Features

- **Multi-Exchange Support**: Import data from Bitrue and Crypto.com
- **UK Tax Year Calculation**: Automatically categorizes transactions by UK tax year (April 6 - April 5)
- **GBP Price Integration**: Fetches historical GBP prices using CoinGecko API
- **Comprehensive Reporting**: View transactions, summaries, and tax year breakdowns
- **Modern Web Interface**: Beautiful, responsive design with real-time filtering

## Setup Instructions

### Prerequisites

- Python 3.8 or higher
- pip (Python package installer)

### Installation

1. **Clone or download the project files**

2. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Prepare your CSV files**:
   - Place Bitrue CSV files in the `imports/bitrue/` folder
   - Place Crypto.com CSV files in the `imports/crypto.com/` folder

4. **Run the application**:
   ```bash
   python app.py
   ```

5. **Access the web interface**:
   - Open your browser and go to `http://localhost:5000`

## File Structure

```
crypto_tax/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── templates/
│   └── index.html        # Web interface
├── imports/
│   ├── bitrue/           # Place Bitrue CSV files here
│   └── crypto.com/       # Place Crypto.com CSV files here
└── crypto_tax.db         # SQLite database (created automatically)
```

## Supported CSV Formats

### Bitrue Format
Expected columns:
- `Date(UTC)`: Transaction date (e.g., "01/01/2025 18:04")
- `Account`: Account type
- `Operation`: Transaction type
- `Coin`: Cryptocurrency symbol
- `Change`: Amount (positive for credits, negative for debits)

### Crypto.com Format
Expected columns:
- `Timestamp (UTC)`: Transaction timestamp
- `Transaction Description`: Description of the transaction
- `Currency`: Cryptocurrency symbol
- `Amount`: Transaction amount
- `Native Currency`: Usually GBP
- `Native Amount`: GBP equivalent amount
- `Transaction Kind`: Type of transaction

## Usage

1. **Import Data**: Click the "Import Data" button to process all CSV files in the imports folders
2. **Filter Transactions**: Use the filters to view specific tax years, sources, or coins
3. **View Summary**: See total transactions, GBP values, and breakdown by coin
4. **Review Details**: Browse individual transactions with GBP prices and amounts

## Tax Year Calculation

The application automatically calculates UK tax years:
- Tax year 2024/25: April 6, 2024 - April 5, 2025
- Tax year 2025/26: April 6, 2025 - April 5, 2026
- And so on...

## GBP Price Integration

The application fetches historical GBP prices using the CoinGecko API for:
- Accurate tax calculations
- Real-time price data
- Support for major cryptocurrencies

## API Endpoints

- `GET /` - Main web interface
- `POST /api/import-data` - Import CSV data
- `GET /api/transactions` - Get transactions with optional filtering
- `GET /api/summary` - Get tax summary by year
- `GET /api/tax-years` - Get available tax years
- `GET /api/coins` - Get available coins

## Database Schema

The SQLite database contains a single `Transaction` table with fields:
- `id`: Primary key
- `date`: Transaction date
- `source`: Exchange source (bitrue/crypto.com)
- `operation`: Transaction description
- `coin`: Cryptocurrency symbol
- `amount`: Transaction amount
- `gbp_amount`: GBP equivalent
- `gbp_price`: GBP price per unit
- `tax_year`: UK tax year
- `created_at`: Record creation timestamp

## Troubleshooting

### Common Issues

1. **Import fails**: Check that CSV files are in the correct folders and have the expected column headers
2. **No GBP prices**: Some cryptocurrencies may not have historical price data available
3. **Database errors**: Delete `crypto_tax.db` and restart the application to reset the database

### Error Messages

- "Error importing data": Check CSV file format and column headers
- "No transactions found": Import data first using the Import Data button
- "Error fetching price": CoinGecko API may be temporarily unavailable

## Security Notes

- The application runs locally and doesn't send data to external servers (except for price lookups)
- CSV files are processed locally and not uploaded to external services
- Consider backing up your transaction data regularly

## Contributing

Feel free to submit issues or feature requests. The application is designed to be easily extensible for additional exchanges and features.

## License

This project is provided as-is for educational and personal use. 